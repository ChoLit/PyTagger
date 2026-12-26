"""Persist UI settings alongside the instrument templates."""
from configparser import ConfigParser
from io import StringIO
from .app_paths import HOME, RESOURCES

from PySide6.QtCore import QIODevice, QSaveFile

SETTINGS_PATH = HOME / "config.ini"
TEXT_FIELDS = ("gateTimeout", "repeat", "loops", "signalsEdit", "trigger", "listPath", "runVariable",
               "folder", "rfInput", "center", "factor", "delta", "step", "span",
               "average", "probe", "scanChannels", "settle")
SWITCHES = ("saveData", "calibration", "runCavity",  "showErrors")
CHOICES = ("mode", "output", "sign")


def read_config():
    config = ConfigParser(interpolation=None)
    config.optionxform = str
    path = SETTINGS_PATH if SETTINGS_PATH.exists() else RESOURCES / "config.ini"
    with path.open(encoding="utf-8-sig") as file:
        config.read_file(file)
    if not config.has_section("cav1"):
        raise ValueError("config.ini 缺少 [cav1]")
    legacy = SETTINGS_PATH.with_name("defaults.ini")
    if not config.has_section("fields") and legacy.exists():
        with legacy.open(encoding="utf-8-sig") as file:
            config.read_file(file)
    return config


def save_defaults(ui, inputs):
    config = read_config()
    config["fields"] = {key: getattr(ui, key).text() for key in TEXT_FIELDS}
    if hasattr(ui, "destination"):
        config["storage"] = {"format": ("csv", "hdf5")[ui.fileFormat.currentIndex()]}
        config["pybsi"] = dict(mode=str(ui.destination.currentIndex()),
                               ini=ui.cameraIni.text(), parent=ui.cameraBase.text())
    config["cav1"]["address"] = ui.address.currentText()
    config["switches"] = {key: str(getattr(ui, key).isChecked()) for key in SWITCHES}
    config["choices"] = {key: str(getattr(ui, key).currentIndex()) for key in CHOICES}
    for ch, values in inputs.items():
        config[f"CH{ch}"] = {key: str(value) for key, value in values.items()}

    write_config(config)


def write_config(config):
    out = StringIO()
    config.write(out)
    data = out.getvalue().encode("utf-8")
    target = QSaveFile(str(SETTINGS_PATH))
    if not target.open(QIODevice.OpenModeFlag.WriteOnly):
        raise OSError(target.errorString())
    if target.write(data) != len(data) or not target.commit():
        raise OSError(target.errorString())


def load_defaults(ui, inputs):
    config = read_config()
    switches = {key: config.getboolean("switches", key, fallback=getattr(ui, key).isChecked())
                for key in SWITCHES}
    choices = {key: config.getint("choices", key, fallback=-1)
               for key in CHOICES}
    restored = {}
    for ch, values in inputs.items():
        level = config.getfloat(f"CH{ch}", "level_V", fallback=values["level_V"])
        delay = config.getint(f"CH{ch}", "delay_ps", fallback=values["delay_ps"])
        if not 0 <= level <= 2.5 or not -(2**63) < delay < 2**63:
            raise ValueError(f"CH{ch} 的电平或延迟无效")
        restored[ch] = {"level_V": level, "delay_ps": delay}
    inputs.update(restored)
    for key in TEXT_FIELDS:
        field = getattr(ui, key)
        value = config.get("fields", key, fallback=field.text())
        if key != "folder" or value:
            field.setText(value)
    if config.getboolean("switches", "reverse", fallback=False):
        order = ui.signalsEdit.text().replace("，", ",").split(",")
        order[:2] = reversed(order[:2])
        ui.signalsEdit.setText(",".join(v.strip() for v in order))
    ui.address.setEditText(config.get("fields", "address", fallback=ui.address.currentText()))
    for key, checked in switches.items():
        getattr(ui, key).setChecked(checked)
    for key in CHOICES:
        combo = getattr(ui, key)
        if 0 <= choices[key] < combo.count():
            combo.setCurrentIndex(choices[key])
    return choices
