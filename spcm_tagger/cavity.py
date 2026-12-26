import math
from configparser import ConfigParser
from contextlib import ExitStack, closing, contextmanager
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP
from ipaddress import IPv4Address
from .app_paths import config_path

import numpy as np
from scipy.optimize import curve_fit


def settings(path=None):
    parser = ConfigParser(interpolation=None)
    with (path or config_path()).open(encoding="utf-8-sig") as file:
        parser.read_file(file)
    return parser["cav1"]


def visa_address(text):
    address = text.strip()
    try:
        ip = IPv4Address(address)
    except ValueError:
        return address
    return f"TCPIP0::{ip}::inst0::INSTR"


def discover_resources(path=None):
    import pyvisa

    with closing(pyvisa.ResourceManager(settings(path)["backend"])) as manager:
        resources = []
        for name in manager.list_resources():
            try:
                name = str(pyvisa.rname.ResourceName.from_string(name))
            except ValueError:
                pass
            if name not in resources:
                resources.append(name)
        return resources


def integer_hz(value):
    """Round to the nearest hertz, with half steps away from zero."""
    try:
        number = Decimal(str(value).strip())
    except InvalidOperation:
        raise ValueError("请填写有效的频率（Hz）") from None
    if not number.is_finite() or number.adjusted() > 18:
        raise ValueError("频率超出有效范围")
    return int(number.to_integral_value(rounding=ROUND_HALF_UP))


def source_hz(center, factor, delta=0):
    """Quantize only after converting optical frequency to the RF grid."""
    if not math.isfinite(factor) or factor == 0 or int(factor) != factor:
        raise ValueError("N 必须为非零整数，例如 +2 或 -2")
    hz = integer_hz((Decimal(str(center)) + Decimal(str(delta))) / int(factor))
    if hz <= 0:
        raise ValueError("AWG 频率必须为正，请检查光频移 f₀ + δ 与 N 是否同号")
    return hz


def scan_rf(center, cfg, index):
    # Use twice the optical frequency so an odd span retains its exact half-step.
    return source_hz(2 * center - cfg.span + 2 * index * cfg.step, 2 * cfg.factor)


class Source:
    def __init__(self, cfg, instrument):
        self.cfg = cfg
        self.instrument = instrument
        self.options = settings(getattr(cfg, "ini", None))
        self.hz = integer_hz(cfg.sim_hz)

    def read(self):
        if self.instrument is None:
            return self.hz
        readings = []
        for channel in self.cfg.outputs:
            command = self.options["read"].format(channel=channel)
            readings.append(integer_hz(self.instrument.query(command)))
        if len(set(readings)) > 1:
            raise ValueError(f"两路频率不同 {readings}，请分别读取")
        return readings[0]

    def write(self, hz):
        hz = integer_hz(hz)
        if hz <= 0:
            raise ValueError("AWG 频率至少为 1 Hz")
        for channel in self.cfg.outputs:
            command = self.options["write"].format(channel=channel, hz=hz)
            if self.instrument is not None:
                self.instrument.write(command)
        self.hz = hz


@contextmanager
def connect(cfg):
    with ExitStack() as stack:
        instrument = None
        if not cfg.sim:
            import pyvisa
            options = settings(getattr(cfg, "ini", None))
            manager = pyvisa.ResourceManager(options["backend"])
            stack.callback(manager.close)
            instrument = manager.open_resource(visa_address(cfg.address), open_timeout=options.getint("timeout_ms"))
            stack.callback(instrument.close)
            instrument.timeout = options.getint("timeout_ms")
        yield Source(cfg, instrument)


def lorentz(x, center, width, height, offset):
    return offset + height / (1 + 4 * ((x - center) / width) ** 2)


def fit_profile(points, dip):
    x, y = np.asarray(points, dtype=float).T[:2]
    if len(x) < 5 or np.ptp(y) == 0:
        raise ValueError("拟合至少需要 5 个频率点且计数有变化")
    # Normalize before optimization so a GHz offset does not affect precision.
    span = np.ptp(x)
    scaled = (x - x[0]) / span
    sign = -1 if dip else 1
    target = y * sign
    guess = [scaled[target.argmax()], 0.2, np.ptp(target), target.min()]
    params, _ = curve_fit(lorentz, scaled, target, p0=guess,
                          bounds=([0, 1e-9, 0, -np.inf], [1, 10, np.inf, np.inf]),
                          max_nfev=5000)
    center, width, height, offset = params
    return x[0] + center * span, width * span, sign * height, sign * offset
