import math
import os
import subprocess
import sys
from configparser import Error as ConfigError
from collections import deque
from pathlib import Path
from .app_paths import HOME
from threading import Event
from types import SimpleNamespace

import numpy as np
import pyqtgraph as pg
from PySide6 import QtCore, QtWidgets
from PySide6.QtCore import Qt, QTimer
from PySide6.QtGui import QFont, QIcon

from .cavity import fit_profile, integer_hz, lorentz, scan_rf, settings, source_hz, visa_address
from .panel import FrequencyKeys, PlotCursor, add_row, arrange_panel, nearest_index, setup_channel_rows
from .preferences import load_defaults, save_defaults
from .experiment import Experiment, RateMonitor, validate_variables
from .tagger import default_inputs, TaggerSession
from .ui_mainwindow import Ui_MainWindow


def channels(text):
    result = tuple(int(v) for v in text.replace("，", ",").split(","))
    if len(set(result)) != len(result) or not all(1 <= ch <= 8 for ch in result):
        raise ValueError("通道号为 1 至 8，用逗号分隔，不能重复")
    return result


def positive(field, integer=False, allow_zero=False):
    value = (int if integer else float)(field.text())
    if not math.isfinite(value) or value < 0 or (not allow_zero and value == 0):
        raise ValueError(f"请检查 {field.objectName()} 的数值")
    return value


def read_list(filename, run_cavity=True):
    path = Path(filename)
    try:
        lines = path.read_text(encoding="utf-8-sig").splitlines()
    except UnicodeDecodeError:
        lines = path.read_text(encoding="gb18030").splitlines()
    values = []
    for number, line in enumerate(lines, 1):
        token = line.split("#")[0].strip()
        if not token:
            continue
        if run_cavity:
            try:
                integer_hz(token)
            except ValueError:
                raise ValueError(f"Runlist 第 {number} 行应为单个 δ 数值（Hz）") from None
        values.append(token)
    if not values:
        raise ValueError("Runlist 为空")
    return values


class InputSettingsDialog(QtWidgets.QDialog):
    def __init__(self, parent, inputs):
        super().__init__(parent)
        self.setWindowTitle("Time Tagger 20 · Level / Delay")
        layout = QtWidgets.QVBoxLayout(self)
        grid = QtWidgets.QGridLayout()
        layout.addLayout(grid)
        for col, header in enumerate(("物理通道", "Level (V)", "Delay (ps)")):
            grid.addWidget(QtWidgets.QLabel(header), 0, col)
        self.fields = {}
        for ch in inputs:
            level = QtWidgets.QDoubleSpinBox()
            level.setRange(0, 2.5)
            level.setDecimals(4)
            level.setSingleStep(0.01)
            level.setAlignment(Qt.AlignmentFlag.AlignRight)
            delay = QtWidgets.QLineEdit()
            delay.setAlignment(Qt.AlignmentFlag.AlignRight)
            delay.setMinimumWidth(150)
            self.fields[ch] = level, delay
            grid.addWidget(QtWidgets.QLabel(f"CH{ch}"), ch, 0)
            grid.addWidget(level, ch, 1)
            grid.addWidget(delay, ch, 2)
        self.populate(inputs)
        layout.addWidget(QtWidgets.QLabel("Delay 可正可负，同时作用于上升沿和下降沿。"))
        layout.addWidget(QtWidgets.QLabel("确认后，实机监测、采集和扫描使用新设置。"))
        buttons = QtWidgets.QDialogButtonBox()
        role = QtWidgets.QDialogButtonBox.ButtonRole
        reset = buttons.addButton("恢复出厂值", role.ResetRole)
        reset.clicked.connect(lambda: self.populate(default_inputs()))
        buttons.addButton("取消", role.RejectRole)
        buttons.addButton("确定", role.AcceptRole).setDefault(True)
        buttons.rejected.connect(self.reject)
        buttons.accepted.connect(self.accept)
        layout.addWidget(buttons)

    def populate(self, inputs):
        for ch, (level, delay) in self.fields.items():
            level.setValue(inputs[ch]["level_V"])
            delay.setText(str(inputs[ch]["delay_ps"]))

    def accept(self):
        values = {}
        for ch, (level, delay) in self.fields.items():
            try:
                ps = int(delay.text())
                if not -(2**63) < ps < 2**63:
                    raise ValueError
            except ValueError:
                QtWidgets.QMessageBox.warning(self, "Delay", f"CH{ch} 请填写有效的整数延迟（ps）")
                delay.setFocus()
                delay.selectAll()
                return
            values[ch] = {"level_V": level.value(), "delay_ps": ps}
        self.inputs = values
        super().accept()


