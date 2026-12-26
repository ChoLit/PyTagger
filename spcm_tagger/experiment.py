from pathlib import Path
from threading import Event
from types import SimpleNamespace
from PySide6.QtCore import QThread, Signal
from .engine import acquire, sweep, validate_variables, append_lock_log, check_lock_frequency
from .cavity import connect, discover_resources
from .tagger import TimeTaggerDevice, Cancelled


class RateMonitor(QThread):
    rates = Signal(list)
    error = Signal(str)

    def __init__(self, inputs, session=None):
        super().__init__()
        self.cfg = SimpleNamespace(sim=False, inputs=inputs, session=session)
        self.stop = Event()

    def run(self):
        while not self.stop.is_set():
            try:
                with TimeTaggerDevice(self.cfg, self.stop) as device:
                    for rates in device.idle_rates():
                        self.rates.emit(rates)
            except Exception as exc:
                self.error.emit(str(exc))
                self.stop.wait(5)


class Experiment(QThread):
    event = Signal(str, object)

    def __init__(self, cfg, stop):
        super().__init__()
        self.cfg = cfg
        self.stop = stop

    def run(self):
        cfg = self.cfg
        save = getattr(cfg, "save", True)
        path = None
        result = "完成"
        try:
            if cfg.action == "refreshVisa":
                resources = discover_resources()
                self.event.emit("resources", resources)
                result = f"检测到 {len(resources)} 个 VISA 资源，可在地址栏下拉选择"
            elif cfg.action in ("read", "setFreq", "setRf", "applyFit"):
                with connect(cfg) as source:
                    if cfg.action != "read":
                        source.write(cfg.target)
                    hz = source.read()
                    self.event.emit("frequency", hz)
                    result = "AWG 读回完成"
                    if cfg.action == "applyFit":
                        check_lock_frequency(cfg.target,hz)
                        self.event.emit("applied", hz * cfg.factor)
                        append_lock_log(cfg, hz, cfg.width)
            elif cfg.action == "scan":
                with TimeTaggerDevice(cfg, self.stop) as device, connect(cfg) as source:
                    sweep(device, source, cfg.center, self.event.emit)
            else:
                folder = Path(cfg.folder) if save else None
                linked = save and getattr(cfg, "pybsi", None)
                if linked:
                    from .pybsi import wait_for_run
                    folder, cycle = wait_for_run(linked, self.stop,
                        lambda text: self.event.emit("pybsi_wait", text))
                    cfg.folder = str(folder)
                    self.event.emit("pybsi_linked", (folder, cycle))
                validate_variables(cfg.variables, folder)
                if folder:
                    folder.mkdir(parents=not linked, exist_ok=True)
                    path = folder
                self.event.emit("path", path)
                acquire(cfg, self.stop, folder, self.event.emit,
                        on_gate=cfg.preview.receive if hasattr(cfg,"preview") else None)
        except Cancelled:
            result = "已停止，保留已完成的数据" if path else "已停止"
        except Exception as exc:
            result = f"失败 · {exc}"
        if path:
            result += f"   |   {path}"
        if not save and cfg.action in ("run", "runList"):
            result += "   |   实验数据保存已关闭"
        self.event.emit("result", result)
