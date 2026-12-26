"""PyBSI-style presentation. No instrument operations live in this module."""
from configparser import Error as ConfigError
from datetime import datetime
from pathlib import Path
from time import monotonic

import pyqtgraph as pg
from PySide6 import QtWidgets as W
from PySide6.QtCore import Qt, QTimer
if __package__:
    from . import preferences
else:
    import preferences


def label(text, name=""):
    widget = W.QLabel(text)
    widget.setObjectName(name)
    widget.setTextFormat(Qt.PlainText)
    return widget


def row(box, *items):
    line = W.QHBoxLayout()
    line.setSpacing(6)
    box.addLayout(line)
    for item in items:
        if item is None:
            line.addStretch()
        elif isinstance(item, tuple):
            line.addWidget(*item)
        else:
            line.addWidget(label(item) if isinstance(item, str) else item)
    return line


def card(box, title, stretch=0):
    frame = W.QGroupBox(title)
    frame.setObjectName("card")
    box.addWidget(frame, stretch)
    layout = W.QVBoxLayout(frame)
    layout.setContentsMargins(10, 9, 10, 9)
    layout.setSpacing(6)
    return layout


def side(splitter, minimum):
    area = W.QScrollArea()
    area.setWidgetResizable(True)
    area.setFrameShape(W.QFrame.NoFrame)
    area.setMinimumWidth(minimum)
    contents = W.QWidget()
    contents.setObjectName("side")
    area.setWidget(contents)
    box = W.QVBoxLayout(contents)
    box.setContentsMargins(0, 0, 0, 0)
    box.setSpacing(8)
    splitter.addWidget(area)
    return area, box


def form(box, *rows):
    grid = W.QGridLayout()
    grid.setHorizontalSpacing(6)
    grid.setVerticalSpacing(5)
    box.addLayout(grid)
    for i, fields in enumerate(rows):
        for j, field in enumerate(fields):
            grid.addWidget(label(field) if isinstance(field, str) else field, i, j)
            if j % 2:
                grid.setColumnStretch(j, 1)


