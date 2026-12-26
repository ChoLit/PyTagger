"""Offline analysis of SPCM gate CSVs. All input timestamps are integer ps."""
import csv
from collections import Counter
from dataclasses import dataclass
from decimal import Decimal, InvalidOperation
from pathlib import Path
import numpy as np

HEADER = ("variable", "loop", "gate", "channel", "total count", "timestamp")

WIDTH_HEADER = HEADER[:-1] + ("duration_ps", "timestamp")


@dataclass
class Channel:
    loops: np.ndarray
    gates: np.ndarray
    counts: np.ndarray
    times_ps: np.ndarray
    durations_ps: np.ndarray | None = None


@dataclass
class Data:
    path: Path | None
    variable: str
    loops: tuple
    channels: dict
    warnings: tuple

    @property
    def measured(self):
        return next(iter(self.channels.values())).durations_ps is not None


@dataclass
class Statistics:
    n_gates: int
    n_loops: int
    mean_count: float
    histogram: dict
    edges_us: np.ndarray
    trace: np.ndarray
    exposure_ps: np.ndarray | None = None
    durations_ps: np.ndarray | None = None
    gate_counts: np.ndarray | None = None


def _header(row):
    return tuple(x.strip().lower() for x in row)


def load_csv(path, *, growing=False):
    """Read one variable and validate event counts and physical channel identities."""
    path = Path(path)
    variable = None
    records = {}
    seen = set()
    csv.field_size_limit(max(csv.field_size_limit(), 64 * 1024 * 1024))
    with path.open(encoding="utf-8-sig", newline="") as f:
        reader = csv.reader((line for line in f if line.endswith('\n')) if growing else f)
        header = _header(next(reader, []))
        widths = {}
        if header not in (HEADER, WIDTH_HEADER):
            raise ValueError(f"{path.name} Gate 数据表头不匹配")
        for row in reader:
            if not row:
                continue
            try:
                if header == WIDTH_HEADER:
                    var, loop, gate, ch, n, duration, ts = row
                    duration = int(duration)
                    if not 0 < duration <= 2**63-1:
                        raise ValueError("duration_ps 必须为正整数")
                    if widths.setdefault((int(loop),int(gate)),duration) != duration:
                        raise ValueError("同一 Gate 各通道门宽不一致")
                else:
                    var, loop, gate, ch, n, ts = row
                var = var.strip()
                loop, gate, ch, n = map(int, (loop, gate, ch, n))
                if not var or variable not in (None, var):
                    raise ValueError("每个文件须对应一个非空 Variable")
                variable = var
                if min(loop, gate, ch) < 1 or ch > 8:
                    raise ValueError("Loop、Gate 或通道编号无效")
                key = (loop, gate, ch)
                if key in seen:
                    raise ValueError(f"重复记录 {key}")
                seen.add(key)
                times = np.fromiter(map(int, ts.split()), dtype=np.int64)
                if n != len(times) or (times < 0).any():
                    raise ValueError("总计数与时间戳不符或时间戳为负")
                if header == WIDTH_HEADER and (times > duration).any():
                    raise ValueError("时间戳超出该 Gate 门宽")
                records.setdefault(ch, []).append((loop, gate, n, times))
            except (ValueError, OverflowError) as exc:
                raise ValueError(f"{path.name} 第 {reader.line_num} 行 · {exc}") from exc
    if growing and not records:
        return None
    if not records:
        raise ValueError(f"{path.name} 没有 Gate 记录")
    return _assemble(variable, records, widths, seen, path)


def _assemble(variable, records, widths, seen, path=None):
    """Shared channel layout for in-memory gates and imported CSV rows."""
    channels = {}
    pairs = {(l,g) for l,g,ch in seen}
    loops = tuple(sorted({l for l,g in pairs}))
    issues = []
    if len(seen) != len(pairs) * len(records):
        issues.append("部分 Gate 缺少通道行")
    sizes = Counter(l for l,g in pairs)
    if len(set(sizes.values())) > 1 or any(g > sizes[l] for l,g in pairs):
        issues.append("Loop 的 Gate 数不同或编号不连续")
    for ch, entries in sorted(records.items()):
        l,g,n,t = zip(*entries)
        durations = np.array([widths[x,y] for x,y in zip(l,g)],dtype=np.int64) if widths else None
        channels[ch] = Channel(np.array(l), np.array(g), np.array(n), np.concatenate(t),durations)
    return Data(path, variable, loops, channels, tuple(issues))


