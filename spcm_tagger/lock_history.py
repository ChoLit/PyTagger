"""LabVIEW-compatible, headerless Cav1 history. No instrument access."""
from collections import Counter
from datetime import datetime
from decimal import Decimal, InvalidOperation
from pathlib import Path
import os
import re
import tempfile
import threading

NAME="CAVITY_LOCK_LOG.csv"
DEMO="demo_"+NAME
_guard=threading.RLock()


def _rows(raw,path):
    rows=[]
    for i,line in enumerate(raw.decode("utf-8-sig").splitlines(),1):
        if not line.strip():
            continue
        try:
            date,time,rf,width=(x.strip() for x in line.split(","))
            y,m,d=map(int,date.split("/"))
            h,minute,sec=map(int,time.split(":"))
            stamp=datetime(y,m,d,h,minute,sec)
            a,b=Decimal(rf),Decimal(width)
            if not a.is_finite() or not b.is_finite():raise ValueError()
        except (ValueError,InvalidOperation,OverflowError):
            raise ValueError(f"{path} 第 {i} 行不是四列锁腔记录，已保留原文件") from None
        rows.append(((stamp,a,b),line))
    return rows


def read(path):
    path=Path(path)
    return _rows(path.read_bytes(),path) if path.exists() else []


def append(folder,sim,hz,width):
    path=Path(folder)/(DEMO if sim else NAME)
    path.parent.mkdir(parents=True,exist_ok=True)
    with _guard:
        now=datetime.now()
        row=f"{now:%Y/%m/%d,%H:%M:%S},{hz},{width}\r\n".encode("ascii")
        try:
            with path.open("a+b") as f:
                if f.seek(0,2):
                    f.seek(-1,2)
                    if f.read(1) not in (b"\n",b"\r"):row=b"\r\n"+row
                f.write(row)
        except OSError as exc:
            raise OSError(f"RF 已读回，但锁腔日志未写入 {path}。请检查权限或关闭 Excel。记录 {row.decode().strip()} · {exc}") from exc
    return path


def merge(folder,sources):
    """Max multiplicity per record across copies preserves equal same-second events."""
    dest=Path(folder)/NAME
    with _guard:
        original=dest.read_bytes() if dest.exists() else b""
        rows=_rows(original,dest)
        initial=len(rows)
        seed=None
        counts=Counter(key for key,line in rows)
        for path in map(Path,sources):
            if path.name.lower().startswith("demo_"):
                raise ValueError("模拟日志不能导入实机历史")
            raw=path.read_bytes()
            if raw==original or raw==seed:continue
            if not original and seed is None:seed=raw
            seen=Counter()
            for key,line in _rows(raw,path):
                seen[key]+=1
                if seen[key]>counts[key]:
                    rows.append((key,line))
                    counts[key]+=1
        if len(rows)==initial:return 0
        rows.sort(key=lambda item:item[0][0])
        data=("".join(line+"\r\n" for _,line in rows)).encode("utf-8")
        if seed and len(rows)==len(_rows(seed,"history")):
            data=seed
        dest.parent.mkdir(parents=True,exist_ok=True)
        with tempfile.NamedTemporaryFile(dir=dest.parent,delete=False,suffix=".tmp") as f:
            tmp=Path(f.name)
            f.write(data)
            f.flush()
            os.fsync(f.fileno())
        try:
            if original:
                backup=dest.with_suffix(f".{datetime.now():%Y%m%d_%H%M%S_%f}.bak")
                with backup.open("xb") as b:b.write(original)
            if (dest.read_bytes() if dest.exists() else b"")!=original:
                raise RuntimeError("合并期间锁腔日志已更新，请稍后重试")
            os.replace(tmp,dest)
        finally:
            tmp.unlink(missing_ok=True)
        return len(rows)-initial


def previous(root):
    """Only inherit from the same project's numbered release layout."""
    root=Path(root).resolve()
    def version(p):
        match=re.fullmatch(r"release_(\d+)\.(\d+)\.(\d+)(?:_portable)?",p.name)
        return tuple(map(int,match.groups())) if match else ()
    current=version(root.parent)
    if not current or root.name!="SPCM_TimeTagger":return []
    project=root.parent.parent
    sources=[project/NAME]
    for release in sorted(project.glob("release_*"),key=version):
        if version(release) and version(release)<current:
            sources.append(release/root.name/NAME)
    return [p for p in sources if p.is_file()]


def inherit(root):
    sources=previous(root)
    return merge(root,sources) if sources else 0
