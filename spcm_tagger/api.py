"""Synchronous automation API. One session per instrument, one operation at a time."""
from configparser import ConfigParser
from dataclasses import dataclass
from pathlib import Path
from threading import Event, Lock, Timer
from contextlib import contextmanager
from types import SimpleNamespace
import math
import random
import shutil

from .app_paths import RESOURCES
from .cavity import connect, discover_resources, fit_profile, integer_hz, source_hz, scan_rf
from .engine import acquire, sweep, validate_variables, append_lock_log, check_lock_frequency
from .tagger import TaggerSession, TimeTaggerDevice, Cancelled, wait


def init_config(path="config.ini"):
    """Create an editable GUI-compatible template without overwriting an existing file."""
    path = Path(path)
    with (RESOURCES / "config.ini").open("rb") as src, path.open("xb") as dst:
        shutil.copyfileobj(src, dst)
    return path


@dataclass(frozen=True)
class Gate:
    row: int
    variable: str
    loop: int
    gate: int
    start_ps: int
    end_ps: int
    tags: dict[int, list[int]]

    @property
    def duration_ps(self):
        return self.end_ps - self.start_ps

    @property
    def counts(self):
        return {ch: len(times) for ch, times in self.tags.items()}


@dataclass(frozen=True)
class Point:
    optical_hz: int
    cps: float
    std_cps: float


@dataclass(frozen=True)
class Fit:
    center_hz: float
    fwhm_hz: float
    height_cps: float
    offset_cps: float
    factor: int
    address: str
    outputs: tuple
    simulated: bool


@dataclass
class Result:
    gates: list[Gate]
    completed: int
    files: list[Path]
    calibrations: list[tuple[int, Fit, int]]

    def to_data(self):
        """Prefer collected gates. With collect=False, load this run's saved files."""
        from .analysis import from_gates, load_files
        if self.gates:
            return from_gates(self.gates)
        if self.files:
            data = load_files(self.files)
            if len(data) != len(self.files):
                raise ValueError("Some saved files lack valid Gate data")
            return data
        raise ValueError("No stored data. Use collect=True or save=True for later analysis.")


def _channels(seq):
    seq = tuple(seq)
    if not seq or len(set(seq)) != len(seq) or any(type(x) is not int or not 1 <= x <= 8 for x in seq):
        raise ValueError("Channels must be distinct integers in 1..8")
    return seq


def _positive(n):
    if type(n) is not int or n < 1:
        raise ValueError("Expected a positive integer")
    return n


class Scan(list):
    """List of points with the original device settings for fit checks."""

    def __init__(self, cfg):
        super().__init__()
        self.target = (cfg.factor, cfg.address, cfg.outputs, cfg.sim)