def from_gates(gates):
    """Convert an iterable of complete Gate objects to the same mapping as load_files."""
    groups = {}
    for g in gates:
        v = g.variable
        if not v or min(g.loop,g.gate,g.duration_ps) < 1 or not g.tags:
            raise ValueError("Invalid gate metadata or missing channel data")
        if v not in groups:
            groups[v] = ({}, {}, set())
        records, widths, seen = groups[v]
        key = (g.loop,g.gate)
        if key in widths:
            raise ValueError(f"Duplicate gate {v} / {key}")
        widths[key] = g.duration_ps
        for ch, tags in g.tags.items():
            times = np.asarray(tags,dtype=np.int64)
            if (not 1 <= ch <= 8 or times.ndim != 1 or
                    (times < 0).any() or (times > g.duration_ps).any()):
                raise ValueError(f"Invalid channel or timestamp at {v} / {key} / CH{ch}")
            seen.add((*key,ch))
            records.setdefault(ch,[]).append((*key,len(times),times))
    if not groups:
        raise ValueError("No gates to analyze")
    return {v:_assemble(v,*groups[v]) for v in sorted(groups,key=variable_key)}


def variable_key(var):
    try:
        value = Decimal(var)
        if value.is_finite():
            return (0, value, var)
    except InvalidOperation:
        pass
    return (1, var.casefold(), var)


SUFFIXES = (".csv", ".h5", ".hdf5")


def photon_files(folder):
    folder = Path(folder)
    if (folder / "photondata").is_dir():
        folder /= "photondata"
    return sorted(p for p in folder.iterdir() if p.is_file() and p.suffix.lower() in SUFFIXES)


def load_folder(folder):
    return load_files(photon_files(folder))


def load_hdf5(path):
    from .hdf5 import read
    return read(path)


def load_file(path, *, growing=False):
    p = Path(path)
    if p.suffix.lower() in (".h5", ".hdf5"):
        return load_hdf5(p)
    with p.open(encoding="utf-8-sig", errors="replace", newline="") as f:
        if _header(next(csv.reader(f), [])) not in (HEADER, WIDTH_HEADER):
            return None
    return load_csv(p, growing=growing)


def add_variable(data, item):
    """Accept an identical converted copy beside its CSV, never count it twice."""
    old = data.get(item.variable)
    if old is not None:
        if (old.path.with_suffix("") == item.path.with_suffix("") and
                (old.path.suffix.lower()==".csv") != (item.path.suffix.lower()==".csv") and
                old.channels.keys() == item.channels.keys() and
                all(np.array_equal(arr, getattr(item.channels[ch], name))
                    for ch, c in old.channels.items() for name, arr in vars(c).items())):
            if item.path.suffix.lower()==".csv":
                return
        else:
            raise ValueError(f"Variable {item.variable} 重复，请分开处理")
    data[item.variable] = item


def load_files(paths, *, growing=False):
    data = {}
    for p in paths:
        item = load_file(p, growing=growing)
        if item is not None:
            add_variable(data, item)
    if not data:
        raise ValueError("没有找到符合格式的门控 CSV 或 HDF5")
    return dict(sorted(data.items(), key=lambda pair: variable_key(pair[0])))


def _flag(v):
    if isinstance(v, (bool, int, np.bool_, np.integer)) and v in (0, 1):
        return bool(v)
    raise ValueError("Mask 值必须为 0、1 或布尔值")


def all_keys(data):
    return {(v,l) for v,d in data.items() for l in d.loops}


def global_mask(data, predicate):
    """One decision for each distinct Loop number, shared across variables."""
    return {l: _flag(predicate(l)) for l in sorted({l for d in data.values() for l in d.loops})}


def is_global(mask):
    return bool(mask) and isinstance(next(iter(mask)), (int, np.integer))


def make_mask(data, predicate):
    """Adapt an external predicate(variable: str, loop: int) to a complete mask."""
    return {(v,l): _flag(predicate(v,l)) for v,d in data.items() for l in d.loops}