class MainWindow(QtWidgets.QMainWindow):
    def __init__(self, classic=False):
        super().__init__()
        self.ui = u = Ui_MainWindow()
        u.setupUi(self)
        self.setWindowTitle(self.windowTitle() + "   v1.7.3")
        icons = Path(__file__).resolve().parent
        self.setWindowIcon(QIcon(str(icons / "tagger.ico")))
        self.worker = None
        self.workbench = None
        self.preview = None
        self.session = TaggerSession()
        u.gateTimeout = QtWidgets.QLineEdit("0")
        u.gateTimeout.setObjectName("gateTimeout")
        u.gateTimeout.setToolTip("每个完整 Gate 的等待上限，单位秒。0 表示无限等待。")
        timeout_row = QtWidgets.QHBoxLayout()
        timeout_row.addWidget(QtWidgets.QLabel("Gate timeout (s)"))
        timeout_row.addWidget(u.gateTimeout)
        u.box18.insertLayout(4, timeout_row)
        self.monitor = None
        self.rate_fields = [getattr(u, f"rate{ch}Value") for ch in range(1, 9)]
        for ch in range(1, 9):
            getattr(u, f"rateLabel{ch}").setSizePolicy(
                QtWidgets.QSizePolicy.Policy.Fixed, QtWidgets.QSizePolicy.Policy.Fixed)
        u.rateStatus.setSizePolicy(QtWidgets.QSizePolicy.Policy.Fixed, QtWidgets.QSizePolicy.Policy.Fixed)
        u.switchLayout.setContentsMargins(8, 4, 8, 4)
        for layout in (u.controlsColumn, u.waveformsColumn, u.cavityColumn, u.resultsColumn):
            layout.setContentsMargins(4, 4, 4, 4)
        for field in self.rate_fields:
            field.setAlignment(Qt.AlignmentFlag.AlignCenter)
            field.setMinimumWidth(68)
            field.setSizePolicy(QtWidgets.QSizePolicy.Policy.Ignored, QtWidgets.QSizePolicy.Policy.Fixed)
        u.rateBar.setToolTip("各物理通道上升沿计数率 · 500 ms 分箱 · 单位 cps")
        self.closing = False
        self.sim_hz = integer_hz(u.rfInput.text())
        self.rf_hz = None
        self.inputs = default_inputs()
        u.channelSettings.clicked.connect(self.edit_inputs)
        self.fit_params = None
        self.points = []
        self.history = deque(maxlen=1000)
        u.address.setEditText(settings()["address"])
        u.address.lineEdit().setPlaceholderText("输入 IP 或 VISA 地址")
        u.address.setMinimumWidth(140)
        u.address.setSizePolicy(QtWidgets.QSizePolicy.Policy.Ignored, QtWidgets.QSizePolicy.Policy.Fixed)
        u.address.setToolTip(u.address.currentText())
        u.saveDefaults.clicked.connect(self.save_preferences)
        self.analysis_button = QtWidgets.QPushButton("数据分析…")
        self.analysis_button.setToolTip("独立窗口分析已保存的 CSV / HDF5，采集期间也可打开")
        self.analysis_button.clicked.connect(self.open_analysis)
        u.box94.insertWidget(1, self.analysis_button)
        self.analysis_button.setSizePolicy(QtWidgets.QSizePolicy.Fixed, QtWidgets.QSizePolicy.Fixed)
        u.rfInput.setToolTip("点击数字定位，滚轮调节后自动写入 AWG。键入或方向键修改后按 Enter 或 Set RF。")
        u.rfInput.returnPressed.connect(u.setRf.click)
        u.delta.returnPressed.connect(u.setFreq.click)
        u.signalsEdit.setToolTip("按输入顺序显示并保存，例如 2,1,3。信号通道不能重复或占用触发通道。")
        u.scanChannels.setToolTip("多个通道以逗号分隔，每次测量返回所选通道光子数之和")
        u.factor.setToolTip("双程 AOM 取 +2 或 -2。光频移 = N × AWG 频率，AWG = (f₀ + δ) / N。")
        u.center.setToolTip("带符号的中心光频移。N 为负时，中心光频移也应为负。")
        u.delta.setToolTip("光学失谐，单位 Hz。Apply Fit 自动取 δ = 0。")
        u.listPath.setPlaceholderText("每行一个 Variable")
        u.listPath.setToolTip("Runlist Cav 开启时每行填写光学失谐 δ (Hz)，关闭时填写文件名变量")
        u.read.setToolTip("读取信源当前频率（Hz）")
        u.folder.setText(str(HOME / "data"))
        try:
            load_defaults(u, self.inputs)
            self.sim_hz = integer_hz(u.rfInput.text())
        except (OSError, ConfigError, ValueError) as exc:
            u.status.setText(f"读取默认设置失败 · {exc}")
        u.address.setToolTip(u.address.currentText())
        if self.inputs != default_inputs():
            u.channelSettings.setText("CH1–8   Level / Delay... *")
        if not classic:
            arrange_panel(u)
        setup_channel_rows(u)
        self.classic = classic
        self.cursors = {}
        u.status.setWordWrap(True)
        u.status.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        u.coords.setText("滚轮缩放 · 左键平移 · 点击图中 A 恢复自动范围")
        self.traces, self.histograms, self.headers = [], [], []
        self.dots, self.gate_bounds, self.lines = [], [], []
        self.spectrum = self.graph(u.spectrumLayout, "Hz", "cps", light=True)
        self.spectrum.setLabel("bottom", "Optical shift (MHz)", color="#151515" if classic else "#98aab5")
        self.spectrum.getAxis("bottom").setScale(1e-6)
        self.spectrum.setXRange(0, 1e6, padding=0)
        self.spectrum.setLabel("left", "Count rate (cps)", color="#151515" if classic else "#98aab5")
        self.errors = pg.ErrorBarItem(pen=pg.mkPen("#476d91", width=1.2))
        self.spectrum.addItem(self.errors)
        self.fitted = self.spectrum.plot(pen=pg.mkPen("#d13917" if classic else "#dd9063", width=2), antialias=True)
        self.measured = self.spectrum.plot(pen=None, symbol="o", symbolSize=6,
                                           symbolBrush="#104f89" if classic else "#68b6da", symbolPen=None)
        self.scan_redraw = QTimer(self)
        self.scan_redraw.setSingleShot(True)
        self.scan_redraw.setInterval(40)
        self.scan_redraw.timeout.connect(self.draw_scan)
        u.showErrors.toggled.connect(self.update_error_visibility)
        u.resetSpectrum.clicked.connect(self.reset_spectrum)
        try:
            selected = self.signal_order()
        except ValueError:
            selected = (1, 2)
        self.prepare_traces(selected)
        u.signalsEdit.editingFinished.connect(self.refresh_channels)
        u.closeButton.clicked.connect(self.close)
        u.stopScan.clicked.connect(self.cancel)
        for label in (u.status, u.fitStatus, u.gateStatus, u.coords):
            label.setWordWrap(True)
            label.setMinimumWidth(60)
            label.setSizePolicy(QtWidgets.QSizePolicy.Policy.Ignored,
                                QtWidgets.QSizePolicy.Policy.Preferred)
        u.status.setMinimumWidth(340)
        for field in u.centralwidget.findChildren(QtWidgets.QLineEdit):
            field.setMinimumWidth(42)
            field.setSizePolicy(QtWidgets.QSizePolicy.Policy.Ignored,
                                QtWidgets.QSizePolicy.Policy.Fixed)
        self.actions = [u.run, u.runList, u.scan, u.read, u.setFreq, u.setRf, u.applyFit, u.refreshVisa]
        for button in self.actions:
            button.clicked.connect(lambda checked=False, b=button: self.start(b.objectName()))
        u.fit.clicked.connect(self.fit)
        u.stop.clicked.connect(self.cancel)
        u.browse.clicked.connect(self.browse)
        u.openList.clicked.connect(self.open_list)
        for combo in (u.mode, u.output, u.sign):
            combo.currentIndexChanged.connect(self.invalidate)
        for combo in (u.mode, u.output):
            combo.currentIndexChanged.connect(self.reset_source)
        u.address.currentTextChanged.connect(self.reset_source)
        u.address.currentTextChanged.connect(u.address.setToolTip)
        u.address.currentTextChanged.connect(self.invalidate)
        u.mode.currentIndexChanged.connect(self.refresh_monitor)
        u.factor.textChanged.connect(self.invalidate)
        u.factor.textChanged.connect(self.update_optical_shift)
        self.frequency_keys = [
            FrequencyKeys(field, minimum) for field, minimum in (
                (u.rfInput, 1), (u.center, None), (u.delta, None),
                (u.step, 1), (u.span, 1), (u.factor, None))
        ]
        self.rf_timer = QTimer(self)
        self.rf_timer.setSingleShot(True)
        self.rf_timer.setInterval(180)
        self.rf_timer.timeout.connect(self.commit_wheel_rf)
        # Any new text cancels the previous wheel target. Only an RF wheel
        # gesture starts the timer again, never a readback or a keyboard edit.
        u.rfInput.textChanged.connect(self.rf_timer.stop)
        self.frequency_keys[0].wheelChanged.connect(self.rf_timer.start)
        for field in (u.rfInput, u.center, u.delta, u.span, u.step):
            field.editingFinished.connect(lambda f=field: self.normalize_hz(f))
        self.busy(False)
        if classic:
            self.setStyleSheet(Path(__file__).with_name("panel.qss").read_text(encoding="utf8"))
        else:
            from .workspace import Workspace
            self.workspace = Workspace(self)
        if u.mode.currentIndex() == 1:
            self.refresh_monitor()

    def notify(self, text, error=False):
        self.ui.status.setText(text)
        if hasattr(self, "workspace"):
            self.workspace.message(text, error or "失败" in text)

    def normalize_hz(self, field):
        try:
            value = integer_hz(field.text())
        except ValueError as exc:
            self.notify(str(exc), True)
            return
        if field.text() != str(value):
            field.setText(str(value))

    def save_preferences(self):
        try:
            u = self.ui
            selected = self.signal_order()
            if positive(u.trigger, True) > 8 or int(u.trigger.text()) in selected:
                raise ValueError("Gate 必须使用独立的 1 至 8 号通道")
            positive(u.gateTimeout, allow_zero=True)
            positive(u.repeat, True)
            positive(u.loops, True)
            integer_hz(u.delta.text())
            self.refresh_channels()
            self.config("setRf")
            self.config("scan")
            save_defaults(self.ui, self.inputs)
            self.notify("默认参数已保存 · config.ini")
        except (ValueError, OSError, ConfigError) as exc:
            self.notify(f"保存默认值失败 · {exc}")

    @staticmethod
    def led(widget, lit):
        widget.setProperty("lit", bool(lit))
        widget.style().unpolish(widget)
        widget.style().polish(widget)
        widget.update()

    def graph(self, layout, x, y, grid=False, light=False):
        layout.setContentsMargins(0, 0, 0, 0)
        plot = pg.PlotWidget(background="#c0c0c0" if self.classic else "#12191f")
        layout.addWidget(plot)
        view = plot.getViewBox()
        view.setBackgroundColor(("w" if light else "k") if self.classic else "#090e12")
        for side in ("bottom", "left"):
            axis = plot.getAxis(side)
            axis.setTextPen("#101010" if self.classic else "#99aab4")
            axis.setPen("#777777" if self.classic else "#45545f")
            axis.enableAutoSIPrefix(False)
            axis.setStyle(tickLength=-3)
        if grid or light:
            plot.showGrid(x=True, y=True, alpha=0.45)
        plot.setMinimumSize(130, 70)
        plot.setSizePolicy(QtWidgets.QSizePolicy.Policy.Expanding,
                           QtWidgets.QSizePolicy.Policy.Expanding)

        def readout(px, py):
            if plot is self.spectrum and self.points:
                frequencies, rates = self.measured.getData()
                if frequencies is not None and len(frequencies):
                    i = nearest_index(frequencies, px)
                    deviation = self.points[i][2] * self.cps_scale
                    text = f"{int(frequencies[i])} Hz\n{rates[i]:.2f} ± {deviation:.2f} cps"
                    if self.fit_params is not None:
                        fit_rate = lorentz(frequencies[i], *self.fit_params) * self.cps_scale
                        text += f"\nFit {fit_rate:.2f} cps"
                    return text
            if plot in self.traces:
                i = self.traces.index(plot)
                if i >= len(self.displayed):
                    return ""
                ch = self.displayed[i]
                times = self.last_tags.get(ch, [])
                if times:
                    i = nearest_index(times, px * 1e6)
                    return f"CH{ch} · #{i + 1}   {times[i] / 1e6:.6f} μs"
                return f"CH{ch} · 0 clicks"
            if plot in self.histograms:
                i = self.histograms.index(plot)
                gates, counts = self.lines[i].getData()
                if gates is not None and len(gates):
                    j = nearest_index(gates, px)
                    return f"CH{self.displayed[i]} · Gate {gates[j]} · {counts[j]} counts"
            return f"{x} {px:.8g}  |  {y} {py:.5g}"

        self.cursors[plot] = PlotCursor(plot, readout, self.ui.coords)
        return plot

    def edit_inputs(self):
        dialog = InputSettingsDialog(self, self.inputs)
        if dialog.exec() == QtWidgets.QDialog.DialogCode.Accepted:
            self.inputs = dialog.inputs
            custom = self.inputs != default_inputs()
            self.ui.channelSettings.setText("CH1–8   Level / Delay..." + (" *" if custom else ""))
            self.notify("通道设置已确认")
            self.refresh_monitor()

    def clear_rates(self, text):
        self.ui.rateStatus.setText(text)
        self.ui.rateStatus.setToolTip("")
        self.led(self.ui.rateLed, False)
        for field in self.rate_fields:
            field.setText("—")
            field.setToolTip("")

    def refresh_monitor(self):
        if self.monitor is not None:
            self.monitor.stop.set()
            self.clear_rates("切换中 · cps")
            return
        if self.closing or self.ui.mode.currentIndex() == 0:
            self.session.close()
            self.clear_rates("离线 · cps")
            return
        self.clear_rates("连接中 · cps")
        self.monitor = RateMonitor(self.inputs, self.session)
        self.monitor.rates.connect(self.display_rates)
        self.monitor.error.connect(self.monitor_error)
        self.monitor.finished.connect(self.monitor_finished)
        self.monitor.start()

    def display_rates(self, rates):
        if self.monitor is None or self.monitor.stop.is_set():
            return
        if hasattr(self, "workspace"):
            self.workspace.last_error = None
        self.ui.rateStatus.setText("实时 · cps")
        self.ui.rateStatus.setToolTip("")
        self.led(self.ui.rateLed, True)
        for field, value in zip(self.rate_fields, rates):
            text = f"{value:,.0f}" if math.isfinite(value) else "溢出"
            field.setToolTip(text + " cps")
            if field.fontMetrics().horizontalAdvance(text) > field.width() - 12:
                text = f"{value:.0f}" if math.isfinite(value) else "溢出"
            field.setText(text)

    def monitor_error(self, message):
        if self.monitor is not None and not self.monitor.stop.is_set():
            self.clear_rates("未连接 · 重试中")
            self.ui.rateStatus.setToolTip(message)
            if hasattr(self, "workspace") and self.workspace.last_error != message:
                self.workspace.message(message, True)
                self.workspace.last_error = message

    def monitor_finished(self):
        self.monitor.deleteLater()
        self.monitor = None
        if self.worker and self.worker.cfg.action in ("run", "runList", "scan"):
            if self.worker.stop.is_set():
                self.notify("已停止")
                self.finished()
            else:
                self.worker.start()
        elif self.closing:
            self.close()
        else:
            self.refresh_monitor()

    def open_workbench(self):
        if self.workbench is None:
            try:
                from photon_workbench.live import PhotonWorkbench
            except ModuleNotFoundError as exc:
                if exc.name != "photon_workbench":
                    raise
                self.notify("请先在当前 Python 环境安装 PhotonWorkbench 仓库中的分析包", True)
                return
            self.workbench = PhotonWorkbench(self)
        self.workbench.bind(self.preview)
        self.workbench.show()
        self.workbench.raise_()

    def open_analysis(self):
        # Keep Qt event loops, plotting and CSV parsing out of the acquisition process.
        env = os.environ.copy()
        env.update(OPENBLAS_NUM_THREADS="1", MKL_NUM_THREADS="1", OMP_NUM_THREADS="1")
        if getattr(sys, "frozen", False):
            env["PYINSTALLER_RESET_ENVIRONMENT"] = "1"
            command = [sys.executable, "--analysis"]
        elif __package__:
            command = [sys.executable, "-m", "spcm_tagger.analyzer"]
        else:
            script = Path(__file__).resolve().parent / "python_package" / "spcm_tagger" / "analyzer.py"
            command = [sys.executable, str(script)]
        linked = self.workspace.target.text() if hasattr(self, "workspace") else ""
        command.extend(["--browse", linked or self.ui.folder.text().strip() or str(HOME)])
        flags = 0
        if os.name == "nt":
            flags = subprocess.BELOW_NORMAL_PRIORITY_CLASS | subprocess.CREATE_NO_WINDOW
        try:
            return subprocess.Popen(command, env=env, creationflags=flags, close_fds=True)
        except OSError as exc:
            self.notify(f"打开分析窗口失败 · {exc}")

    def browse(self):
        u = self.ui
        mode = u.destination.currentIndex() if hasattr(u, "destination") else 0
        if mode == 2:
            path, _ = QtWidgets.QFileDialog.getOpenFileName(self, "PyBSI CONFIG.ini", u.cameraIni.text(), "INI (*.ini)")
            if path:
                u.cameraIni.setText(path)
            return
        if mode == 3:
            path = QtWidgets.QFileDialog.getExistingDirectory(self, "PyBSI 保存父目录或实验目录", u.cameraBase.text())
            if path:
                u.cameraBase.setText(path)
            return
        folder = QtWidgets.QFileDialog.getExistingDirectory(self, "保存目录")
        if folder:
            self.ui.folder.setText(folder)

    def open_list(self):
        name, _ = QtWidgets.QFileDialog.getOpenFileName(self, "选择 Runlist", "", "TXT (*.txt);;All (*)")
        if name:
            self.ui.listPath.setText(name)

    def commit_wheel_rf(self):
        if self.closing:
            return
        if self.worker is None:
            self.start("setRf", wheel=True)
        elif getattr(self.worker.cfg, "wheel", False):
            self.rf_timer.start()

    def reset_source(self):
        self.rf_timer.stop()
        self.rf_hz = None
        self.ui.actualValue.setText("—")
        self.ui.opticalValue.setText("—")
        self.notify("就绪")

    def update_optical_shift(self):
        try:
            factor = int(self.ui.factor.text())
        except ValueError:
            factor = 0
        if self.rf_hz is None or not math.isfinite(factor) or factor == 0:
            self.ui.opticalValue.setText("—")
        else:
            self.ui.opticalValue.setText(str(self.rf_hz * factor))

    def invalidate(self):
        self.fit_params = None
        self.ui.applyFit.setEnabled(False)
        self.fitted.clear()
        if hasattr(self, "workspace"):
            self.workspace.band.hide()
            self.workspace.center_line.hide()
        self.led(self.ui.fitLed, False)
        self.led(self.ui.applyLed, False)
        for field in (self.ui.frequencyValue, self.ui.linewidthValue, self.ui.heightValue,
                      self.ui.offsetValue):
            field.setText("—")
        self.ui.fitStatus.setText("等待拟合")

    def busy(self, state):
        u = self.ui
        for widget in [*self.actions, *u.centralwidget.findChildren(QtWidgets.QLineEdit),
                       *u.centralwidget.findChildren(QtWidgets.QComboBox), u.browse, u.openList,
                       u.calibration, u.saveData, u.runCavity, u.channelSettings, u.saveDefaults]:
            if state and widget is u.rfInput and getattr(self.worker.cfg, "wheel", False):
                continue  # Keep focus and caret while the previous VISA write finishes.
            widget.setEnabled(not state)
        action = self.worker.cfg.action if state else ""
        if hasattr(self, "workspace"):
            self.workspace.operation(action)
        u.stop.setEnabled(action in ("run", "runList"))
        u.stopScan.setEnabled(action == "scan")
        self.led(u.runLed, action in ("run", "runList"))
        self.led(u.listLed, action == "runList")
        self.led(u.scanLed, action == "scan")
        u.fit.setEnabled(not state and len(self.points) >= 5)
        u.applyFit.setEnabled(not state and self.fit_params is not None)

    def config(self, action):
        u = self.ui
        cfg = SimpleNamespace(action=action, sim=u.mode.currentIndex() == 0,
                              folder=u.folder.text().strip(), sim_hz=self.sim_hz,
                              address=visa_address(u.address.currentText()),
                              outputs=((1,), (2,), (1, 2))[u.output.currentIndex()])
        cfg.calibration = action == "runList" and u.calibration.isChecked()
        cfg.run_cavity = action == "runList" and u.runCavity.isChecked()
        cfg.save = u.saveData.isChecked()
        cfg.file_format = "hdf5" if hasattr(u, "fileFormat") and u.fileFormat.currentIndex() else "csv"
        if action in ("run", "runList", "scan"):
            cfg.inputs = self.inputs
            cfg.session = self.session
        if action == "refreshVisa":
            return cfg
        cfg.pybsi = None
        if cfg.save and action in ("run", "runList") and hasattr(u, "destination"):
            mode = u.destination.currentIndex()
            cfg.pybsi = [None, True, u.cameraIni.text().strip(), u.cameraBase.text().strip()][mode]
            if mode and not cfg.pybsi:
                raise ValueError("请选择 PyBSI CONFIG.ini 或相机保存父目录")
            if mode == 2 and not cfg.pybsi.lower().endswith(".ini"):
                raise ValueError("请选择 PyBSI CONFIG.ini 文件")
        if cfg.save and not cfg.pybsi and not cfg.folder and action in ("run", "runList"):
            raise ValueError("请设置保存目录")
        if action in ("run", "runList"):
            cfg.signals = self.signal_order()
            cfg.trigger = positive(u.trigger, True)
            if cfg.trigger > 8 or cfg.trigger in cfg.signals:
                raise ValueError("Gate 必须使用独立的 1 至 8 号通道")
            cfg.gate_timeout_s = positive(u.gateTimeout, allow_zero=True)
            cfg.repeat = positive(u.repeat, True)
            cfg.loops = positive(u.loops, True)
            if action == "run":
                cfg.variables = [u.runVariable.text().strip() or "0"]
            else:
                cfg.variables = read_list(u.listPath.text(), cfg.run_cavity)
            validate_variables(cfg.variables, cfg.folder if cfg.save and not cfg.pybsi else None)
        if action == "run" or (action == "runList" and not (cfg.run_cavity or cfg.calibration)):
            return cfg
        if not cfg.sim and not cfg.address:
            raise ValueError("请先填写已确认的 Cav1 VISA 地址")
        if action == "read":
            return cfg
        if action == "setRf":
            cfg.target = integer_hz(u.rfInput.text())
            if cfg.target <= 0:
                raise ValueError("AWG RF 必须为正整数 Hz")
            return cfg
        cfg.factor = int(u.factor.text())
        cfg.center = integer_hz(u.center.text())
        cfg.settle = positive(u.settle, allow_zero=True)
        if action == "scan" or cfg.calibration:
            cfg.scan_channels = channels(u.scanChannels.text())
            cfg.span = integer_hz(u.span.text())
            cfg.step = integer_hz(u.step.text())
            if cfg.factor == 0 or cfg.step < abs(cfg.factor):
                raise ValueError("N 必须非零，光学扫描步长至少为 |N| Hz")
            cfg.steps, remainder = divmod(cfg.span, cfg.step)
            if not 1 <= cfg.steps <= 100000 or remainder:
                raise ValueError("全宽应为步长的整数倍，最多 100000 步")
            if cfg.calibration and cfg.steps < 4:
                raise ValueError("自动校准至少需要 5 个扫描点，请减小步长")
            scan_rf(cfg.center, cfg, 0)
            scan_rf(cfg.center, cfg, cfg.steps)
            cfg.average = positive(u.average, True)
            cfg.probe = positive(u.probe)
            if round(cfg.probe * 1e6) < 1:
                raise ValueError("计数时间至少为 1 ps")
            cfg.dip = bool(u.sign.currentIndex())
        if cfg.run_cavity:
            for delta in cfg.variables:
                source_hz(cfg.center, cfg.factor, integer_hz(delta))
        elif action == "setFreq":
            cfg.target = source_hz(cfg.center, cfg.factor, integer_hz(u.delta.text()))
        elif action == "applyFit":
            cfg.target = source_hz(self.fit_params[0], cfg.factor)
            cfg.width = integer_hz(self.fit_params[1])
        return cfg

    def start(self, action, *, wheel=False):
        self.rf_timer.stop()
        if self.worker is not None:
            return
        try:
            cfg = self.config(action)
            cfg.wheel = wheel
        except Exception as exc:
            self.notify(str(exc), True)
            return
        if action in ("run", "runList"):
            from .atom import Preview
            self.preview = cfg.preview = Preview(cfg)
            if hasattr(self, "workspace"):
                self.workspace.target.clear()
            if self.workbench is not None and self.workbench.isVisible():
                self.workbench.bind(self.preview)
            self.prepare_traces(cfg.signals)
            self.ui.gateStatus.setText("准备采集…")
            self.ui.progress.setValue(0)
        elif action == "scan":
            self.prepare_scan(cfg)
        self.notify("正在连接设备…" if not cfg.sim else "正在模拟…")
        if action == "refreshVisa":
            self.notify("正在枚举 VISA 资源…")
        self.worker = Experiment(cfg, Event())
        self.busy(True)
        self.worker.event.connect(self.receive)
        self.worker.finished.connect(self.finished)
        if self.monitor and action in ("run", "runList", "scan"):
            self.clear_rates("已暂停 · cps")
            self.monitor.stop.set()
        else:
            self.worker.start()

    def prepare_scan(self, cfg):
        self.scan_redraw.stop()
        self.invalidate()
        self.points.clear()
        self.measured.clear()
        self.ui.scanProgress.setValue(0)
        self.errors.hide()
        self.reset_spectrum()
        self.scan_cfg = cfg
        # Match the integer picosecond duration passed to TimeTagger.startFor().
        self.cps_scale = 1e12 / round(cfg.probe * 1e6)

    def reset_spectrum(self):
        self.spectrum.enableAutoRange()
        self.spectrum.getViewBox().updateAutoRange()

    def update_error_visibility(self):
        self.errors.setVisible(self.ui.showErrors.isChecked() and len(self.points) > 0)

    def draw_scan(self):
        self.scan_redraw.stop()
        if not self.points:
            return
        x, counts, count_std = np.asarray(self.points).T
        y = counts * self.cps_scale
        std = count_std * self.cps_scale
        self.errors.setData(x=x, y=y, top=std, bottom=std, beam=self.scan_cfg.step * 0.45)
        self.update_error_visibility()
        self.measured.setData(x, y)
        self.cursors[self.spectrum].refresh()
        self.ui.scanProgress.setValue(int(100 * len(x) / (self.scan_cfg.steps + 1)))
        self.ui.fitStatus.setText(f"{int(x[-1])} Hz    平均 {y[-1]:.3f} ± {std[-1]:.3f} cps")

    def signal_order(self):
        return channels(self.ui.signalsEdit.text())

    def refresh_channels(self):
        try:
            selected = self.signal_order()
        except ValueError as exc:
            self.notify(str(exc), True)
            return
        if selected != self.signals and set(selected) == set(self.signals):
            columns = [self.signals.index(ch) for ch in selected]
            self.history = deque(([row[i] for i in columns] for row in self.history),
                                 maxlen=self.history.maxlen)
            self.signals = selected
            self.draw_channels()
            return
        if selected != self.signals:
            self.prepare_traces(selected)

    def prepare_traces(self, signals):
        u = self.ui
        self.signals = signals
        self.history.clear()
        self.last_tags = {}
        self.completed = 0
        self.width_us = 100
        for plot in self.traces + self.histograms:
            plot.enableAutoRange()
        for field in (u.actGateValue, u.actLoopValue, u.widthValue, u.photonsValue, u.listRowValue):
            field.setText("—")
        self.draw_channels()

    def add_channel(self):
        title, chart, led, number = [QtWidgets.QLabel() for _ in range(4)]
        led.setObjectName("channelLed")
        header = QtWidgets.QHBoxLayout()
        number.setToolTip("最近一个 Gate 内的光子数")
        for widget in (title, led, number):
            header.addWidget(widget)
        header.addStretch(1)
        self.headers.append((title, chart, led, number))
        trace, counts = QtWidgets.QWidget(), QtWidgets.QWidget()
        add_row(self.ui, header, trace, chart, counts)
        t = self.graph(QtWidgets.QVBoxLayout(trace), "μs", "Click", grid=True)
        c = self.graph(QtWidgets.QVBoxLayout(counts), "Gate", "Counts")
        self.traces.append(t)
        self.histograms.append(c)
        self.dots.append(t.plot(pen=pg.mkPen("#ddbc69", width=1.6), connect="pairs"))
        self.gate_bounds.append(t.plot(pen=pg.mkPen(0, 0, 0, 0)))
        color = ("#59b99e", "#68b6da", "#b19ad7", "#d89377", "#8cb97a", "#66acba", "#ce8caa", "#c0ac80")[len(self.traces)-1]
        self.lines.append(c.plot(pen=pg.mkPen(color, width=1.5), symbol="o",
                                 symbolSize=4, symbolBrush=color, symbolPen=None))

    def draw_channels(self):
        u = self.ui
        if getattr(self, "displayed", None) != list(self.signals):
            self.displayed = list(self.signals)
            while len(self.traces) < len(self.displayed):
                self.add_channel()
            for i, row in enumerate(u.channelRows):
                row.setVisible(i < len(self.displayed))
            for i, ch in enumerate(self.displayed):
                title, chart, _, _ = self.headers[i]
                title.setText(f"CH{ch} · Time Trace")
                chart.setText(f"CH{ch} · Counts / Gate")
                self.traces[i].enableAutoRange()
                self.histograms[i].enableAutoRange()
            if hasattr(self, "workspace"):
                self.workspace.plots()
                self.workspace.link_axes()
        index = np.arange(self.completed - len(self.history) + 1, self.completed + 1)
        for i, ch in enumerate(self.displayed):
            _, _, led, number = self.headers[i]
            values = self.last_tags.get(ch, [])
            number.setText(str(len(values)) if self.completed else "—")
            self.led(led, bool(values))
            times = np.asarray(values) / 1e6
            self.dots[i].setData(np.repeat(times, 2), np.tile([0, 1], len(values)))
            self.gate_bounds[i].setData([0, self.width_us], [0, 1])
            self.lines[i].setData(index, np.array([row[i] for row in self.history]))
            self.cursors[self.traces[i]].refresh()
            self.cursors[self.histograms[i]].refresh()

    def receive(self, kind, data):
        u = self.ui
        if kind == "gate":
            key, self.last_tags, rows, done, total, width = data
            self.history.extend(rows)
            self.completed = done
            self.width_us = width / 1e6
            u.actGateValue.setText(str(key[3]))
            u.actLoopValue.setText(str(key[2]))
            u.widthValue.setText(f"{self.width_us:.6f}")
            u.photonsValue.setText(str(sum(rows[-1])))
            u.gateStatus.setText(f"Gate   {done} / {total}")
            self.draw_channels()
            u.progress.setValue(int(done * 100 / total))
        elif kind == "armed":
            row, variable = data
            u.listRowValue.setText(str(row))
            if hasattr(self, "workspace"):
                self.workspace.variable.setText(str(variable))
                self.workspace.variable.setToolTip(str(variable))
            cfg = self.worker.cfg
            total = len(cfg.variables) * cfg.loops * cfg.repeat
            u.gateStatus.setText(f"已就绪 · 等待 CH{cfg.trigger}   |   Gate {self.completed}/{total}")
            self.notify(f"行 {row} · Variable {variable} · 采集已启动")
            if cfg.run_cavity:
                u.delta.setText(str(integer_hz(variable)))
        elif kind == "calibrating":
            row = data
            self.prepare_scan(self.worker.cfg)
            if hasattr(self, "workspace"):
                self.workspace.message(f"Row {row} · Calibrating Cav1")
                self.workspace.state.setText("Calibrating")
            u.gateStatus.setText(f"第 {row} 行已采完 · 正在校准 Cav1")
            self.led(u.scanLed, True)
            u.stopScan.setEnabled(True)
        elif kind == "calibrated":
            row, params, applied_center = data
            self.show_fit(params)
            u.center.setText(str(applied_center))
            if hasattr(self, "workspace"):
                self.workspace.message(f"Cav1 · {applied_center} Hz")
                self.workspace.state.setText("Runlist")
                self.workspace.calibration(applied_center,self.worker.cfg)
            self.led(u.applyLed, True)
            self.led(u.scanLed, False)
            u.stopScan.setEnabled(False)
            u.gateStatus.setText(f"第 {row} 行校准完成")
        elif kind == "point":
            self.points.append(data)
            if len(self.points) == self.scan_cfg.steps + 1:
                self.draw_scan()
            elif not self.scan_redraw.isActive():
                self.scan_redraw.start()
        elif kind == "resources":
            current = u.address.currentText()
            u.address.blockSignals(True)
            u.address.clear()
            u.address.addItems(data)
            u.address.setCurrentIndex(u.address.findText(visa_address(current)))
            u.address.setEditText(current)
            u.address.blockSignals(False)
            width = max((u.address.fontMetrics().horizontalAdvance(s) for s in data), default=0)
            u.address.view().setMinimumWidth(width + 48)
        elif kind == "frequency":
            data = integer_hz(data)
            if u.mode.currentIndex() == 0:
                self.sim_hz = data
            self.rf_hz = data
            u.actualValue.setText(str(data))
            cfg = self.worker.cfg
            if getattr(cfg, "wheel", False):
                # Preserve the selected decade and any newer pending edit.
                if u.rfInput.text() == str(cfg.target) and data != cfg.target and not self.rf_timer.isActive():
                    u.rfInput.setText(str(data))
            elif cfg.action in ("setRf", "setFreq", "read", "applyFit"):
                u.rfInput.setText(str(data))
            self.update_optical_shift()
        elif kind == "applied":
            if hasattr(self, "workspace"):
                self.workspace.calibration(data,self.worker.cfg)
            self.led(u.applyLed, True)
            u.center.setText(str(data))
        elif kind == "pybsi_wait":
            u.gateStatus.setText("等待 PyBSI · 请勿发送触发")
            self.workspace.state.setText("Waiting")
            self.notify(data)
        elif kind == "pybsi_linked":
            dest, cycle = data
            self.workspace.target.setText(str(dest))
            self.workspace.target.setToolTip(str(dest))
            self.workspace.state.setText("Running" if self.worker.cfg.action == "run" else "Runlist")
            self.preview.camera = (dest.parent, cycle)
            if self.workbench is not None and self.workbench.isVisible():
                self.workbench.bind(self.preview)
        elif kind == "path":
            self.notify(str(data) if data else "实验数据保存已关闭 · 锁腔日志独立记录")
        elif kind == "result":
            if getattr(self.worker.cfg, "wheel", False) and data.startswith("失败"):
                self.rf_timer.stop()
                u.actualValue.setText("—")
                self.rf_hz = None
                self.update_optical_shift()
            if self.scan_redraw.isActive():
                self.draw_scan()
            if self.worker.cfg.action in ("run", "runList") and data.startswith(("失败", "已停止")):
                state = "等待超时" if "等待完整 Gate 超时" in data else "已停止"
                u.gateStatus.setText(f"{state} · 已采集 {self.completed} 个 Gate")
            if self.worker.cfg.calibration and u.stopScan.isEnabled():
                u.gateStatus.setText(f"第 {u.listRowValue.text()} 行校准中止")
            self.notify(data, data.startswith("失败"))

    def fit(self):
        self.invalidate()
        try:
            cfg = self.scan_cfg
            u = self.ui
            if (cfg.sim != (u.mode.currentIndex() == 0) or cfg.factor != int(u.factor.text())
                    or cfg.address != visa_address(u.address.currentText())
                    or cfg.outputs != ((1,), (2,), (1, 2))[u.output.currentIndex()]):
                raise ValueError("请恢复本次扫描的设备、输出和 N，或重新扫描")
            params = fit_profile(self.points, bool(u.sign.currentIndex()))
            self.show_fit(params)
            u.applyFit.setEnabled(True)
        except Exception as exc:
            self.ui.fitStatus.setText(str(exc))
            self.notify(str(exc), True)

    def show_fit(self, params):
        u = self.ui
        x = np.linspace(self.points[0][0], self.points[-1][0], 1000)
        center, width, height, offset = params
        display_params = (center, width, height * self.cps_scale, offset * self.cps_scale)
        self.fitted.setData(x, lorentz(x, *display_params))
        for field, value in zip((u.frequencyValue, u.linewidthValue, u.heightValue,
                                 u.offsetValue), display_params):
            if field in (u.frequencyValue, u.linewidthValue):
                field.setText(str(integer_hz(value)))
            else:
                field.setText(f"{value:.12g}")
        if hasattr(self, "workspace"):
            w=self.workspace
            w.center_line.setValue(center)
            w.center_line.show()
            w.band.setRegion((center-abs(width)/2,center+abs(width)/2))
            w.band.show()
            xs,ys,_=np.asarray(self.points).T
            ss=np.sum((ys-ys.mean())**2)
            r2=1-np.sum((ys-lorentz(xs,*params))**2)/ss if ss else np.nan
            u.fitStatus.setText(f"拟合完成   ·   R² {r2:.5f}" if ss else "拟合完成   ·   R² —")
        else:
            u.fitStatus.setText("拟合完成")
        self.led(u.fitLed, True)
        self.fit_params = params
        if hasattr(self, "workspace"):
            self.workspace.message(f"Fit · f₀ {center:.0f} Hz · FWHM {width:.0f} Hz")

    def cancel(self):
        if self.worker:
            self.worker.stop.set()
            self.notify("正在停止…")

    def finished(self):
        self.worker.deleteLater()
        self.worker = None
        self.busy(False)
        if self.closing:
            self.close()
        elif self.monitor is None:
            self.refresh_monitor()

    def closeEvent(self, event):
        self.rf_timer.stop()
        if self.worker is not None or self.monitor is not None:
            self.closing = True
            if self.monitor:
                self.monitor.stop.set()
            self.cancel()
            event.ignore()
        else:
            if self.workbench is not None:
                self.workbench.timer.stop()
                if self.workbench.job is not None or self.workbench.comparing():
                    event.ignore()
                    QTimer.singleShot(100,self.close)
                    return
                self.workbench.close()
            self.session.close()
            if hasattr(self, "workspace"):
                try:
                    self.workspace.persist()
                except (OSError, ConfigError, ValueError) as exc:
                    self.notify(f"布局保存失败 · {exc}", True)
            event.accept()


def main():
    if "--workbench" in sys.argv:
        from photon_workbench.live import PhotonWorkbench
        app=QtWidgets.QApplication(sys.argv)
        window=PhotonWorkbench(None)
        window.show()
        return app.exec()
    if "--analysis" in sys.argv:
        sys.argv.remove("--analysis")
        from . import analyzer
        return analyzer.main()
    app = QtWidgets.QApplication(sys.argv)
    app.setFont(QFont("Microsoft YaHei UI", 9))
    if "--self-test" in sys.argv:
        from .smoke_test import check
        check(MainWindow, app, "--check-sdk" in sys.argv)
        return 0
    window = MainWindow(classic="--classic" in sys.argv)
    from .lock_history import inherit
    try:
        imported=inherit(HOME)
        if imported:
            window.notify(f"Cavity Log · 已继承 {imported:,} 条历史记录")
    except (OSError,ValueError,RuntimeError) as exc:
        window.notify(f"锁腔历史合并失败 · {exc}",True)
    window.resize(window.size().boundedTo(window.screen().availableGeometry().size() - QtCore.QSize(20, 48)))
    window.show()
    return app.exec()


if __name__ == "__main__":
    sys.exit(main())


