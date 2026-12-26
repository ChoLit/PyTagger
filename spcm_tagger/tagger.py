"""All times at the SDK and data-file boundaries are integer picoseconds."""
import random
from copy import deepcopy
from threading import Lock
from contextlib import contextmanager
from time import monotonic

CAPACITY = 2_000_000
DEFAULT_LEVEL_V = 0.5
DEFAULT_DELAY_PS = 0


def load_sdk():
    # Use the SDK matched to the installed driver, including its native extension.
    import sys
    from importlib.util import find_spec
    if sys.platform == "win32" and find_spec("TimeTagger") is None:
        import winreg
        from pathlib import Path
        try:
            with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, r"SOFTWARE\Swabian Instruments\Time Tagger") as key:
                root = Path(winreg.QueryValueEx(key, "BaseDirectory")[0])
                sdk = root / "driver" / "python"
                if str(sdk) not in sys.path:
                    sys.path.append(str(sdk))
        except OSError as exc:
            raise RuntimeError("请安装 Swabian Time Tagger Windows 驱动和 Python SDK") from exc
    import TimeTagger
    return TimeTagger


def default_inputs():
    return {ch: {"level_V": DEFAULT_LEVEL_V, "delay_ps": DEFAULT_DELAY_PS}
            for ch in range(1, 9)}


def configure_inputs(device, inputs):
    for ch, settings in inputs.items():
        level = settings["level_V"]
        delay = settings["delay_ps"]
        low, high = device.getTriggerLevelRange(ch)
        if not low <= level <= high:
            raise ValueError(f"CH{ch} Level 超出范围 {low:g} 至 {high:g} V")
        device.setTriggerLevel(ch, level)
        # The SDK assigns separate delays to the two edges of the same input.
        device.setInputDelay(ch, delay)
        device.setInputDelay(-ch, delay)


class Cancelled(Exception):
    pass


def wait(stop, seconds=0):
    if stop.wait(seconds):
        raise Cancelled


class GateReader:
    def __init__(self, trigger, signals):
        self.trigger = trigger
        self.signals = signals
        self.start = None
        self.tags = {}

    def feed(self, channels, timestamps):
        for ch, stamp in zip(channels, timestamps, strict=True):
            ch, stamp = int(ch), int(stamp)
            if ch == self.trigger:
                if self.start is not None:
                    raise RuntimeError("连续两个上升沿，缺少下降沿，已停止以避免 Gate 错位")
                self.start = stamp
                self.tags = {s: [] for s in self.signals}
            elif self.start is None:
                continue
            elif ch == -self.trigger:
                start = self.start
                self.start = None
                yield start, stamp, self.tags
            elif ch in self.tags:
                self.tags[ch].append(stamp - self.start)


class TaggerSession:
    """Keep one native handle; only one measurement may own it at a time."""

    def __init__(self):
        self.lock = Lock()
        self.device = None
        self.sdk = None
        self.inputs = None

    def _release(self):
        device, self.device = self.device, None
        self.inputs = None
        if device is not None:
            self.sdk.freeTimeTagger(device)

    def close(self):
        with self.lock:
            self._release()

    def checkout(self, inputs):
        if not self.lock.acquire(False):
            raise RuntimeError("Time Tagger 正被另一项测量使用")
        try:
            if self.device is None:
                self.sdk = load_sdk()
                ids = [x.split(",")[0] for x in self.sdk.scanTimeTagger(include_model_name=True)
                       if "time tagger 20" in x.lower()]
                if len(ids) != 1:
                    raise RuntimeError(f"找到 {len(ids)} 台可用 Time Tagger 20，需要一台")
                self.device = self.sdk.createTimeTagger(ids[0])
            if self.inputs != inputs:
                configure_inputs(self.device, inputs)
                self.inputs = deepcopy(inputs)
            return self.sdk, self.device
        except BaseException:
            self.checkin(True)
            raise

    def checkin(self, discard):
        try:
            if discard:
                self._release()
        finally:
            self.lock.release()