def load_mask(path, data):
    mask = {}
    with Path(path).open(encoding="utf-8-sig", newline="") as f:
        rows = csv.reader(f)
        header = _header(next(rows, []))
        if header not in (("variable","loop","mask"), ("loop","mask")):
            raise ValueError("Mask 表头应为 loop,mask 或 Variable,loop,mask")
        for row in rows:
            if not row:
                continue
            if len(row) != len(header) or row[-1].strip() not in ("0","1"):
                raise ValueError(f"Mask 第 {rows.line_num} 行格式不正确，值仅允许 0 或 1")
            key = int(row[0]) if len(header)==2 else (row[0].strip(), int(row[1]))
            if key in mask:
                raise ValueError(f"Mask 重复 {key}")
            mask[key] = bool(int(row[-1]))
    check_mask(data, mask)
    return mask


def check_mask(data, mask):
    if mask is not None:
        keys = {l for d in data.values() for l in d.loops} if is_global(mask) else all_keys(data)
        missing, extra = keys - mask.keys(), mask.keys() - keys
        if missing or extra:
            raise ValueError(f"Mask 与数据不匹配，缺少 {len(missing)} 项，多出 {len(extra)} 项")
        for v in mask.values():
            _flag(v)


def save_mask(path, data, mask=None):
    check_mask(data, mask)
    with Path(path).open("x", newline="", encoding="utf-8-sig") as f:
        out = csv.writer(f)
        if is_global(mask):
            out.writerow(["loop","mask"])
            out.writerows([l,int(mask[l])] for l in sorted(mask))
            return
        out.writerow(["Variable","loop","mask"])
        for v,d in data.items():
            for l in d.loops:
                out.writerow([v,l,int(mask is None or mask[v,l])])


def selected(d, mask):
    if mask is None:
        return d.loops
    try:
        if is_global(mask):
            return tuple(l for l in d.loops if _flag(mask[l]))
        return tuple(l for l in d.loops if _flag(mask[d.variable,l]))
    except KeyError as exc:
        raise ValueError(f"Mask 缺少 {exc}") from exc


def estimate_width(d, *, channel=None, mask=None):
    """Estimate time from opening to the final falling edge, not the optical FWHM.

    Use 50 ns bins independent of the display bin, and require a populated,
    approximately flat final microsecond. A decaying or sparse trace cannot
    distinguish missing light from an already closed gate.
    """
    traces = analyze(d, bin_us=0.05, mask=mask)
    if channel is None:
        channel = max(traces, key=lambda k: sum(n*f for n,f in traces[k].histogram.items()))
    if channel not in traces or not traces[channel].n_gates:
        raise ValueError("所选通道没有可用的 Gate")
    s = traces[channel]
    hits = s.trace * s.n_gates
    active = np.flatnonzero(hits > 0)
    error = "末端信号不足或无稳定平台，请选择明亮的参考曲线或手动输入门宽"
    if not len(active) or active[-1] < 20:
        raise ValueError(error)
    edge = int(active[-1])
    plateau = hits[edge-20:edge]
    level = float(np.median(plateau))
    if (level < 10 or np.count_nonzero(plateau) < 19
            or not 0.7 <= plateau[-10:].sum()/max(1,plateau[:10].sum()) <= 1.3
            or plateau.std() > 0.45*level or hits[edge] > 1.6*level):
        raise ValueError(error)
    fraction = min(1.0, hits[edge]/level)
    return round((edge + fraction)*0.05,6), channel


RATE_UNITS = {"cps": 1, "kcps": 1000, "Mcps": 1_000_000}


def rate_factor(unit, gate_us):
    """Multiplier from photons per gate to the requested rate for a fixed width."""
    if unit == "counts" or gate_us is None:
        return 1.0
    if unit not in RATE_UNITS or not np.isfinite(gate_us) or round(gate_us*1e6) < 1:
        raise ValueError("请选择计数率单位并填写有效的 Gate 宽度")
    return 1e12 / round(gate_us*1e6) / RATE_UNITS[unit]


def trace_values(stats, unit="counts"):
    """Normalize each bin by its own duration, including a shortened final bin."""
    if unit == "counts":
        return stats.trace
    if stats.exposure_ps is not None:
        return np.divide(stats.trace * stats.n_gates * (1e12/RATE_UNITS[unit]), stats.exposure_ps,
                         out=np.full_like(stats.trace,np.nan), where=stats.exposure_ps>0)
    widths_ps = np.diff(np.rint(stats.edges_us*1e6))
    return stats.trace * (1e12 / RATE_UNITS[unit]) / widths_ps


