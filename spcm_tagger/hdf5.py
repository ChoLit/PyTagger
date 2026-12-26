"""SPCM single-variable HDF5. Flat signed 64-bit arrays are MATLAB-readable."""
import csv
from pathlib import Path
from time import monotonic

import numpy as np

SCHEMA = "spcm-tagger-1"
COLUMNS = ("loop", "gate", "channel", "count", "offset", "timestamp_ps")


def library():
    try:
        import h5py
    except ImportError as exc:
        raise RuntimeError("HDF5 需要 h5py，请安装完整版本或运行 pip install h5py") from exc
    return h5py


class Writer:
    """One owner thread. Only mark a structurally closed file as readable."""
    def __init__(self, h, variable, widths=True):
        self.h = h
        h.attrs.update(schema=SCHEMA, complete=0, Variable=str(variable))
        keys = COLUMNS + (("duration_ps",) if widths else ())
        self.buffers = {k: [] for k in keys}
        self.datasets = {k: h.create_dataset(k, (0,), maxshape=(None,), chunks=(8192,),
                         dtype="i8", shuffle=True, compression="gzip", compression_opts=3)
                         for k in keys}
        self.offset = 0
        self.last = monotonic()

    def row(self, loop, gate, channel, duration, tags):
        for key, value in zip(COLUMNS, (loop, gate, channel, len(tags), self.offset)):
            self.buffers[key].append(value)
        if "duration_ps" in self.buffers:
            self.buffers["duration_ps"].append(duration)
        self.buffers["timestamp_ps"].extend(tags)
        self.offset += len(tags)
        if len(self.buffers["loop"]) >= 8192 or len(self.buffers["timestamp_ps"]) >= 262144:
            self.flush()

    def flush(self, force=True):
        if not force and monotonic() - self.last < .5:
            return
        for k, data in self.buffers.items():
            if data:
                ds = self.datasets[k]
                start = len(ds)
                ds.resize(start + len(data), axis=0)
                ds[start:] = data
                data.clear()
        self.h.flush()
        self.last = monotonic()

    def finish(self, status="complete"):
        self.flush()
        self.h.attrs["status"] = status
        self.h.attrs.modify("complete", 1)


def convert(source, target=None):
    source = Path(source)
    target = Path(target) if target else source.with_suffix(".h5")
    previous = csv.field_size_limit(2**31-1)
    try:
        with source.open(encoding="utf-8-sig", newline="") as f, library().File(target, "x") as h:
            rows = csv.DictReader(f)
            names = ["Variable","loop","gate","channel","total count","timestamp"]
            if rows.fieldnames not in (names, names[:-1]+["duration_ps","timestamp"]):
                raise ValueError("Unknown Tagger CSV header")
            writer = None
            for row in rows:
                if writer is None:
                    variable = row["Variable"]
                    writer = Writer(h, variable, "duration_ps" in row)
                tags = list(map(int, row["timestamp"].split()))
                if None in row or variable != row["Variable"] or len(tags) != int(row["total count"]):
                    raise ValueError(f"Inconsistent row {rows.line_num}")
                writer.row(int(row["loop"]), int(row["gate"]), int(row["channel"]),
                           int(row["duration_ps"]) if "duration_ps" in row else None, tags)
            if writer is None:
                raise ValueError("Empty CSV")
            writer.finish()
    finally:
        csv.field_size_limit(previous)
    return target


def read(path):
    from .analysis import Channel, Data
    path = Path(path)
    with library().File(path, "r") as h:
        if h.attrs.get("schema") != SCHEMA:
            raise ValueError(f"{path.name} 不是 PyTagger HDF5")
        if h.attrs.get("complete") != 1:
            raise ValueError(f"{path.name} 尚未正常关闭，请使用 Live 查看实时数据")
        variable = str(h.attrs.get("Variable", "")).strip()
        keys = COLUMNS + (("duration_ps",) if "duration_ps" in h else ())
        if not variable or any(k not in h or h[k].ndim != 1 or h[k].dtype.kind != "i" for k in keys):
            raise ValueError(f"{path.name} HDF5 结构错误")
        n = len(h["loop"])
        if not n or any(len(h[k]) != n for k in keys if k != "timestamp_ps"):
            raise ValueError(f"{path.name} 缺少 Gate 或列长度不一致")
        loops, gates, ids, counts, offsets = (h[k][:].astype(np.int64, copy=False) for k in COLUMNS[:5])
        widths = h["duration_ps"][:] if "duration_ps" in h else None
        ts = h["timestamp_ps"]
        if (loops.min()<1 or gates.min()<1 or ids.min()<1 or ids.max()>8 or counts.min()<0
                or counts.max()>len(ts) or offsets[0]!=0 or offsets.min()<0
                or not np.array_equal(offsets[1:], np.cumsum(counts[:-1]))
                or int(offsets[-1])+int(counts[-1]) != len(ts)):
            raise ValueError(f"{path.name} 通道、计数或时间戳偏移无效")
        order = np.lexsort((ids, gates, loops))
        same = (np.diff(loops[order])==0) & (np.diff(gates[order])==0)
        if np.any(same & (np.diff(ids[order])==0)):
            raise ValueError(f"{path.name} 重复 Gate 通道行")
        if widths is not None and (widths.min()<1 or np.any(same & (np.diff(widths[order])!=0))):
            raise ValueError(f"{path.name} Gate 门宽无效或不一致")
        starts = order[np.r_[True, ~same]]
        unique, sizes = np.unique(loops[starts], return_counts=True)
        channels = {}
        for ch in np.unique(ids):
            idx = ids == ch
            channels[int(ch)] = Channel(loops[idx], gates[idx], counts[idx],
                np.empty(int(counts[idx].sum()), dtype=np.int64), widths[idx] if widths is not None else None)
        # Bound temporary memory independently of total photon count.
        pos = dict.fromkeys(channels, 0)
        for start in range(0, len(ts), 262144):
            block = ts[start:start+262144]
            rows = np.searchsorted(offsets, np.arange(start, start+len(block)), side="right")-1
            if block.min()<0 or (widths is not None and (block>widths[rows]).any()):
                raise ValueError(f"{path.name} 时间戳超出 Gate 门宽")
            labels = ids[rows]
            for ch, channel in channels.items():
                values = block[labels==ch]
                channel.times_ps[pos[ch]:pos[ch]+len(values)] = values
                pos[ch] += len(values)
        issues = []
        if h.attrs.get("status") == "partial":
            issues.append("采集提前结束，仅包含已完成的 Gate")
        if n != len(starts)*len(channels):
            issues.append("部分 Gate 缺少通道行")
        if sizes.min()!=sizes.max() or gates.max()>sizes.min():
            issues.append("Loop 的 Gate 数不同或编号不连续")
        return Data(path, variable, tuple(map(int, unique)), channels, tuple(issues))


if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("files", nargs="+", type=Path)
    for file in parser.parse_args().files:
        print(convert(file))
