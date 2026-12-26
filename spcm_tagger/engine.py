import csv
import re
import statistics
from contextlib import ExitStack, nullcontext
from collections import deque
from . import lock_history
from pathlib import Path
from .app_paths import HOME
from time import monotonic
from threading import Event, Thread
from queue import Queue, Full
from types import SimpleNamespace



from .cavity import connect, discover_resources, fit_profile, integer_hz, scan_rf, source_hz
from .tagger import Cancelled, TimeTaggerDevice, wait


def extension(file_format):
    if str(file_format).lower() in ("hdf5", "h5"):
        return ".h5"
    if str(file_format).lower() == "csv":
        return ".csv"
    raise ValueError("file_format 必须为 csv 或 hdf5")


class GateTrace:
    """A single writer owns the file. Never drop, overwrite or reorder a gate."""

    CAPACITY = 1024

    def __init__(self, stack, folder, variable, signals, file_format="csv", expected=None):
        self.variable = variable
        self.signals = signals
        self.path = folder / (str(variable) + extension(file_format))
        self.expected = expected
        self.queue = Queue(self.CAPACITY)
        self.ready = Event()
        self.failure = None
        self.written = 0
        self.thread = Thread(target=self._run, name="SPCM-writer")
        self.thread.start()
        stack.callback(self.close)
        self.ready.wait()
        self.check()

    def _run(self):
        try:
            if self.path.suffix == ".h5":
                from .hdf5 import Writer, library
                with library().File(self.path, "x") as h:
                    writer = Writer(h, self.variable)
                    self.ready.set()
                    while True:
                        item = self.queue.get()
                        if item is None:
                            break
                        if item is _FLUSH:
                            writer.flush(force=False)
                            continue
                        loop, gate, width, channels = item
                        for ch, tags in zip(self.signals, channels):
                            writer.row(loop, gate, ch, width, tags)
                        self.written += 1
                    writer.finish("complete" if self.expected in (None, self.written) else "partial")
                return
            with self.path.open("x", newline="", encoding="utf-8") as file:
                writer = csv.writer(file)
                writer.writerow(["Variable","loop","gate","channel","total count","duration_ps","timestamp"])
                file.flush()
                self.ready.set()
                while True:
                    item = self.queue.get()
                    if item is None:
                        break
                    if item is _FLUSH:
                        file.flush()
                    else:
                        self._write_gate(writer, *item)
                        self.written += 1
        except BaseException as exc:
            self.failure = exc
        finally:
            self.ready.set()

    def _write_gate(self, writer, loop, gate, duration_ps, channels):
        for ch,times in zip(self.signals,channels):
            writer.writerow([self.variable,loop,gate,ch,len(times),duration_ps," ".join(map(str,times))])

    def check(self):
        if self.failure is not None:
            raise OSError(f"写入 {self.path} 失败，已处理 {self.written} 个 Gate，请核对文件 · {self.failure}") from self.failure

    def _submit(self, item):
        self.check()
        try:
            self.queue.put_nowait(item)
        except Full as exc:
            raise RuntimeError(f"保存队列已满，停止采集并写完已入队的记录 · {self.path}") from exc

    def write(self, loop, gate, duration_ps, tags):
        # Snapshot before the user's callback can modify any list.
        self._submit((loop,gate,duration_ps,tuple(tuple(tags[ch]) for ch in self.signals)))

    def flush_loop(self):
        self._submit(_FLUSH)

    def close(self):
        while self.thread.is_alive():
            try:
                self.queue.put(None,timeout=0.05)
                break
            except Full:
                continue
        self.thread.join()
        self.check()


_FLUSH = object()


def append_lock_log(cfg, hz, width):
    return lock_history.append(getattr(cfg, "log_dir", HOME), cfg.sim, integer_hz(hz), integer_hz(width))


def check_lock_frequency(target, readback):
    if integer_hz(target) != integer_hz(readback):
        raise ValueError(f"锁腔 RF 读回 {readback} Hz 与目标 {target} Hz 不一致，未记录")


def validate_variables(variables, folder=None):
    seen = {}
    for row, variable in enumerate(variables, 1):
        name = str(variable)
        if (not name or name.endswith((" ", ".")) or len(name) > 240
                or re.search(r'[<>:"/\\|?*\x00-\x1f]', name)
                or re.fullmatch(r"(?i)(con|prn|aux|nul|com[1-9]|lpt[1-9])", name.split(".")[0])):
            raise ValueError(f"第 {row} 项 Variable 无法作为文件名：{name!r}")
        key = name.casefold()
        if key in seen:
            raise ValueError(f"Variable 重名：第 {seen[key]} 项与第 {row} 项均对应 {name}")
        if folder:
            for ext in (".csv", ".h5", ".hdf5"):
                if (Path(folder) / (name + ext)).exists():
                    raise FileExistsError(f"保存目录中已有 {name}{ext}，请更换 Variable 或目录")
        seen[key] = row