def edges_for(d, bin_us, gate_us=None):
    width = round(float(bin_us)*1_000_000)
    if width < 1:
        raise ValueError("Bin 至少 1 ps")
    last = max(int(c.times_ps.max(initial=0)) for c in d.channels.values())
    end = None
    if d.measured:
        end = max(int(c.durations_ps.max()) for c in d.channels.values())
    elif gate_us is not None:
        rate_factor("cps", gate_us)
        end = round(gate_us*1e6)
        if last >= end:
            raise ValueError(f"Variable {d.variable} 存在 {last/1e6:g} μs 的点击，请核对 Gate 宽度")
    bins = (end+width-1)//width if end else last // width + 1
    if bins > 200000:
        raise ValueError("分箱超过 200000，请增大 Bin")
    edges = np.arange(bins+1, dtype=np.int64) * width
    if end:
        edges[-1] = end
    return edges


def analyze(d, *, bin_us=1.0, mask=None, gate_us=None):
    """Return per-channel mean photon arrivals/bin/gate and count frequencies."""
    keep = selected(d, mask)
    edges = edges_for(d, bin_us, gate_us)
    result = {}
    for ch,c in d.channels.items():
        valid = np.isin(c.loops, keep)
        counts = c.counts[valid]
        times = c.times_ps if valid.all() else c.times_ps[np.repeat(valid,c.counts)]
        n = len(counts)
        exposure = durations = None
        if d.measured:
            durations = c.durations_ps[valid]
            # Total overlap with each time bin, O(gates log gates + bins log gates).
            ordered = np.sort(durations)
            pos = np.searchsorted(ordered,edges)
            area = np.r_[0.,np.cumsum(ordered,dtype=float)][pos] + edges.astype(float)*(n-pos)
            exposure = np.diff(area)
            # A tag preceding the closing edge may have the same integer timestamp.
            times = np.minimum(times, np.repeat(durations-1,counts))
        trace = (np.bincount(times // round(float(bin_us)*1e6), minlength=len(edges)-1)/n
                 if n else np.full(len(edges)-1, np.nan))
        hist = dict(sorted(Counter(map(int, counts)).items()))
        result[ch] = Statistics(n, len(np.unique(c.loops[valid])),
            float(counts.mean()) if n else float("nan"), hist, edges/1e6, trace, exposure, durations, counts)
    return result


@dataclass(frozen=True)
class Trend:
    count: float
    count_sem: float
    rate: float
    rate_sem: float
    samples: int


def _ratio_sem(y, weights):
    # Linearized SE for sum(y)/sum(weights). Equal exposures give s/sqrt(n).
    n = len(y)
    if not n:
        return np.nan, np.nan
    total = weights.sum()
    mean = y.sum()/total
    if n == 1:
        return float(mean), np.nan
    residual = y - mean*weights
    sem = np.sqrt(n/(n-1) * np.sum(residual**2))/total
    return float(mean), float(sem)


def trends(data, mask=None, *, unit="cps", gate_us=None, sem_by="gate"):
    """Both means and +/- one SEM, using independent gates or loop clusters."""
    if unit not in RATE_UNITS or sem_by not in ("gate","loop"):
        raise ValueError("Check rate unit and SEM sampling unit")
    check_mask(data,mask)
    result = {}
    for v,d in data.items():
        keep = selected(d,mask)
        result[v] = {}
        for ch,c in d.channels.items():
            valid = np.isin(c.loops,keep)
            y = c.counts[valid].astype(float)
            gates = np.ones_like(y)
            durations = c.durations_ps[valid].astype(float) if d.measured else None
            if sem_by == "loop":
                indices = np.unique(c.loops[valid],return_inverse=True)[1]
                y = np.bincount(indices,weights=y)
                gates = np.bincount(indices)
                if durations is not None:
                    durations = np.bincount(indices,weights=durations)
            count, count_sem = _ratio_sem(y,gates)
            if durations is not None:
                rate, rate_sem = _ratio_sem(y,durations)
                scale = 1e12/RATE_UNITS[unit]
            elif gate_us is not None:
                rate, rate_sem = count,count_sem
                scale = rate_factor(unit,gate_us)
            else:
                rate = rate_sem = np.nan
                scale = 1.
            result[v][ch] = Trend(count,count_sem,rate*scale,rate_sem*scale,len(y))
    return result


def mean_counts(data, mask=None, *, unit="counts", gate_us=None):
    """Mean photons per measured Gate, grouped by variable and channel."""
    check_mask(data, mask)
    result = {}
    for v,d in data.items():
        keep = selected(d, mask)
        result[v] = {}
        for ch,c in d.channels.items():
            valid = np.isin(c.loops,keep)
            counts = c.counts[valid]
            mean = float(counts.mean()) if counts.size else float("nan")
            if unit != "counts":
                if d.measured and counts.size:
                    mean *= 1e12 / c.durations_ps[valid].mean() / RATE_UNITS[unit]
                elif not d.measured:
                    mean = mean * rate_factor(unit,gate_us) if gate_us else float("nan")
            result[v][ch] = mean
    return result


def distribution(stats, unit, gate_us=None):
    """Return a common rate-bin spacing and per-channel gate frequencies."""
    measured = any(s.durations_ps is not None for s in stats.values())
    if unit == "counts" or not measured:
        return rate_factor(unit,gate_us), {ch:s.histogram for ch,s in stats.items()}
    durations = np.concatenate([s.durations_ps for s in stats.values()])
    if not len(durations):
        return 1., {ch:{} for ch in stats}
    typical = float(np.median(durations))
    step = 1e12 / RATE_UNITS[unit] / typical
    if np.ptp(durations) > typical * 0.001:
        step /= 10
    hist = {}
    for ch,s in stats.items():
        rates = s.gate_counts / s.durations_ps * (1e12/RATE_UNITS[unit])
        keys = np.floor(rates / step + .5).astype(np.int64)
        hist[ch] = dict(sorted(Counter(map(int,keys)).items()))
    return step,hist


def export(folder, data, *, bin_us=1.0, mask=None, unit="counts", gate_us=None, estimate_ref=None, sem_by="gate"):
    """Export in a fresh folder to protect the original files."""
    from contextlib import ExitStack
    check_mask(data, mask)
    if unit not in ("counts", *RATE_UNITS):
        raise ValueError("Unknown rate unit")
    rate = unit != "counts"
    whole = rate and (gate_us is not None or any(d.measured for d in data.values()))
    rate_unit = unit if rate else "cps"
    means = trends(data,mask,unit=rate_unit,gate_us=gate_us,sem_by=sem_by)
    fixed_width = None if estimate_ref else gate_us
    for d in data.values():
        edges_for(d,bin_us,fixed_width)
    path = Path(folder)
    path.mkdir(parents=True, exist_ok=False)
    save_mask(path/"mask.csv", data, mask)
    with ExitStack() as stack:
        def writer(name, columns):
            out = csv.writer(stack.enter_context((path/name).open("x", newline="", encoding="utf-8-sig")))
            out.writerow(["Variable","channel",*columns])
            return out
        avg = writer("mean_count.csv", ["loops","gates","mean_count_per_gate","sem_count_per_gate",
                "gate_us","width_source",f"mean_{rate_unit}",f"sem_{rate_unit}","sem_by","sem_n"])
        hist = writer("histogram.csv", ["count","gates"])
        if whole:
            rhist = writer("rate_histogram.csv", [f"center_{unit}",f"step_{unit}","gates"])
        trace = writer("time_trace.csv", ["left_us","right_us","mean_photons_per_gate"] + ([unit] if rate else []))
        for v,d in data.items():
            stats = analyze(d,bin_us=bin_us,mask=mask,gate_us=fixed_width)
            step, bins = distribution(stats,unit,gate_us)
            for ch,s in stats.items():
                duration = (s.durations_ps.mean()/1e6 if s.n_gates else "") if d.measured else gate_us
                source = "duration_ps" if d.measured else (estimate_ref or "manual" if gate_us else "unknown")
                mean = means[v][ch]
                numbers = [mean.count,mean.count_sem,duration,source,mean.rate,mean.rate_sem]
                avg.writerow([v,ch,s.n_loops,s.n_gates,
                              *["" if isinstance(t,float) and not np.isfinite(t) else t for t in numbers],
                              sem_by,mean.samples])
                if s.n_gates:
                    hist.writerows([v,ch,k,n] for k,n in s.histogram.items())
                    if whole and (d.measured or gate_us):
                        rhist.writerows([v,ch,k*step,step,n] for k,n in bins[ch].items())
                    rates = trace_values(s, unit)
                    trace.writerows([v,ch,a,b,y] + ([z] if rate else [])
                                    for a,b,y,z in zip(s.edges_us,s.edges_us[1:],s.trace,rates))
    return path