class Workspace:
    def __init__(self, window):
        self.window = window
        u = self.u = window.ui
        self.started = None
        self.dirty = False
        self.last_error = None
        self.template = Path(__file__).with_name("workspace.qss").read_text(encoding="utf8")
        try:
            settings = dict(preferences.read_config()["workspace"])
        except (KeyError, OSError, ValueError, ConfigError):
            settings = {}
        self.dark = settings.get("theme") != "light"
        try:
            sizes = [int(s) for s in settings.get("sizes", "").split(",")]
            if len(sizes) != 3 or not all(0 < s < 50000 for s in sizes):
                raise ValueError
        except ValueError:
            sizes = [280, 680, 385]
        self.sizes = sizes
        # Retain the Designer form as owner of inactive legacy controls.
        old = window.takeCentralWidget()
        old.setParent(window)
        old.hide()
        u.centralwidget = W.QWidget()
        u.centralwidget.setObjectName("workspace")
        window.setCentralWidget(u.centralwidget)
        window.setWindowTitle("PyTagger Control   ·   Time Tagger 20   /   Cav1     v1.7.3")
        root = W.QVBoxLayout(u.centralwidget)
        root.setContentsMargins(12, 8, 12, 8)
        root.setSpacing(7)
        self.theme = W.QPushButton()
        self.cavity = W.QPushButton("Cav1")
        self.cavity.setCheckable(True)
        self.cavity.setChecked(settings.get("cavity") != "hidden")
        self.cavity.setToolTip("显示或折叠射频与扫腔面板")
        self.state = label("Idle", "state")
        self.elapsed = label("00:00:00", "elapsed")
        u.saveDefaults.setText("Save defaults")
        window.analysis_button.setText("Offline")
        self.workbench=W.QPushButton("Photon Workbench")
        self.workbench.clicked.connect(window.open_workbench)
        row(root, label("PyTagger Control", "brand"), label("  /   TIME TAGGER 20", "secondary"),
            None, self.state, self.elapsed, self.workbench, window.analysis_button, self.cavity, self.theme, u.saveDefaults)
        u.rateStatus.setContentsMargins(0, 0, 10, 0)
        root.addWidget(u.rateBar)
        self.split = W.QSplitter(Qt.Horizontal)
        self.split.setChildrenCollapsible(False)
        self.split.setHandleWidth(9)
        root.addWidget(self.split, 1)
        left, box = side(self.split, 240)
        device = card(box, "Device")
        u.mode.setItemText(0, "Simulation")
        u.mode.setItemText(1, "Hardware · Time Tagger 20")
        u.mode.setToolTip("Hardware 自动连接设备。切回 Simulation 释放设备。")
        row(device, "Mode", (u.mode, 1))
        device.addWidget(u.channelSettings)
        acq = card(box, "Acquisition")
        u.run.setText("Run")
        u.stop.setText("Stop")
        row(acq, (u.run, 1), (u.runList, 1), (u.stop, 1))
        form(acq, ("Signal CH", u.signalsEdit), ("Trigger CH", u.trigger),
             ("Gates / Loop", u.repeat), ("Loops", u.loops), ("Timeout (s)", u.gateTimeout))
        data = card(box, "Data")
        u.saveData.setText("Save")
        u.runCavity.setText("Runlist Cav")
        u.calibration.setText("Auto Calibration")
        u.runVariable.setMaximumWidth(16777215)
        u.runVariable.setToolTip("每个 Variable 一个文件，CSV 与 HDF5 不允许同名")
        row(data, "Variable", (u.runVariable, 1))
        try:
            links = preferences.read_config()
        except (OSError, ValueError, ConfigError):
            from configparser import ConfigParser
            links = ConfigParser()
        u.fileFormat = W.QComboBox()
        u.fileFormat.addItems(["CSV (.csv)", "HDF5 (.h5)"])
        u.fileFormat.setCurrentIndex(int(links.get("storage","format",fallback="csv").lower() in ("h5","hdf5")))
        row(data, u.saveData, (u.fileFormat, 1))
        u.destination = W.QComboBox()
        u.destination.addItems(["Manual folder", "PyBSI · Auto (EXE)", "PyBSI · CONFIG.ini", "PyBSI · Parent"])
        row(data, "Save to", (u.destination, 1))
        u.cameraIni = W.QLineEdit(links.get("pybsi", "ini", fallback=""))
        u.cameraBase = W.QLineEdit(links.get("pybsi", "parent", fallback=""))
        u.cameraIni.setPlaceholderText("PyBSI CONFIG.ini")
        u.cameraBase.setPlaceholderText("相机保存父目录或实验目录")
        self.target = W.QLineEdit()
        self.target.setReadOnly(True)
        self.target.setPlaceholderText("Run 时匹配实验 / photondata")
        row(data, (u.folder, 1), (u.cameraIni, 1), (u.cameraBase, 1), u.browse)
        data.addWidget(self.target)
        def destination(index):
            u.folder.setVisible(index == 0)
            u.cameraIni.setVisible(index == 2)
            u.cameraBase.setVisible(index == 3)
            u.browse.setVisible(index != 1)
            self.target.setVisible(index != 0)
            self.target.clear()
        u.destination.currentIndexChanged.connect(destination)
        mode = links.get("pybsi", "mode", fallback="0")
        u.destination.setCurrentIndex(int(mode) if mode in ("1","2","3") else 0)
        destination(u.destination.currentIndex())
        u.cameraIni.textChanged.connect(self.target.clear)
        u.cameraBase.textChanged.connect(self.target.clear)
        data.addWidget(label("Runlist file", "secondary"))
        row(data, (u.listPath, 1), u.openList)
        data.addWidget(u.runCavity)
        data.addWidget(u.calibration)
        box.addStretch()
        for button in (u.browse, u.openList):
            button.setFixedWidth(30)
        middle = W.QWidget()
        middle.setMinimumWidth(350)
        self.split.addWidget(middle)
        mid = W.QVBoxLayout(middle)
        mid.setContentsMargins(0, 0, 0, 0)
        mid.setSpacing(6)
        live = card(mid, "Live Acquisition")
        self.variable = label("—", "variableValue")
        self.variable.setMaximumWidth(125)
        row(live, "Variable", self.variable, None, "Row", u.listRowValue, None,
            "Loop", u.actLoopValue, None, "Gate", u.actGateValue)
        row(live, "Width (μs)", u.widthValue, None, "Total counts", u.photonsValue)
        u.progress.setFixedHeight(14)
        row(live, (u.gateStatus, 3), (u.progress, 2))
        mid.addWidget(u.traceScroll, 1)
        u.rows.setSpacing(7)
        u.coords.setText("滚轮缩放   ·   左键平移   ·   A 恢复自动范围")
        reset = W.QPushButton("Reset axes")
        reset.clicked.connect(self.reset_axes)
        row(mid, (u.coords, 1), reset)
        self.right, box = side(self.split, 352)
        rf = card(box, "Cav1  /  RF Source")
        u.refreshVisa.setText("Refresh")
        u.read.setText("Read")
        row(rf, (u.address, 1), u.refreshVisa, u.read)
        row(rf, "Output", u.output, None, "RF (Hz)", u.actualValue)
        row(rf, "AWG (Hz)", (u.rfInput, 1), u.setRf)
        u.factor.setSizePolicy(W.QSizePolicy.Fixed, W.QSizePolicy.Fixed)
        u.factor.setFixedWidth(46)
        row(rf, "N", u.factor, "Optical f₀ (Hz)", (u.center, 1))
        row(rf, "Optical δ (Hz)", (u.delta, 1), u.setFreq)
        row(rf, "Optical shift (Hz)", None, u.opticalValue)
        scan = card(box, "Cavity Scan")
        form(scan, ("Step (Hz)", u.step, "Span (Hz)", u.span),
             ("Averages", u.average, "Probe (μs)", u.probe),
             ("Signal CH", u.scanChannels, "Settle (ms)", u.settle))
        u.scan.setText("Scan")
        u.stopScan.setText("Stop")
        u.fit.setText("Fit")
        u.applyFit.setText("Apply fit")
        row(scan, u.sign, u.scan, u.stopScan, u.fit, u.applyFit)
        u.scanProgress.setFixedHeight(12)
        scan.addWidget(u.scanProgress)
        result = card(box, "Scan && Fit", 1)
        u.resetSpectrum.setText("Reset")
        u.pointKey.setText("● Data")
        u.fitKey.setText("━ Lorentz")
        u.showErrors.setText("±1σ")
        row(result, u.pointKey, u.fitKey, u.showErrors, None, u.resetSpectrum)
        u.spectrum.setMinimumHeight(132)
        u.spectrum.setSizePolicy(W.QSizePolicy.Ignored, W.QSizePolicy.Ignored)
        result.addWidget(u.spectrum, 1)
        form(result, ("f₀ (Hz)", u.frequencyValue, "FWHM (Hz)", u.linewidthValue),
             ("Peak (cps)", u.heightValue, "Offset (cps)", u.offsetValue))
        result.addWidget(u.fitStatus)
        self.drift=label("Calibration   ·   —", "secondary")
        result.addWidget(self.drift)
        self.centers={}
        self.center_line=pg.InfiniteLine(angle=90, movable=False, pen=pg.mkPen("#d68b50",style=Qt.DashLine))
        self.band=pg.LinearRegionItem([0,1],movable=False,brush=pg.mkBrush(91,151,214,36),pen=pg.mkPen("#598ac1"))
        self.band.setZValue(-5)
        for item in (self.band,self.center_line):
            item.hide()
            item.setAcceptedMouseButtons(Qt.NoButton)
            window.spectrum.addItem(item,ignoreBounds=True)
        self.link=W.QCheckBox("Link X")
        self.link.toggled.connect(self.link_axes)
        mid.itemAt(mid.count()-1).layout().insertWidget(1,self.link)
        for section in (rf, scan, result):
            section.setSpacing(4)
            section.setContentsMargins(9, 6, 9, 6)
        self.log = W.QPlainTextEdit()
        self.log.setReadOnly(True)
        self.log.setMaximumBlockCount(500)
        self.log.setFixedHeight(104)
        self.log.hide()
        root.addWidget(self.log)
        self.toggle = W.QPushButton("Run Message")
        self.toggle.setCheckable(True)
        self.toggle.toggled.connect(self.log.setVisible)
        u.status.setMinimumWidth(60)
        u.status.setWordWrap(False)
        u.status.setTextFormat(Qt.PlainText)
        self.history_button=W.QPushButton("Cavity Log")
        self.history_button.clicked.connect(self.show_history)
        self.history_window=None
        row(root, self.toggle, self.history_button, (u.status, 1))
        self.split.setSizes(sizes)
        self.right.setVisible(self.cavity.isChecked())
        self.split.splitterMoved.connect(self.remember)
        self.cavity.toggled.connect(self.show_cavity)
        self.theme.clicked.connect(self.switch_theme)
        self.timer = QTimer(window)
        self.timer.timeout.connect(self.tick)
        self.style()
        self.message(u.status.text(), "失败" in u.status.text())

    def remember(self, *_):
        if self.cavity.isChecked():
            self.sizes = self.split.sizes()
        self.dirty = True

    def show_cavity(self, show):
        self.right.setVisible(show)
        if show:
            self.split.setSizes(self.sizes)
        self.dirty = True

    def link_axes(self,*_):
        for plots in (self.window.traces,self.window.histograms):
            for plot in plots[1:]:
                plot.setXLink(plots[0] if self.link.isChecked() else None)

    def show_history(self):
        from .history_view import History
        if self.history_window is None:
            self.history_window=History(self.window,preferences.SETTINGS_PATH.parent)
        else:
            self.history_window.refresh()
        self.history_window.show()
        self.history_window.raise_()
        self.history_window.activateWindow()

    def calibration(self,center,cfg):
        key=(cfg.sim,cfg.address,tuple(cfg.outputs),cfg.factor)
        previous=self.centers.get(key)
        delta=f"{center-previous:+.0f} Hz" if previous is not None else "—"
        self.centers[key]=center
        self.drift.setText(f"{datetime.now():%H:%M:%S}   ·   {center:.0f} Hz    Δ {delta}")
        self.drift.setToolTip("本次会话相同模式、信源、输出和 N 下，相对上次成功应用的光学中心频率变化")

    def reset_axes(self):
        for plot in self.window.traces + self.window.histograms:
            plot.enableAutoRange()

    def switch_theme(self):
        self.dark = not self.dark
        self.style()
        self.dirty = True

    def message(self, text, error=False):
        self.log.appendPlainText(f"{datetime.now():%H:%M:%S}   {'ERROR' if error else 'INFO '}   {text}")
        self.u.status.setToolTip(self.u.status.text())
        if error:
            self.toggle.setChecked(True)

    def tick(self):
        seconds = int(monotonic() - self.started)
        self.elapsed.setText(f"{seconds//3600:02}:{seconds//60%60:02}:{seconds%60:02}")

    def operation(self, action):
        self.state.setText({"run":"Running", "runList":"Runlist", "scan":"Scanning",
                            "":"Idle"}.get(action, "VISA"))
        if action in ("run", "runList", "scan"):
            self.started = monotonic()
            self.tick()
            self.timer.start(500)
        elif not action and self.timer.isActive():
            self.timer.stop()
            self.tick()
        if action in ("run", "runList"):
            self.variable.setText("—")
        self.cavity.setEnabled(action != "scan")
        if action == "scan" and not self.cavity.isChecked():
            self.cavity.setChecked(True)

    def persist(self):
        if self.dirty:
            config = preferences.read_config()
            config["workspace"] = dict(theme="dark" if self.dark else "light",
                sizes=",".join(map(str, self.sizes)),
                cavity="visible" if self.cavity.isChecked() else "hidden")
            preferences.write_config(config)
            self.dirty = False

    def style(self):
        self.theme.setText("Light" if self.dark else "Dark")
        palette = {
            "base": ("#10151d","#f6f7f9"), "panel": ("#171f2a","#ffffff"),
            "ink": ("#d6e0ec","#263448"), "muted": ("#99acc1","#667085"),
            "border": ("#2c394a","#dce2ea"), "input": ("#101822","#fbfcfe"),
            "blue": ("#89baff","#175cd3"), "bluebg": ("#1b3552","#eef6ff"),
            "green": ("#79dbad","#067647"), "greenbg": ("#143a33","#ecfdf3"),
            "red": ("#ffa7af","#b42318"), "redbg": ("#52282f","#fff1f3"),
            "orange": ("#ffb784","#b45309")}
        qss = self.template
        for name, pair in palette.items():
            qss = qss.replace("@"+name+"@", pair[0 if self.dark else 1])
        self.window.setStyleSheet(qss)
        if self.window.workbench is not None:
            self.window.workbench.apply_theme(self.dark)
        self.plots()

    def plots(self):
        w = self.window
        colors = (("#66d1ad","#7ab6ff","#c49df8","#ffad77","#d7ca60","#f68db9","#f58286","#66ced9")
                  if self.dark else
                  ("#067656","#175cd3","#7743bb","#b75016","#886600","#b62a71","#c33545","#007787"))
        ink, line, panel = (("#afc0d2","#344355","#171f2a") if self.dark else
                            ("#475467","#d1d9e3","#ffffff"))
        for plot in [w.spectrum, *w.traces, *w.histograms]:
            plot.setBackground(panel)
            plot.getViewBox().setBackgroundColor(panel)
            for axis in ("left","bottom"):
                plot.getAxis(axis).setTextPen(ink)
                plot.getAxis(axis).setPen(line)
        w.spectrum.setLabel("bottom", "Optical shift (MHz)", color=ink)
        w.spectrum.setLabel("left", "Count rate (cps)", color=ink)
        w.fitted.setPen(pg.mkPen("#ffb784" if self.dark else "#b45309", width=2))
        w.measured.setSymbolBrush(colors[1])
        for ch, color in enumerate(colors, 1):
            getattr(self.u, f"rateLabel{ch}").setStyleSheet(f"color:{color};font-weight:600")
        for i, ch in enumerate(w.displayed):
            color = colors[ch-1]
            title, chart, _, number = w.headers[i]
            for field in (title, chart, number):
                field.setStyleSheet(f"color:{color};font-weight:600")
            w.traces[i].setLabel("bottom", "Time (μs)", color=ink)
            w.histograms[i].setLabel("bottom", "Gate", color=ink)
            w.dots[i].setPen(pg.mkPen(color, width=1.6))
            w.lines[i].setPen(pg.mkPen(color, width=1.5))
            w.lines[i].setSymbolBrush(color)


