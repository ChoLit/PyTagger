"""ROI and paired-loop comparisons, independent of Qt."""
from dataclasses import dataclass
import numpy as np
from . import analysis as a


def interval(start_us, stop_us):
    start, stop = (round(float(x)*1e6) for x in (start_us,stop_us))
    if not 0 <= start < stop <= 2**63-1:
        raise ValueError("Time ROI 要求 0 ≤ 起点 < 终点（μs）")
    return start, stop


def crop(data, bounds):
    """Apply [start,stop) to every selected gate, preserving zero-count gates."""
    start,stop=bounds
    channels={}
    for ch,c in data.channels.items():
        if c.durations_ps is not None and np.any(c.durations_ps < stop):
            raise ValueError("Time ROI 超过所选 Gate 的实测门宽，请缩短终点")
        take=(c.times_ps>=start)&(c.times_ps<stop)
        offsets=np.r_[0,np.cumsum(c.counts,dtype=np.int64)]
        prefix=np.r_[0,np.cumsum(take,dtype=np.int64)]
        counts=np.diff(prefix[offsets])
        channels[ch]=a.Channel(c.loops,c.gates,counts,c.times_ps[take]-start,
                               np.full(len(counts),stop-start,dtype=np.int64))
    return a.Data(data.path,data.variable,data.loops,channels,data.warnings)


def loop_means(data):
    """Map physical loop numbers to within-loop mean counts per gate."""
    out={}
    for ch,c in data.channels.items():
        ids,idx,n=np.unique(c.loops,return_inverse=True,return_counts=True)
        y=np.bincount(idx,weights=c.counts)/n
        out[ch]=dict(zip(map(int,ids),map(float,y)))
    return out


OPERATIONS=("A + B","A − B","A / B","(A − B) / (A + B)","(A − C) / (B − C)")


@dataclass
class Comparison:
    loops: np.ndarray
    values: np.ndarray
    mean: float
    sem: float
    excluded: int


def compare(groups, terms, operation):
    if operation not in OPERATIONS:
        raise ValueError("未知运算")
    n=3 if operation==OPERATIONS[4] else 2
    cols=[groups[g][ch] for g,ch in terms[:n]]
    if len(cols)!=n or any(col.keys()!=cols[0].keys() for col in cols):
        raise ValueError("各项必须使用同一批 Loop")
    ids=np.array(sorted(cols[0]),dtype=np.int64)
    arrays=[np.array([col[i] for i in ids],float) for col in cols]
    x,y=arrays[:2]
    if operation==OPERATIONS[0]:
        v=x+y
    elif operation==OPERATIONS[1]:
        v=x-y
    else:
        if operation==OPERATIONS[3]:
            x,y=x-y,x+y
        elif operation==OPERATIONS[4]:
            x,y=x-arrays[2],y-arrays[2]
        v=np.divide(x,y,out=np.full_like(x,np.nan),where=y!=0)
    valid=np.isfinite(v)
    values=v[valid]
    k=len(values)
    return Comparison(ids[valid],values,float(values.mean()) if k else np.nan,
                      float(values.std(ddof=1)/np.sqrt(k)) if k>1 else np.nan,len(ids)-k)
