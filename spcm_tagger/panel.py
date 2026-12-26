"""Alternative layout and interactions shared by the two front panels."""
from bisect import bisect_left

import pyqtgraph as pg
from PySide6 import QtCore, QtWidgets
from PySide6.QtCore import Qt

from .cavity import integer_hz


def arrange_panel(u):
    for layout in u.centralwidget.findChildren(QtWidgets.QLayout):
        layout.setSpacing(3)
    for layout in (u.box18, u.box32, u.box38):
        layout.setContentsMargins(5, 4, 5, 4)
    u.columns.removeWidget(u.results)
    u.cavityColumn.addWidget(u.results, 1)
    u.cavityColumn.setStretch(0, 0)
    u.cavity.setMinimumWidth(370)
    for index, weight in enumerate((22, 50, 28)):
        u.columns.setStretch(index, weight)
    u.panel.removeWidget(u.rateBar)
    u.panel.insertWidget(0, u.rateBar)
    u.panel.setStretch(0, 0)
    u.panel.setStretch(1, 1)

    # Keep the spectrum visible by grouping the scan settings into compact rows.
    for layout in (u.box78, u.box93, u.resultsColumn, u.cavityColumn):
        layout.setSpacing(3)
        layout.setContentsMargins(3, 3, 3, 3)
    for group in (u.box48, u.box50, u.box53, u.box55, u.box58, u.box61, u.box63,
                  u.box66, u.box68, u.box71, u.box73, u.box82, u.box84, u.box87,
                  u.box89, u.box92):
        group.setDirection(QtWidgets.QBoxLayout.Direction.LeftToRight)
        group.setSpacing(4)
    u.factor.setMaximumWidth(50)
    u.box56.setStretch(0, 3)
    u.box56.setStretch(1, 1)
    u.scan.setText("Scan")
    u.fit.setText("Fit Lorentz")
    u.applyFit.setText("Apply fit")
    u.box78.removeItem(u.box76)
    u.box75.addLayout(u.box76)
    u.caption60.setText("Step (Hz)")
    u.caption62.setText("Span (Hz)")
    u.caption65.setText("Averages")
    u.caption81.setText("f₀ (Hz)")
    u.caption83.setText("FWHM (Hz)")
    u.caption91.setText("Optical shift (Hz)")
    u.parameters.setTitle("")
    u.parameters.setObjectName("fitReadouts")
    u.sequence.setTitle("Runlist  /  Data")
    u.acquisition.setTitle("Time Tagger 20")
    u.scanControl.setTitle("Cav1  /  AWG")

    while u.waveformsColumn.count():
        u.waveformsColumn.takeAt(0)
    u.box38.addWidget(u.caption43)
    u.box38.addLayout(u.box44)
    u.controlsColumn.setStretch(2, 3)


def setup_channel_rows(u):
    u.traceScroll = QtWidgets.QScrollArea()
    u.traceScroll.setWidgetResizable(True)
    u.traceScroll.setFrameShape(QtWidgets.QFrame.Shape.NoFrame)
    u.waveformsColumn.insertWidget(0, u.traceScroll, 1)
    content = QtWidgets.QWidget()
    content.setObjectName("traceContent")
    u.traceScroll.setWidget(content)
    u.rows = QtWidgets.QVBoxLayout(content)
    u.rows.setContentsMargins(0, 0, 0, 0)
    u.channelRows = []


def add_row(u, header, trace, chart, counts):
    row = QtWidgets.QWidget()
    row.setObjectName("channelRow")
    row.setAttribute(Qt.WA_StyledBackground, True)
    row.setMinimumHeight(145)
    grid = QtWidgets.QGridLayout(row)
    grid.setContentsMargins(8, 5, 8, 5)
    grid.setSpacing(3)
    grid.addLayout(header, 0, 0)
    grid.addWidget(chart, 0, 1)
    grid.addWidget(trace, 1, 0)
    grid.addWidget(counts, 1, 1)
    grid.setColumnStretch(0, 1)
    grid.setColumnStretch(1, 1)
    grid.setRowStretch(1, 1)
    u.rows.addWidget(row, 1)
    u.channelRows.append(row)