class TimeTaggerDevice:
    def __init__(self, cfg, stop):
        self.cfg = cfg
        self.stop = stop
        self.device = None
        self.counter = None
        self.sim_stamp_ps = 0
        self.on_poll = None
        self.session = getattr(cfg, "session", None)
        self.temporary = self.session is None
        self.deadline = None
        self.waiting = ""

    def __enter__(self):
        if not self.cfg.sim:
            if self.temporary:
                self.session = TaggerSession()
            self.sdk, self.device = self.session.checkout(getattr(self.cfg,"inputs",default_inputs()))
        return self

    def __exit__(self, exc_type, exc, tb):
        self.on_poll = None
        if self.device is not None:
            discard = self.temporary or (exc is not None and not isinstance(exc, (Cancelled, TimeoutError)))
            try:
                if self.counter is not None:
                    self.counter.stop()
            except BaseException:
                discard = True
                raise
            finally:
                self.counter = self.device = None
                self.session.checkin(discard)

    def _check_timeout(self):
        if self.deadline is not None and monotonic() >= self.deadline:
            raise TimeoutError(self.waiting)

    def next_gate(self, stream, variable, loop, gate):
        seconds = getattr(self.cfg, "gate_timeout_s", 0)
        if seconds:
            self.waiting = (f"CH{self.cfg.trigger} 等待完整 Gate 超时 ({seconds:g} s) · "
                            f"Variable {variable} · Loop {loop} · Gate {gate}")
            self.deadline = monotonic() + seconds
        try:
            result = next(stream)
            self._check_timeout()
            return result
        finally:
            self.deadline = None

    @contextmanager
    def gates(self):
        if self.cfg.sim:
            yield self.simulated_gates()
            return
        channels = [self.cfg.trigger, -self.cfg.trigger, *self.cfg.signals]
        stream = self.sdk.TimeTagStream(self.device, CAPACITY, channels)
        try:
            stream.stop()
            stream.clear()
            if not self.device.sync(timeout=2000):
                raise RuntimeError("Time Tagger 同步超时")
            stream.start()
            reader = self.read_stream(stream)
            try:
                yield reader
            finally:
                reader.close()
        finally:
            stream.stop()

    def read_stream(self, stream):
        parser = GateReader(self.cfg.trigger, self.cfg.signals)
        while True:
            poll = 0.01 if self.deadline is None else max(0,min(0.01,self.deadline-monotonic()))
            wait(self.stop, poll)
            # Let the GUI publish the tail of a burst even when no further gate arrives.
            if self.on_poll is not None:
                self.on_poll()
            data = stream.getData()
            if data.hasOverflows or data.size >= CAPACITY or data.getEventTypes().any():
                raise RuntimeError("时间戳丢失、异常事件或缓冲区已满，采集已中止")
            yield from parser.feed(data.getChannels(), data.getTimestamps())
            self._check_timeout()

    def simulated_gates(self):
        while True:
            wait(self.stop, 0.035)
            width = random.randint(50, 100) * 1_000_000
            tags = {ch: sorted(random.randrange(width) for _ in range(random.randint(0, 15)))
                    for ch in self.cfg.signals}
            stamp = self.sim_stamp_ps
            self.sim_stamp_ps += 200_000_000
            yield stamp, stamp + width, tags

    def idle_rates(self):
        # Read the latest completed 500 ms bin. The SDK normalizes it to counts/s.
        self.counter = self.sdk.Counter(self.device, list(range(1, 9)), 500_000_000_000, 8)
        last = monotonic()
        while not self.stop.wait(0.1):
            data = self.counter.getDataObject(remove=True)
            if data.size:
                last = monotonic()
                yield data.getDataNormalized()[:, -1].tolist()
            elif monotonic() - last > 4:
                raise RuntimeError("Time Tagger 计数超时")

    def count(self, frequency):
        cfg = self.cfg
        if cfg.sim:
            wait(self.stop, cfg.probe / 1e6)
            import numpy as np
            distance = (frequency - cfg.center) / (cfg.span / 12)
            peak = 1 / (1 + distance ** 2)
            rate = 0.1 + (1 - peak if cfg.dip else peak)
            return int(np.random.poisson(rate * cfg.probe * len(cfg.scan_channels)))
        if self.counter is None:
            self.counter = self.sdk.Countrate(self.device, list(cfg.scan_channels))
            self.counter.stop()
        before = self.device.getOverflows()
        self.counter.startFor(round(cfg.probe * 1e6), True)
        deadline = monotonic() + cfg.probe / 1e6 + 5
        while self.counter.isRunning():
            wait(self.stop, 0.001)
            if monotonic() > deadline:
                raise RuntimeError("定时计数超时")
        if self.device.getOverflows() != before:
            raise RuntimeError("扫描计数期间出现溢出")
        return sum(map(int, self.counter.getCountsTotal()))