def acquire(cfg, stop, folder, emit, *, on_gate=None, on_armed=None):
    variables = cfg.variables
    total = len(variables) * cfg.loops * cfg.repeat
    completed = 0
    last_draw = 0
    history = deque(maxlen=1000)

    def publish(force=False):
        nonlocal last_draw
        if not history or (not force and monotonic() - last_draw < 0.05):
            return
        emit("gate", (key, tags, list(history), completed, total, duration_ps))
        history.clear()
        last_draw = monotonic()


    run_cavity = cfg.action == "runList" and getattr(cfg, "run_cavity", True)
    calibrate = cfg.action == "runList" and cfg.calibration
    if run_cavity or calibrate:
        center = cfg.center
    with ExitStack() as stack:
        device = stack.enter_context(TimeTaggerDevice(cfg, stop))
        stack.callback(publish, True)
        source = stack.enter_context(connect(cfg)) if run_cavity or calibrate else None
        for row, variable in enumerate(variables, 1):
            wait(stop)
            with ExitStack() as row_stack:
                trace = GateTrace(row_stack, folder, variable, cfg.signals,
                                  getattr(cfg, "file_format", "csv"), cfg.repeat*cfg.loops) if folder else None
                def on_poll():
                    if trace:
                        trace.check()
                    publish()
                device.on_poll = on_poll
                # Keep continuous gate capture across loops unless the source must settle.
                if not run_cavity:
                    continuous = row_stack.enter_context(device.gates())
                for loop in range(1, cfg.loops + 1):
                    if run_cavity:
                        wait(stop)
                        hz = source_hz(center, cfg.factor, integer_hz(variable))
                        source.write(hz)
                        wait(stop, cfg.settle / 1000)
                        emit("frequency", source.read())
                    with device.gates() if run_cavity else nullcontext(continuous) as stream:
                        emit("armed", (row, variable))
                        if on_armed:
                            on_armed(row, variable, loop)
                        for gate in range(1, cfg.repeat + 1):
                            wait(stop)
                            start, end, tags = device.next_gate(stream, variable, loop, gate)
                            key = [row, variable, loop, gate]
                            counts = [len(tags[ch]) for ch in cfg.signals]
                            duration_ps = int(end) - int(start)
                            if duration_ps <= 0:
                                raise ValueError("Gate 宽度必须为正")
                            if trace:
                                trace.write(loop, gate, duration_ps, tags)
                            if on_gate:
                                on_gate(row, variable, loop, gate, start, end, tags)
                            completed += 1
                            history.append(counts)
                            publish(force=gate == cfg.repeat)
                    if trace:
                        trace.flush_loop()
            if calibrate:
                wait(stop)
                emit("calibrating", row)
                params, applied = sweep(device, source, center, emit, calibrate=True)
                append_lock_log(cfg, applied, params[1])
                center = applied * cfg.factor
                emit("calibrated", (row, params, center))


def sweep(device, source, center, emit, calibrate=False):
    cfg, stop = device.cfg, device.stop
    # Calibration can move the center between sweeps. Check both signed endpoints.
    for index in (0, cfg.steps):
        scan_rf(center, cfg, index)
    initial = source.read()
    points = []
    applied = False
    try:
        for i in range(cfg.steps + 1):
            wait(stop)
            hz = scan_rf(center, cfg, i)
            source.write(hz)
            wait(stop, cfg.settle / 1000)
            readback = source.read()
            emit("frequency", readback)
            actual = readback * cfg.factor
            if points and actual <= points[-1][0]:
                raise ValueError("AWG 读回的扫描点重复或逆序，请检查步长和稳定时间")
            samples = []
            for _ in range(cfg.average):
                wait(stop)
                samples.append(device.count(actual))
            std = statistics.stdev(samples) if len(samples) > 1 else 0
            point = [actual, statistics.mean(samples), std]
            points.append(point)
            emit("point", point)
        if calibrate:
            wait(stop)
            params = fit_profile(points, cfg.dip)
            target = source_hz(params[0], cfg.factor)
            wait(stop)
            source.write(target)
            readback = source.read()
            wait(stop)
            check_lock_frequency(target, readback)
            applied = True
            emit("frequency", readback)
            return params, readback
    finally:
        if not applied:
            source.write(initial)
            emit("frequency", source.read())


