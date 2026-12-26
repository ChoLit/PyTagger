"""Keep writable files outside the temporary PyInstaller extraction directory."""
import sys
from pathlib import Path


HOME = Path(sys.executable).resolve().parent if getattr(sys, "frozen", False) else Path.cwd()
RESOURCES = HOME if getattr(sys, "frozen", False) else Path(__file__).resolve().parent


def config_path():
    override = HOME / "config.ini"
    return override if override.exists() else RESOURCES / "config.ini"

