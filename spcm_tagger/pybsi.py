"""Read-only PyBSI discovery. Resolve once, before opening a gate stream."""
from configparser import ConfigParser, Error
import json
import os
from pathlib import Path
import subprocess

from .tagger import Cancelled


def local_ini():
    if os.name != "nt":
        raise ValueError("请指定 PyBSI CONFIG.ini 或保存父目录")
    cmd = ("[Console]::OutputEncoding=[Text.Encoding]::UTF8\n"
           "Get-Process -Name PyBSI_AOD,PyBSI -ErrorAction SilentlyContinue | "
           "Select-Object -ExpandProperty Path -Unique")
    result = subprocess.run(["powershell.exe", "-NoProfile", "-NonInteractive", "-Command", cmd],
                            capture_output=True, encoding="utf-8-sig", errors="replace",
                            creationflags=subprocess.CREATE_NO_WINDOW, timeout=6)
    paths = {Path(p.strip()).with_name("CONFIG.ini") for p in result.stdout.splitlines() if p.strip()}
    if len(paths) > 1:
        raise ValueError("存在多个 PyBSI 实例，请指定 CONFIG.ini")
    return next(iter(paths), None)


def parent_from_ini(path):
    cfg = ConfigParser(interpolation=None, strict=False)
    with path.open(encoding="utf-8-sig") as f:
        cfg.read_file(f)
    value = cfg.get("Camera_Default_Settings", "last_save_folder").strip().strip('"')
    if not value:
        raise ValueError("PyBSI 尚未设置保存父目录")
    return (path.parent / Path(value).expanduser()).resolve()


def discover(base):
    """Accept a save parent, an exact collection or a numbered run."""
    base = base.resolve()
    if (base / "experiment.json").is_file():
        collections = [base]
    else:
        collections = [p for p in base.iterdir() if p.is_dir() and not p.is_symlink()]
    active = []
    for collection in collections:
        if collection.resolve().parent != base and collection != base:
            continue
        records = [collection]
        runs = collection / "runs"
        if runs.is_dir() and runs.resolve() == runs:
            records.extend(p for p in runs.iterdir() if p.name.isdigit() and p.resolve() == p)
        for record in records:
            try:
                meta = json.loads((record / "experiment.json").read_text(encoding="utf-8-sig"))
            except FileNotFoundError:
                continue
            if meta.get("status") != "running":
                continue
            root = collection
            if collection == base and base.parent.name == "runs" and base.name.isdigit():
                root = base.parent.parent
            images = (record / meta.get("images_relative", "images")).resolve()
            owner = images.parent
            if images.name != "images" or not (owner == root or
                    (owner.parent == root / "runs" and owner.name.isdigit())):
                raise ValueError(f"PyBSI images 路径异常 · {record}")
            dest = owner / "photondata"
            if dest.resolve() != dest:
                raise ValueError(f"photondata 指向其他位置 · {dest}")
            active.append((dest, int(meta.get("cycle") or 1), record, images.is_dir()))
    if len(active) > 1:
        raise ValueError("多个 running 记录，请指定本次实验目录或 runs 编号目录 · " +
                         " | ".join(str(item[2]) for item in active))
    if active and active[0][3]:
        return active[0][:2]


def wait_for_run(source, stop, report=None):
    """source is a CONFIG.ini path, camera parent, or True for the running EXE."""
    previous = None
    path = None if source is True else Path(source).expanduser().resolve()
    while not stop.is_set():
        if path is None:
            path = local_ini()
        message = "等待 PyBSI 启动 · 也可手动指定 CONFIG.ini"
        if path is not None:
            try:
                base = parent_from_ini(path) if path.suffix.lower() == ".ini" and not path.is_dir() else path
                found = discover(base)
                if found and not stop.is_set():
                    return found
                message = f"等待 PyBSI 创建实验和 images · {base}"
            except (Error, FileNotFoundError, PermissionError, json.JSONDecodeError, UnicodeError) as exc:
                message = f"等待 PyBSI · {exc}"
        if report and previous != message:
            report(message)
            previous = message
        stop.wait(2 if path is None else 0.4)
    raise Cancelled()