class FrequencyKeys(QtCore.QObject):
    """Up/down steps the digit at the caret. A full selection steps by one Hz."""

    wheelChanged = QtCore.Signal()

    def __init__(self, field, minimum=None):
        super().__init__(field)
        self.minimum = minimum
        self.wheel = 0
        field.installEventFilter(self)
        field.setToolTip((field.toolTip() + "\n定位数字后按 ↑ ↓ 或滚轮逐位调节；全选时步进 1 Hz。").strip())

    def eventFilter(self, field, event):
        if not field.isEnabled() or field.isReadOnly():
            return False
        if event.type() == QtCore.QEvent.Type.FocusOut:
            self.wheel = 0
        if event.type() == QtCore.QEvent.Type.KeyPress:
            if event.key() not in (Qt.Key.Key_Up, Qt.Key.Key_Down):
                return False
            steps = 1 if event.key() == Qt.Key.Key_Up else -1
        elif event.type() == QtCore.QEvent.Type.Wheel and field.hasFocus():
            self.wheel += event.angleDelta().y()
            steps = int(self.wheel / 120)
            self.wheel -= steps * 120
            if not steps:
                return True
        else:
            return False

        text = field.text()
        try:
            value = integer_hz(text or 0)
        except ValueError:
            return True
        position = field.selectionStart() if field.hasSelectedText() else field.cursorPosition()
        power = 0
        if text.lstrip("+-").isdigit() and len(field.selectedText()) < 2:
            position = max(position, len(text) - len(text.lstrip("+-")))
            power = max(0, len(text) - position - 1)
        value += steps * 10**power
        if self.minimum is not None:
            value = max(self.minimum, value)
        elif field.objectName() == "factor" and value == 0:
            value = 1 if steps > 0 else -1
        if str(value) == text:
            return True
        field.setText(str(value))
        field.setSelection(max(int(value < 0), len(str(value)) - power - 1), 1)
        if event.type() == QtCore.QEvent.Type.Wheel:
            self.wheelChanged.emit()
        return True


class PlotCursor(QtCore.QObject):
    def __init__(self, plot, readout, status):
        super().__init__(plot)
        self.plot = plot
        self.readout = readout
        self.status = status
        self.label = pg.TextItem(color="#c2d4dc", fill=pg.mkBrush(14, 36, 53, 235))
        self.label.setZValue(100)
        self.label.setAcceptedMouseButtons(Qt.MouseButton.NoButton)
        plot.addItem(self.label, ignoreBounds=True)
        self.label.hide()
        plot.viewport().installEventFilter(self)
        plot.scene().sigMouseMoved.connect(self.moved)
        self.pos = None
        plot.getViewBox().sigRangeChanged.connect(self.refresh)

    def eventFilter(self, surface, event):
        if event.type() == QtCore.QEvent.Type.Leave:
            self.pos = None
            self.label.hide()
        return False

    def moved(self, pos):
        self.pos = pos
        self.refresh()

    def refresh(self):
        if self.pos is None:
            return
        view = self.plot.getViewBox()
        bounds = view.sceneBoundingRect()
        if not bounds.contains(self.pos):
            self.label.hide()
            return
        point = view.mapSceneToView(self.pos)
        text = self.readout(point.x(), point.y())
        self.status.setText(text.replace("\n", "   |   "))
        self.label.setText(text)
        size = self.label.boundingRect().size()
        x, y = self.pos.x() + 8, self.pos.y() + 6
        if x + size.width() > bounds.right():
            x = self.pos.x() - size.width() - 8
        if y + size.height() > bounds.bottom():
            y = self.pos.y() - size.height() - 6
        corner = QtCore.QPointF(max(bounds.left(), x), max(bounds.top(), y))
        self.label.setPos(view.mapSceneToView(corner))
        self.label.show()


def nearest_index(xs, x):
    i = bisect_left(xs, x)
    if i == len(xs) or (i and x - xs[i - 1] <= xs[i] - x):
        return i - 1
    return i