class SPCM:
    def __init__(self, config=None, *, simulate=True, log_dir=None):
        """Simulation is the default even when the GUI last used real hardware."""
        if type(simulate) is not bool:
            raise TypeError("simulate must be True or False")
        self.ini = Path(config).resolve() if config is not None else RESOURCES / "config.ini"
        self.log_dir = Path(log_dir) if log_dir else (self.ini.parent if config else Path.cwd())
        c = ConfigParser(interpolation=None)
        c.read(RESOURCES / "config.ini", encoding="utf-8-sig")
        if config is not None:
            with self.ini.open(encoding="utf-8-sig") as file:
                c.read_file(file)
        f, choices, sw = c["fields"], c["choices"], c["switches"]
        self.simulate = simulate
        self.address = c["cav1"]["address"]
        self.outputs = {0:(1,), 1:(2,), 2:(1,2)}[choices.getint("output")]
        self.signals = tuple(map(int, f["signalsEdit"].replace("，", ",").split(",")))
        self.trigger = f.getint("trigger")
        self.gate_timeout_s = f.getfloat("gateTimeout", fallback=0)
        self.repeat, self.loops = f.getint("repeat"), f.getint("loops")
        self.variable, self.list_path = f["runVariable"], f["listPath"]
        self.save = sw.getboolean("saveData")
        self.file_format = c.get("storage", "format", fallback="csv")
        self.folder = Path(f["folder"]) if f["folder"] else self.log_dir / "data"
        self.reverse = False  # Explicit legacy API overrides remain supported.
        if sw.getboolean("reverse", fallback=False):
            self.signals = self.signals[:2][::-1] + self.signals[2:]
        self.run_cavity = sw.getboolean("runCavity")
        self.calibration = sw.getboolean("calibration")
        self.center_hz, self.factor = integer_hz(f["center"]), f.getint("factor")
        self.delta_hz = integer_hz(f["delta"])
        self.step_hz, self.span_hz = integer_hz(f["step"]), integer_hz(f["span"])
        self.probe_us, self.average = f.getfloat("probe"), f.getint("average")
        self.settle_ms = f.getfloat("settle")
        self.scan_channels = tuple(map(int, f["scanChannels"].replace("，", ",").split(",")))
        self.dip = bool(choices.getint("sign"))
        self.inputs = {ch: {"level_V": c.getfloat(f"CH{ch}", "level_V"),
                            "delay_ps": c.getint(f"CH{ch}", "delay_ps")} for ch in range(1,9)}
        self._rf = integer_hz(f["rfInput"])
        self._stop = Event()
        self._lock = Lock()
        self._session = None

    def __enter__(self):
        """Reuse one lazily opened Tagger between consecutive calls."""
        if self._session is not None:
            raise RuntimeError("Session already open")
        self._session = TaggerSession()
        return self

    def close(self):
        if not self._lock.acquire(False):
            raise RuntimeError("Cancel and finish the current measurement before closing")
        try:
            if self._session is not None:
                self._session.close()
                self._session = None
        finally:
            self._lock.release()

    def __exit__(self, *args):
        self.close()

    def cancel(self):
        """Request cancellation from another thread or a callback."""
        self._stop.set()

    @contextmanager
    def _operation(self, timeout=None):
        if timeout is not None and (not math.isfinite(timeout) or timeout <= 0):
            raise ValueError("timeout must be positive seconds")
        if not self._lock.acquire(False):
            raise RuntimeError("Session already busy")
        self._stop = Event()
        expired = Event()
        stop = self._stop
        def expire():
            expired.set()
            stop.set()
        timer = Timer(timeout, expire) if timeout is not None else None
        try:
            if timer:
                timer.start()
            yield stop
        except Cancelled as exc:
            if expired.is_set():
                raise TimeoutError("SPCM operation timed out") from exc
            raise
        finally:
            if timer:
                timer.cancel()
            self._lock.release()

    def save_config(self, path="config.ini"):
        """Save the current session to a GUI-compatible INI. Preserve SCPI templates."""
        import os
        import tempfile
        path = Path(path).resolve()
        if path == (RESOURCES / "config.ini").resolve():
            raise ValueError("Choose a writable configuration outside the package")
        cfg = self._cfg()
        self._validate_scan(cfg)
        _channels((*self.signals, self.trigger))
        if not math.isfinite(self.gate_timeout_s) or self.gate_timeout_s < 0:
            raise ValueError("Invalid gate_timeout_s")
        _positive(self.repeat)
        _positive(self.loops)
        c = ConfigParser(interpolation=None)
        c.optionxform = str
        c.read([RESOURCES / "config.ini", self.ini], encoding="utf-8-sig")
        c["cav1"]["address"] = self.address
        c["storage"] = {"format": self.file_format}
        c["fields"].update({k: str(v) for k, v in dict(
            repeat=self.repeat, loops=self.loops, trigger=self.trigger, gateTimeout=self.gate_timeout_s,
            signalsEdit=",".join(map(str, self.signals)), folder=self.folder,
            listPath=self.list_path, runVariable=self.variable, rfInput=self._rf,
            center=cfg.center, factor=self.factor, delta=self.delta_hz, step=cfg.step,
            span=cfg.span, average=cfg.average, probe=cfg.probe,
            scanChannels=",".join(map(str, cfg.scan_channels)), settle=cfg.settle).items()})
        c["switches"].update(saveData=str(self.save), calibration=str(self.calibration),
                             runCavity=str(self.run_cavity))
        if self.reverse:
            order = self.signals[:2][::-1] + self.signals[2:]
            c["fields"]["signalsEdit"] = ",".join(map(str, order))
        c["switches"].pop("reverse", None)
        for key in ("channelA", "channelB"):
            c["choices"].pop(key, None)
        c["choices"].update(mode=str(int(not self.simulate)), sign=str(int(self.dip)),
            output=str(((1,), (2,), (1,2)).index(cfg.outputs)))
        for ch, values in self.inputs.items():
            c[f"CH{ch}"] = {k: str(v) for k, v in values.items()}
        tmp = tempfile.NamedTemporaryFile("w", dir=path.parent, delete=False, encoding="utf8")
        try:
            with tmp:
                c.write(tmp)
            os.replace(tmp.name, path)
        finally:
            Path(tmp.name).unlink(missing_ok=True)
        return path

    def _cfg(self):
        if type(self.simulate) is not bool or tuple(self.outputs) not in ((1,), (2,), (1,2)):
            raise ValueError("Check simulate and outputs")
        for ch in range(1,9):
            values = self.inputs[ch]
            if not 0 <= values["level_V"] <= 2.5 or type(values["delay_ps"]) is not int:
                raise ValueError(f"Invalid CH{ch} input")
        if not math.isfinite(self.settle_ms) or self.settle_ms < 0:
            raise ValueError("Invalid settling time")
        return SimpleNamespace(sim=self.simulate, inputs=self.inputs, ini=self.ini, log_dir=self.log_dir,
            address=self.address, outputs=tuple(self.outputs), sim_hz=self._rf, session=self._session,
            center=integer_hz(self.center_hz), factor=self.factor, settle=self.settle_ms,
            span=integer_hz(self.span_hz), step=integer_hz(self.step_hz), dip=self.dip,
            average=self.average, probe=self.probe_us, scan_channels=self.scan_channels)

    @staticmethod
    def _validate_scan(cfg, fit=False):
        _positive(cfg.average)
        cfg.scan_channels = _channels(cfg.scan_channels)
        if not math.isfinite(cfg.probe) or round(cfg.probe * 1e6) < 1:
            raise ValueError("Invalid integration time")
        if not cfg.factor or cfg.step < abs(cfg.factor):
            raise ValueError("Invalid factor or scan step")
        cfg.steps, rem = divmod(cfg.span, cfg.step)
        if rem or not (4 if fit else 1) <= cfg.steps <= 100000:
            raise ValueError("Check span, step and number of scan points")
        for i in (0, cfg.steps):
            scan_rf(cfg.center, cfg, i)

    def run(self, variable=None, **kwargs):
        """Acquire a single variable without writing to the RF source."""
        return self._acquire([self.variable if variable is None else variable], False, **kwargs)

    def runlist(self, values=None, *, run_cavity=None, calibration=None, **kwargs):
        """Pass a sequence of variables or a path to a text file."""
        if values is None:
            values = self.list_path
        if isinstance(values, (str, Path)):
            path = Path(values)
            try:
                lines = path.read_text(encoding="utf-8-sig").splitlines()
            except UnicodeDecodeError:
                lines = path.read_text(encoding="gb18030").splitlines()
            values = [v for line in lines if (v := line.split("#")[0].strip())]
        return self._acquire(values, True, run_cavity=self.run_cavity if run_cavity is None else run_cavity,
            calibration=self.calibration if calibration is None else calibration, **kwargs)

    def _acquire(self, values, listed, *, signals=None, trigger=None, repeat=None, loops=None,
                 folder=None, pybsi=None, save=None, file_format=None, gate_timeout_s=None, on_armed=None, on_gate=None, collect=True, timeout=None,
                 run_cavity=False, calibration=False, on_point=None):
        cfg = self._cfg()
        cfg.action = "runList" if listed else "run"
        from .engine import extension
        cfg.file_format = self.file_format if file_format is None else file_format
        suffix = extension(cfg.file_format)
        cfg.gate_timeout_s = self.gate_timeout_s if gate_timeout_s is None else gate_timeout_s
        if not math.isfinite(cfg.gate_timeout_s) or cfg.gate_timeout_s < 0:
            raise ValueError("gate_timeout_s must be non-negative seconds")
        cfg.run_cavity, cfg.calibration = listed and run_cavity, listed and calibration
        cfg.signals = _channels(self.signals if signals is None else signals)
        if self.reverse:
            cfg.signals = cfg.signals[:2][::-1] + cfg.signals[2:]
        cfg.trigger = self.trigger if trigger is None else trigger
        _channels((*cfg.signals, cfg.trigger))
        cfg.repeat = _positive(self.repeat if repeat is None else repeat)
        cfg.loops = _positive(self.loops if loops is None else loops)
        cfg.variables = [str(v).strip() for v in values]
        if not cfg.variables:
            raise ValueError("Runlist is empty")
        if pybsi is not None and (folder is not None or not pybsi):
            raise ValueError("Specify either folder or a valid pybsi source")
        if save is None:
            save = self.save or folder is not None or pybsi is not None
        dest = Path(self.folder if folder is None else folder).resolve() if save and not pybsi else None
        validate_variables(cfg.variables, dest)
        if cfg.run_cavity:
            for v in cfg.variables:
                source_hz(cfg.center, cfg.factor, integer_hz(v))
        if cfg.calibration:
            self._validate_scan(cfg, True)
        result = Result([], 0, [], [])
        origin = None
        def record(row, variable, loop, gate, start, end, tags):
            nonlocal origin
            if origin is None:
                origin = start
            item = Gate(row, variable, loop, gate, start - origin, end - origin, tags)
            result.completed += 1
            if collect:
                result.gates.append(item)
            if on_gate:
                on_gate(item)
        def receive(kind, data):
            if kind == "frequency":
                self._rf = integer_hz(data)
            elif kind == "calibrated":
                row, params, center = data
                self.center_hz = center
                scale = 1e12 / round(cfg.probe * 1e6)
                x, w, h, b = params
                result.calibrations.append((row, self._fit(x,w,h*scale,b*scale), self._rf))
            elif kind == "point" and on_point:
                on_point(self._point(cfg, data))
        with self._operation(timeout) as stop:
            if save and pybsi:
                from .pybsi import wait_for_run
                dest, _ = wait_for_run(pybsi, stop)
                validate_variables(cfg.variables, dest)
            if dest:
                dest.mkdir(parents=not pybsi, exist_ok=True)
                result.files = [dest / (str(v) + suffix) for v in cfg.variables]
            acquire(cfg, stop, dest, receive, on_gate=record, on_armed=on_armed)
        return result

    @staticmethod
    def _point(cfg, data):
        x, mean, std = data
        scale = 1e12 / round(cfg.probe * 1e6)
        return Point(int(x), mean * scale, std * scale)

    def scan(self, *, on_point=None, timeout=None):
        """Scan without gates, returning optical frequencies and count rates."""
        cfg = self._cfg()
        self._validate_scan(cfg)
        points = Scan(cfg)
        def receive(kind, data):
            if kind == "point":
                points.append(self._point(cfg, data))
                if on_point:
                    on_point(points[-1])
            elif kind == "frequency":
                self._rf = integer_hz(data)
        with self._operation(timeout) as stop, TimeTaggerDevice(cfg, stop) as device, connect(cfg) as source:
            sweep(device, source, cfg.center, receive)
        return points

    def _fit(self, x, w, h, b):
        return Fit(float(x), float(w), float(h), float(b), self.factor, self.address, tuple(self.outputs), self.simulate)

    def fit(self, points):
        if isinstance(points, Scan) and points.target != (self.factor, self.address, tuple(self.outputs), self.simulate):
            raise ValueError("Scan target changed")
        return self._fit(*fit_profile([(p.optical_hz, p.cps) for p in points], self.dip))

    def _frequency(self, target=None, width=None):
        cfg = self._cfg()
        with self._operation(), connect(cfg) as source:
            if target is not None:
                source.write(target)
            self._rf = source.read()
            if width is not None:
                check_lock_frequency(target,self._rf)
                self.center_hz = self._rf * cfg.factor
                append_lock_log(cfg, self._rf, width)
            return self._rf

    def read_rf(self):
        return self._frequency()

    def set_rf(self, hz):
        return self._frequency(_positive(integer_hz(hz)))

    def set_delta(self, delta_hz=None):
        delta = self.delta_hz if delta_hz is None else integer_hz(delta_hz)
        return self.set_rf(source_hz(self.center_hz, self.factor, delta))

    def apply_fit(self, fit):
        if (fit.factor, fit.address, fit.outputs, fit.simulated) != (self.factor, self.address, tuple(self.outputs), self.simulate):
            raise ValueError("Fit target changed")
        return self._frequency(source_hz(fit.center_hz, self.factor), integer_hz(fit.fwhm_hz))

    def count(self, duration_us=None, channels=None, *, timeout=None):
        """Total photons during one untriggered measurement."""
        cfg = self._cfg()
        cfg.probe = self.probe_us if duration_us is None else duration_us
        cfg.scan_channels = _channels(self.scan_channels if channels is None else channels)
        if not math.isfinite(cfg.probe) or round(cfg.probe * 1e6) < 1:
            raise ValueError("Invalid integration time")
        with self._operation(timeout) as stop, TimeTaggerDevice(cfg, stop) as device:
            return device.count(self._rf * cfg.factor)

    def rates(self, samples=1, *, timeout=None):
        """Yield CH1..8 count rates per 500 ms bin. Use closing() if breaking early."""
        if samples is not None:
            _positive(samples)
        cfg = self._cfg()
        with self._operation(timeout) as stop, TimeTaggerDevice(cfg, stop) as device:
            stream = None if cfg.sim else device.idle_rates()
            i = 0
            while samples is None or i < samples:
                if cfg.sim:
                    wait(stop, 0.5)
                    values = [float(random.randrange(1000)) for _ in range(8)]
                else:
                    values = next(stream, None)
                    if values is None:
                        wait(stop)
                        return
                i += 1
                yield dict(enumerate(values, 1))

    def resources(self):
        """Explicitly enumerate real VISA resources, without writing any frequency."""
        return discover_resources(self.ini)
