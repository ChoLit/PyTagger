# -*- coding: utf-8 -*-

################################################################################
## Form generated from reading UI file 'mainwindow.ui'
##
## Created by: Qt User Interface Compiler version 6.12.1
##
## WARNING! All changes made in this file will be lost when recompiling UI file!
################################################################################

from PySide6.QtCore import (QCoreApplication, QDate, QDateTime, QLocale,
    QMetaObject, QObject, QPoint, QRect,
    QSize, QTime, QUrl, Qt)
from PySide6.QtGui import (QBrush, QColor, QConicalGradient, QCursor,
    QFont, QFontDatabase, QGradient, QIcon,
    QImage, QKeySequence, QLinearGradient, QPainter,
    QPalette, QPixmap, QRadialGradient, QTransform)
from PySide6.QtWidgets import (QApplication, QCheckBox, QComboBox, QFrame,
    QGroupBox, QHBoxLayout, QLabel, QLineEdit,
    QMainWindow, QProgressBar, QPushButton, QSizePolicy,
    QVBoxLayout, QWidget)

class Ui_MainWindow(object):
    def setupUi(self, MainWindow):
        if not MainWindow.objectName():
            MainWindow.setObjectName(u"MainWindow")
        MainWindow.resize(1470, 790)
        self.centralwidget = QWidget(MainWindow)
        self.centralwidget.setObjectName(u"centralwidget")
        self.panel = QVBoxLayout(self.centralwidget)
        self.panel.setSpacing(5)
        self.panel.setObjectName(u"panel")
        self.columns = QHBoxLayout()
        self.columns.setSpacing(5)
        self.columns.setObjectName(u"columns")
        self.controls = QFrame(self.centralwidget)
        self.controls.setObjectName(u"controls")
        self.controlsColumn = QVBoxLayout(self.controls)
        self.controlsColumn.setSpacing(5)
        self.controlsColumn.setObjectName(u"controlsColumn")
        self.acquisition = QGroupBox(self.controls)
        self.acquisition.setObjectName(u"acquisition")
        self.box18 = QVBoxLayout(self.acquisition)
        self.box18.setSpacing(5)
        self.box18.setObjectName(u"box18")
        self.box2 = QHBoxLayout()
        self.box2.setSpacing(5)
        self.box2.setObjectName(u"box2")
        self.caption1 = QLabel(self.acquisition)
        self.caption1.setObjectName(u"caption1")

        self.box2.addWidget(self.caption1)

        self.mode = QComboBox(self.acquisition)
        self.mode.addItem("")
        self.mode.addItem("")
        self.mode.setObjectName(u"mode")

        self.box2.addWidget(self.mode)


        self.box18.addLayout(self.box2)

        self.box3 = QHBoxLayout()
        self.box3.setSpacing(5)
        self.box3.setObjectName(u"box3")
        self.runLed = QLabel(self.acquisition)
        self.runLed.setObjectName(u"runLed")

        self.box3.addWidget(self.runLed)

        self.run = QPushButton(self.acquisition)
        self.run.setObjectName(u"run")

        self.box3.addWidget(self.run)

        self.stop = QPushButton(self.acquisition)
        self.stop.setObjectName(u"stop")

        self.box3.addWidget(self.stop)

        self.closeButton = QPushButton(self.acquisition)
        self.closeButton.setObjectName(u"closeButton")

        self.box3.addWidget(self.closeButton)


        self.box18.addLayout(self.box3)

        self.box12 = QHBoxLayout()
        self.box12.setSpacing(5)
        self.box12.setObjectName(u"box12")
        self.box5 = QVBoxLayout()
        self.box5.setSpacing(5)
        self.box5.setObjectName(u"box5")
        self.caption4 = QLabel(self.acquisition)
        self.caption4.setObjectName(u"caption4")

        self.box5.addWidget(self.caption4)

        self.repeat = QLineEdit(self.acquisition)
        self.repeat.setObjectName(u"repeat")

        self.box5.addWidget(self.repeat)


        self.box12.addLayout(self.box5)

        self.box7 = QVBoxLayout()
        self.box7.setSpacing(5)
        self.box7.setObjectName(u"box7")
        self.caption6 = QLabel(self.acquisition)
        self.caption6.setObjectName(u"caption6")

        self.box7.addWidget(self.caption6)

        self.actGateValue = QLabel(self.acquisition)
        self.actGateValue.setObjectName(u"actGateValue")

        self.box7.addWidget(self.actGateValue)


        self.box12.addLayout(self.box7)

        self.box9 = QVBoxLayout()
        self.box9.setSpacing(5)
        self.box9.setObjectName(u"box9")
        self.caption8 = QLabel(self.acquisition)
        self.caption8.setObjectName(u"caption8")

        self.box9.addWidget(self.caption8)

        self.loops = QLineEdit(self.acquisition)
        self.loops.setObjectName(u"loops")

        self.box9.addWidget(self.loops)


        self.box12.addLayout(self.box9)

        self.box11 = QVBoxLayout()
        self.box11.setSpacing(5)
        self.box11.setObjectName(u"box11")
        self.caption10 = QLabel(self.acquisition)
        self.caption10.setObjectName(u"caption10")

        self.box11.addWidget(self.caption10)

        self.actLoopValue = QLabel(self.acquisition)
        self.actLoopValue.setObjectName(u"actLoopValue")

        self.box11.addWidget(self.actLoopValue)


        self.box12.addLayout(self.box11)


        self.box18.addLayout(self.box12)

        self.box17 = QHBoxLayout()
        self.box17.setSpacing(5)
        self.box17.setObjectName(u"box17")
        self.box14 = QVBoxLayout()
        self.box14.setSpacing(5)
        self.box14.setObjectName(u"box14")
        self.caption13 = QLabel(self.acquisition)
        self.caption13.setObjectName(u"caption13")

        self.box14.addWidget(self.caption13)

        self.widthValue = QLabel(self.acquisition)
        self.widthValue.setObjectName(u"widthValue")

        self.box14.addWidget(self.widthValue)


        self.box17.addLayout(self.box14)

        self.box16 = QVBoxLayout()
        self.box16.setSpacing(5)
        self.box16.setObjectName(u"box16")
        self.caption15 = QLabel(self.acquisition)
        self.caption15.setObjectName(u"caption15")

        self.box16.addWidget(self.caption15)

        self.photonsValue = QLabel(self.acquisition)
        self.photonsValue.setObjectName(u"photonsValue")

        self.box16.addWidget(self.photonsValue)


        self.box17.addLayout(self.box16)


        self.box18.addLayout(self.box17)

        self.progress = QProgressBar(self.acquisition)
        self.progress.setObjectName(u"progress")
        self.progress.setValue(0)

        self.box18.addWidget(self.progress)

        self.gateStatus = QLabel(self.acquisition)
        self.gateStatus.setObjectName(u"gateStatus")

        self.box18.addWidget(self.gateStatus)


        self.controlsColumn.addWidget(self.acquisition)

        self.ports = QGroupBox(self.controls)
        self.ports.setObjectName(u"ports")
        self.box32 = QVBoxLayout(self.ports)
        self.box32.setSpacing(5)
        self.box32.setObjectName(u"box32")
        self.channelSettings = QPushButton(self.ports)
        self.channelSettings.setObjectName(u"channelSettings")

        self.box32.addWidget(self.channelSettings)

        self.box23 = QHBoxLayout()
        self.box23.setSpacing(5)
        self.box23.setObjectName(u"box23")
        self.box20 = QVBoxLayout()
        self.box20.setSpacing(5)
        self.box20.setObjectName(u"box20")
        self.caption19 = QLabel(self.ports)
        self.caption19.setObjectName(u"caption19")

        self.box20.addWidget(self.caption19)

        self.signalsEdit = QLineEdit(self.ports)
        self.signalsEdit.setObjectName(u"signalsEdit")

        self.box20.addWidget(self.signalsEdit)


        self.box23.addLayout(self.box20)

        self.box22 = QVBoxLayout()
        self.box22.setSpacing(5)
        self.box22.setObjectName(u"box22")
        self.caption21 = QLabel(self.ports)
        self.caption21.setObjectName(u"caption21")

        self.box22.addWidget(self.caption21)

        self.trigger = QLineEdit(self.ports)
        self.trigger.setObjectName(u"trigger")

        self.box22.addWidget(self.trigger)


        self.box23.addLayout(self.box22)


        self.box32.addLayout(self.box23)


        self.controlsColumn.addWidget(self.ports)

        self.sequence = QGroupBox(self.controls)
        self.sequence.setObjectName(u"sequence")
        self.box38 = QVBoxLayout(self.sequence)
        self.box38.setSpacing(5)
        self.box38.setObjectName(u"box38")
        self.caption33 = QLabel(self.sequence)
        self.caption33.setObjectName(u"caption33")

        self.box38.addWidget(self.caption33)

        self.box34 = QHBoxLayout()
        self.box34.setSpacing(5)
        self.box34.setObjectName(u"box34")
        self.listPath = QLineEdit(self.sequence)
        self.listPath.setObjectName(u"listPath")

        self.box34.addWidget(self.listPath)

        self.openList = QPushButton(self.sequence)
        self.openList.setObjectName(u"openList")

        self.box34.addWidget(self.openList)


        self.box38.addLayout(self.box34)

        self.box37 = QHBoxLayout()
        self.box37.setSpacing(5)
        self.box37.setObjectName(u"box37")
        self.listLed = QLabel(self.sequence)
        self.listLed.setObjectName(u"listLed")

        self.box37.addWidget(self.listLed)

        self.runList = QPushButton(self.sequence)
        self.runList.setObjectName(u"runList")

        self.box37.addWidget(self.runList)

        self.box36 = QVBoxLayout()
        self.box36.setSpacing(5)
        self.box36.setObjectName(u"box36")
        self.caption35 = QLabel(self.sequence)
        self.caption35.setObjectName(u"caption35")

        self.box36.addWidget(self.caption35)

        self.listRowValue = QLabel(self.sequence)
        self.listRowValue.setObjectName(u"listRowValue")

        self.box36.addWidget(self.listRowValue)


        self.box37.addLayout(self.box36)


        self.box38.addLayout(self.box37)


        self.controlsColumn.addWidget(self.sequence)

        self.controlsColumn.setStretch(0, 4)
        self.controlsColumn.setStretch(1, 3)
        self.controlsColumn.setStretch(2, 2)

        self.columns.addWidget(self.controls)

        self.waveforms = QFrame(self.centralwidget)
        self.waveforms.setObjectName(u"waveforms")
        self.waveformsColumn = QVBoxLayout(self.waveforms)
        self.waveformsColumn.setSpacing(5)
        self.waveformsColumn.setObjectName(u"waveformsColumn")
        self.caption43 = QLabel(self.waveforms)
        self.caption43.setObjectName(u"caption43")

        self.waveformsColumn.addWidget(self.caption43)

        self.box44 = QHBoxLayout()
        self.box44.setSpacing(5)
        self.box44.setObjectName(u"box44")
        self.runVariable = QLineEdit(self.waveforms)
        self.runVariable.setObjectName(u"runVariable")
        self.runVariable.setMaximumSize(QSize(86, 16777215))

        self.box44.addWidget(self.runVariable)

        self.folder = QLineEdit(self.waveforms)
        self.folder.setObjectName(u"folder")

        self.box44.addWidget(self.folder)

        self.browse = QPushButton(self.waveforms)
        self.browse.setObjectName(u"browse")

        self.box44.addWidget(self.browse)


        self.waveformsColumn.addLayout(self.box44)


        self.columns.addWidget(self.waveforms)

        self.cavity = QFrame(self.centralwidget)
        self.cavity.setObjectName(u"cavity")
        self.cavityColumn = QVBoxLayout(self.cavity)
        self.cavityColumn.setSpacing(5)
        self.cavityColumn.setObjectName(u"cavityColumn")
        self.scanControl = QGroupBox(self.cavity)
        self.scanControl.setObjectName(u"scanControl")
        self.box78 = QVBoxLayout(self.scanControl)
        self.box78.setSpacing(5)
        self.box78.setObjectName(u"box78")
        self.box46 = QHBoxLayout()
        self.box46.setSpacing(5)
        self.box46.setObjectName(u"box46")
        self.caption45 = QLabel(self.scanControl)
        self.caption45.setObjectName(u"caption45")

        self.box46.addWidget(self.caption45)

        self.refreshVisa = QPushButton(self.scanControl)
        self.refreshVisa.setObjectName(u"refreshVisa")

        self.box46.addWidget(self.refreshVisa)

        self.read = QPushButton(self.scanControl)
        self.read.setObjectName(u"read")

        self.box46.addWidget(self.read)


        self.box78.addLayout(self.box46)

        self.address = QComboBox(self.scanControl)
        self.address.setObjectName(u"address")
        self.address.setEditable(True)
        self.address.setInsertPolicy(QComboBox.NoInsert)

        self.box78.addWidget(self.address)

        self.box51 = QHBoxLayout()
        self.box51.setSpacing(5)
        self.box51.setObjectName(u"box51")
        self.box48 = QVBoxLayout()
        self.box48.setSpacing(5)
        self.box48.setObjectName(u"box48")
        self.caption47 = QLabel(self.scanControl)
        self.caption47.setObjectName(u"caption47")

        self.box48.addWidget(self.caption47)

        self.output = QComboBox(self.scanControl)
        self.output.addItem("")
        self.output.addItem("")
        self.output.addItem("")
        self.output.setObjectName(u"output")

        self.box48.addWidget(self.output)


        self.box51.addLayout(self.box48)

        self.box50 = QVBoxLayout()
        self.box50.setSpacing(5)
        self.box50.setObjectName(u"box50")
        self.caption49 = QLabel(self.scanControl)
        self.caption49.setObjectName(u"caption49")

        self.box50.addWidget(self.caption49)

        self.actualValue = QLabel(self.scanControl)
        self.actualValue.setObjectName(u"actualValue")

        self.box50.addWidget(self.actualValue)


        self.box51.addLayout(self.box50)


        self.box78.addLayout(self.box51)

        self.rfRow = QHBoxLayout()
        self.rfRow.setObjectName(u"rfRow")
        self.rfLabel = QLabel(self.scanControl)
        self.rfLabel.setObjectName(u"rfLabel")

        self.rfRow.addWidget(self.rfLabel)

        self.rfInput = QLineEdit(self.scanControl)
        self.rfInput.setObjectName(u"rfInput")

        self.rfRow.addWidget(self.rfInput)

        self.setRf = QPushButton(self.scanControl)
        self.setRf.setObjectName(u"setRf")

        self.rfRow.addWidget(self.setRf)


        self.box78.addLayout(self.rfRow)

        self.box56 = QHBoxLayout()
        self.box56.setSpacing(5)
        self.box56.setObjectName(u"box56")
        self.box53 = QVBoxLayout()
        self.box53.setSpacing(5)
        self.box53.setObjectName(u"box53")
        self.caption52 = QLabel(self.scanControl)
        self.caption52.setObjectName(u"caption52")

        self.box53.addWidget(self.caption52)

        self.center = QLineEdit(self.scanControl)
        self.center.setObjectName(u"center")

        self.box53.addWidget(self.center)


        self.box56.addLayout(self.box53)

        self.box55 = QVBoxLayout()
        self.box55.setSpacing(5)
        self.box55.setObjectName(u"box55")
        self.caption54 = QLabel(self.scanControl)
        self.caption54.setObjectName(u"caption54")

        self.box55.addWidget(self.caption54)

        self.factor = QLineEdit(self.scanControl)
        self.factor.setObjectName(u"factor")

        self.box55.addWidget(self.factor)


        self.box56.addLayout(self.box55)


        self.box78.addLayout(self.box56)

        self.box59 = QHBoxLayout()
        self.box59.setSpacing(5)
        self.box59.setObjectName(u"box59")
        self.box58 = QVBoxLayout()
        self.box58.setSpacing(5)
        self.box58.setObjectName(u"box58")
        self.caption57 = QLabel(self.scanControl)
        self.caption57.setObjectName(u"caption57")

        self.box58.addWidget(self.caption57)

        self.delta = QLineEdit(self.scanControl)
        self.delta.setObjectName(u"delta")

        self.box58.addWidget(self.delta)


        self.box59.addLayout(self.box58)

        self.setFreq = QPushButton(self.scanControl)
        self.setFreq.setObjectName(u"setFreq")

        self.box59.addWidget(self.setFreq)


        self.box78.addLayout(self.box59)

        self.box64 = QHBoxLayout()
        self.box64.setSpacing(5)
        self.box64.setObjectName(u"box64")
        self.box61 = QVBoxLayout()
        self.box61.setSpacing(5)
        self.box61.setObjectName(u"box61")
        self.caption60 = QLabel(self.scanControl)
        self.caption60.setObjectName(u"caption60")

        self.box61.addWidget(self.caption60)

        self.step = QLineEdit(self.scanControl)
        self.step.setObjectName(u"step")

        self.box61.addWidget(self.step)


        self.box64.addLayout(self.box61)

        self.box63 = QVBoxLayout()
        self.box63.setSpacing(5)
        self.box63.setObjectName(u"box63")
        self.caption62 = QLabel(self.scanControl)
        self.caption62.setObjectName(u"caption62")

        self.box63.addWidget(self.caption62)

        self.span = QLineEdit(self.scanControl)
        self.span.setObjectName(u"span")

        self.box63.addWidget(self.span)


        self.box64.addLayout(self.box63)


        self.box78.addLayout(self.box64)

        self.box69 = QHBoxLayout()
        self.box69.setSpacing(5)
        self.box69.setObjectName(u"box69")
        self.box66 = QVBoxLayout()
        self.box66.setSpacing(5)
        self.box66.setObjectName(u"box66")
        self.caption65 = QLabel(self.scanControl)
        self.caption65.setObjectName(u"caption65")

        self.box66.addWidget(self.caption65)

        self.average = QLineEdit(self.scanControl)
        self.average.setObjectName(u"average")

        self.box66.addWidget(self.average)


        self.box69.addLayout(self.box66)

        self.box68 = QVBoxLayout()
        self.box68.setSpacing(5)
        self.box68.setObjectName(u"box68")
        self.caption67 = QLabel(self.scanControl)
        self.caption67.setObjectName(u"caption67")

        self.box68.addWidget(self.caption67)

        self.probe = QLineEdit(self.scanControl)
        self.probe.setObjectName(u"probe")

        self.box68.addWidget(self.probe)


        self.box69.addLayout(self.box68)


        self.box78.addLayout(self.box69)

        self.box74 = QHBoxLayout()
        self.box74.setSpacing(5)
        self.box74.setObjectName(u"box74")
        self.box71 = QVBoxLayout()
        self.box71.setSpacing(5)
        self.box71.setObjectName(u"box71")
        self.caption70 = QLabel(self.scanControl)
        self.caption70.setObjectName(u"caption70")

        self.box71.addWidget(self.caption70)

        self.scanChannels = QLineEdit(self.scanControl)
        self.scanChannels.setObjectName(u"scanChannels")

        self.box71.addWidget(self.scanChannels)


        self.box74.addLayout(self.box71)

        self.box73 = QVBoxLayout()
        self.box73.setSpacing(5)
        self.box73.setObjectName(u"box73")
        self.caption72 = QLabel(self.scanControl)
        self.caption72.setObjectName(u"caption72")

        self.box73.addWidget(self.caption72)

        self.settle = QLineEdit(self.scanControl)
        self.settle.setObjectName(u"settle")

        self.box73.addWidget(self.settle)


        self.box74.addLayout(self.box73)


        self.box78.addLayout(self.box74)

        self.box75 = QHBoxLayout()
        self.box75.setSpacing(5)
        self.box75.setObjectName(u"box75")
        self.scanLed = QLabel(self.scanControl)
        self.scanLed.setObjectName(u"scanLed")

        self.box75.addWidget(self.scanLed)

        self.scan = QPushButton(self.scanControl)
        self.scan.setObjectName(u"scan")

        self.box75.addWidget(self.scan)


        self.box78.addLayout(self.box75)

        self.box76 = QHBoxLayout()
        self.box76.setSpacing(5)
        self.box76.setObjectName(u"box76")
        self.fitLed = QLabel(self.scanControl)
        self.fitLed.setObjectName(u"fitLed")

        self.box76.addWidget(self.fitLed)

        self.fit = QPushButton(self.scanControl)
        self.fit.setObjectName(u"fit")

        self.box76.addWidget(self.fit)

        self.stopScan = QPushButton(self.scanControl)
        self.stopScan.setObjectName(u"stopScan")

        self.box76.addWidget(self.stopScan)


        self.box78.addLayout(self.box76)

        self.box77 = QHBoxLayout()
        self.box77.setSpacing(5)
        self.box77.setObjectName(u"box77")
        self.applyLed = QLabel(self.scanControl)
        self.applyLed.setObjectName(u"applyLed")

        self.box77.addWidget(self.applyLed)

        self.applyFit = QPushButton(self.scanControl)
        self.applyFit.setObjectName(u"applyFit")

        self.box77.addWidget(self.applyFit)

        self.sign = QComboBox(self.scanControl)
        self.sign.addItem("")
        self.sign.addItem("")
        self.sign.setObjectName(u"sign")

        self.box77.addWidget(self.sign)


        self.box78.addLayout(self.box77)

        self.scanProgress = QProgressBar(self.scanControl)
        self.scanProgress.setObjectName(u"scanProgress")
        self.scanProgress.setValue(0)

        self.box78.addWidget(self.scanProgress)


        self.cavityColumn.addWidget(self.scanControl)

        self.cavityColumn.setStretch(0, 1)

        self.columns.addWidget(self.cavity)

        self.results = QFrame(self.centralwidget)
        self.results.setObjectName(u"results")
        self.resultsColumn = QVBoxLayout(self.results)
        self.resultsColumn.setSpacing(5)
        self.resultsColumn.setObjectName(u"resultsColumn")
        self.spectrumHeader = QHBoxLayout()
        self.spectrumHeader.setObjectName(u"spectrumHeader")
        self.spectrumTitle = QLabel(self.results)
        self.spectrumTitle.setObjectName(u"spectrumTitle")

        self.spectrumHeader.addWidget(self.spectrumTitle)

        self.resetSpectrum = QPushButton(self.results)
        self.resetSpectrum.setObjectName(u"resetSpectrum")

        self.spectrumHeader.addWidget(self.resetSpectrum)

        self.spectrumHeader.setStretch(0, 1)

        self.resultsColumn.addLayout(self.spectrumHeader)

        self.spectrum = QWidget(self.results)
        self.spectrum.setObjectName(u"spectrum")
        self.spectrumLayout = QVBoxLayout(self.spectrum)
        self.spectrumLayout.setSpacing(5)
        self.spectrumLayout.setObjectName(u"spectrumLayout")
        self.spectrumLayout.setContentsMargins(0, 0, 0, 0)

        self.resultsColumn.addWidget(self.spectrum)

        self.spectrumLegend = QHBoxLayout()
        self.spectrumLegend.setObjectName(u"spectrumLegend")
        self.pointKey = QLabel(self.results)
        self.pointKey.setObjectName(u"pointKey")

        self.spectrumLegend.addWidget(self.pointKey)

        self.fitKey = QLabel(self.results)
        self.fitKey.setObjectName(u"fitKey")

        self.spectrumLegend.addWidget(self.fitKey)

        self.showErrors = QCheckBox(self.results)
        self.showErrors.setObjectName(u"showErrors")
        self.showErrors.setChecked(True)

        self.spectrumLegend.addWidget(self.showErrors)


        self.resultsColumn.addLayout(self.spectrumLegend)

        self.parameters = QGroupBox(self.results)
        self.parameters.setObjectName(u"parameters")
        self.box93 = QVBoxLayout(self.parameters)
        self.box93.setSpacing(5)
        self.box93.setObjectName(u"box93")
        self.box85 = QHBoxLayout()
        self.box85.setSpacing(5)
        self.box85.setObjectName(u"box85")
        self.box82 = QVBoxLayout()
        self.box82.setSpacing(5)
        self.box82.setObjectName(u"box82")
        self.caption81 = QLabel(self.parameters)
        self.caption81.setObjectName(u"caption81")

        self.box82.addWidget(self.caption81)

        self.frequencyValue = QLabel(self.parameters)
        self.frequencyValue.setObjectName(u"frequencyValue")

        self.box82.addWidget(self.frequencyValue)


        self.box85.addLayout(self.box82)

        self.box84 = QVBoxLayout()
        self.box84.setSpacing(5)
        self.box84.setObjectName(u"box84")
        self.caption83 = QLabel(self.parameters)
        self.caption83.setObjectName(u"caption83")

        self.box84.addWidget(self.caption83)

        self.linewidthValue = QLabel(self.parameters)
        self.linewidthValue.setObjectName(u"linewidthValue")

        self.box84.addWidget(self.linewidthValue)


        self.box85.addLayout(self.box84)


        self.box93.addLayout(self.box85)

        self.box90 = QHBoxLayout()
        self.box90.setSpacing(5)
        self.box90.setObjectName(u"box90")
        self.box87 = QVBoxLayout()
        self.box87.setSpacing(5)
        self.box87.setObjectName(u"box87")
        self.caption86 = QLabel(self.parameters)
        self.caption86.setObjectName(u"caption86")

        self.box87.addWidget(self.caption86)

        self.heightValue = QLabel(self.parameters)
        self.heightValue.setObjectName(u"heightValue")

        self.box87.addWidget(self.heightValue)


        self.box90.addLayout(self.box87)

        self.box89 = QVBoxLayout()
        self.box89.setSpacing(5)
        self.box89.setObjectName(u"box89")
        self.caption88 = QLabel(self.parameters)
        self.caption88.setObjectName(u"caption88")

        self.box89.addWidget(self.caption88)

        self.offsetValue = QLabel(self.parameters)
        self.offsetValue.setObjectName(u"offsetValue")

        self.box89.addWidget(self.offsetValue)


        self.box90.addLayout(self.box89)


        self.box93.addLayout(self.box90)

        self.box92 = QVBoxLayout()
        self.box92.setSpacing(5)
        self.box92.setObjectName(u"box92")
        self.caption91 = QLabel(self.parameters)
        self.caption91.setObjectName(u"caption91")

        self.box92.addWidget(self.caption91)

        self.opticalValue = QLabel(self.parameters)
        self.opticalValue.setObjectName(u"opticalValue")

        self.box92.addWidget(self.opticalValue)


        self.box93.addLayout(self.box92)

        self.fitStatus = QLabel(self.parameters)
        self.fitStatus.setObjectName(u"fitStatus")

        self.box93.addWidget(self.fitStatus)


        self.resultsColumn.addWidget(self.parameters)

        self.resultsColumn.setStretch(1, 1)

        self.columns.addWidget(self.results)

        self.columns.setStretch(0, 21)
        self.columns.setStretch(1, 26)
        self.columns.setStretch(2, 22)
        self.columns.setStretch(3, 31)

        self.panel.addLayout(self.columns)

        self.rateBar = QFrame(self.centralwidget)
        self.rateBar.setObjectName(u"rateBar")
        self.rateLayout = QHBoxLayout(self.rateBar)
        self.rateLayout.setObjectName(u"rateLayout")
        self.rateLayout.setContentsMargins(-1, 4, -1, 4)
        self.rateLed = QLabel(self.rateBar)
        self.rateLed.setObjectName(u"rateLed")

        self.rateLayout.addWidget(self.rateLed)

        self.rateStatus = QLabel(self.rateBar)
        self.rateStatus.setObjectName(u"rateStatus")

        self.rateLayout.addWidget(self.rateStatus)

        self.rateLabel1 = QLabel(self.rateBar)
        self.rateLabel1.setObjectName(u"rateLabel1")

        self.rateLayout.addWidget(self.rateLabel1)

        self.rate1Value = QLabel(self.rateBar)
        self.rate1Value.setObjectName(u"rate1Value")

        self.rateLayout.addWidget(self.rate1Value)

        self.rateLabel2 = QLabel(self.rateBar)
        self.rateLabel2.setObjectName(u"rateLabel2")

        self.rateLayout.addWidget(self.rateLabel2)

        self.rate2Value = QLabel(self.rateBar)
        self.rate2Value.setObjectName(u"rate2Value")

        self.rateLayout.addWidget(self.rate2Value)

        self.rateLabel3 = QLabel(self.rateBar)
        self.rateLabel3.setObjectName(u"rateLabel3")

        self.rateLayout.addWidget(self.rateLabel3)

        self.rate3Value = QLabel(self.rateBar)
        self.rate3Value.setObjectName(u"rate3Value")

        self.rateLayout.addWidget(self.rate3Value)

        self.rateLabel4 = QLabel(self.rateBar)
        self.rateLabel4.setObjectName(u"rateLabel4")

        self.rateLayout.addWidget(self.rateLabel4)

        self.rate4Value = QLabel(self.rateBar)
        self.rate4Value.setObjectName(u"rate4Value")

        self.rateLayout.addWidget(self.rate4Value)

        self.rateLabel5 = QLabel(self.rateBar)
        self.rateLabel5.setObjectName(u"rateLabel5")

        self.rateLayout.addWidget(self.rateLabel5)

        self.rate5Value = QLabel(self.rateBar)
        self.rate5Value.setObjectName(u"rate5Value")

        self.rateLayout.addWidget(self.rate5Value)

        self.rateLabel6 = QLabel(self.rateBar)
        self.rateLabel6.setObjectName(u"rateLabel6")

        self.rateLayout.addWidget(self.rateLabel6)

        self.rate6Value = QLabel(self.rateBar)
        self.rate6Value.setObjectName(u"rate6Value")

        self.rateLayout.addWidget(self.rate6Value)

        self.rateLabel7 = QLabel(self.rateBar)
        self.rateLabel7.setObjectName(u"rateLabel7")

        self.rateLayout.addWidget(self.rateLabel7)

        self.rate7Value = QLabel(self.rateBar)
        self.rate7Value.setObjectName(u"rate7Value")

        self.rateLayout.addWidget(self.rate7Value)

        self.rateLabel8 = QLabel(self.rateBar)
        self.rateLabel8.setObjectName(u"rateLabel8")

        self.rateLayout.addWidget(self.rateLabel8)

        self.rate8Value = QLabel(self.rateBar)
        self.rate8Value.setObjectName(u"rate8Value")

        self.rateLayout.addWidget(self.rate8Value)


        self.panel.addWidget(self.rateBar)

        self.switchBar = QFrame(self.centralwidget)
        self.switchBar.setObjectName(u"switchBar")
        self.switchLayout = QHBoxLayout(self.switchBar)
        self.switchLayout.setObjectName(u"switchLayout")
        self.saveData = QCheckBox(self.switchBar)
        self.saveData.setObjectName(u"saveData")
        self.saveData.setChecked(True)

        self.switchLayout.addWidget(self.saveData)

        self.calibration = QCheckBox(self.switchBar)
        self.calibration.setObjectName(u"calibration")
        self.calibration.setChecked(False)

        self.switchLayout.addWidget(self.calibration)

        self.syncControl = QCheckBox(self.switchBar)
        self.syncControl.setObjectName(u"syncControl")
        self.syncControl.setEnabled(False)

        self.switchLayout.addWidget(self.syncControl)

        self.runControl = QCheckBox(self.switchBar)
        self.runControl.setObjectName(u"runControl")
        self.runControl.setEnabled(False)

        self.switchLayout.addWidget(self.runControl)

        self.runCavity = QCheckBox(self.switchBar)
        self.runCavity.setObjectName(u"runCavity")
        self.runCavity.setChecked(True)

        self.switchLayout.addWidget(self.runCavity)

        self.calibration2 = QCheckBox(self.switchBar)
        self.calibration2.setObjectName(u"calibration2")
        self.calibration2.setEnabled(False)

        self.switchLayout.addWidget(self.calibration2)

        self.runCavity2 = QCheckBox(self.switchBar)
        self.runCavity2.setObjectName(u"runCavity2")
        self.runCavity2.setEnabled(False)

        self.switchLayout.addWidget(self.runCavity2)

        self.runScpi = QCheckBox(self.switchBar)
        self.runScpi.setObjectName(u"runScpi")
        self.runScpi.setEnabled(False)

        self.switchLayout.addWidget(self.runScpi)


        self.panel.addWidget(self.switchBar)

        self.box94 = QHBoxLayout()
        self.box94.setSpacing(5)
        self.box94.setObjectName(u"box94")
        self.saveDefaults = QPushButton(self.centralwidget)
        self.saveDefaults.setObjectName(u"saveDefaults")

        self.box94.addWidget(self.saveDefaults)

        self.status = QLabel(self.centralwidget)
        self.status.setObjectName(u"status")

        self.box94.addWidget(self.status)

        self.coords = QLabel(self.centralwidget)
        self.coords.setObjectName(u"coords")

        self.box94.addWidget(self.coords)


        self.panel.addLayout(self.box94)

        self.panel.setStretch(0, 1)
        MainWindow.setCentralWidget(self.centralwidget)

        self.retranslateUi(MainWindow)

        QMetaObject.connectSlotsByName(MainWindow)
    # setupUi

    def retranslateUi(self, MainWindow):
        MainWindow.setWindowTitle(QCoreApplication.translate("MainWindow", u"SPCM  \u00b7  Time Tagger 20   /   Cav1  \u2014  Front Panel", None))
        self.acquisition.setTitle(QCoreApplication.translate("MainWindow", u"Time Tagger control", None))
        self.caption1.setText(QCoreApplication.translate("MainWindow", u"Mode", None))
        self.mode.setItemText(0, QCoreApplication.translate("MainWindow", u"\u79bb\u7ebf\u6a21\u62df", None))
        self.mode.setItemText(1, QCoreApplication.translate("MainWindow", u"\u5b9e\u673a \u00b7 Time Tagger 20", None))

        self.runLed.setText("")
        self.run.setText(QCoreApplication.translate("MainWindow", u"Run", None))
        self.stop.setText(QCoreApplication.translate("MainWindow", u"STOP", None))
        self.closeButton.setText(QCoreApplication.translate("MainWindow", u"CLOSE", None))
        self.caption4.setText(QCoreApplication.translate("MainWindow", u"RepeatTimes", None))
        self.repeat.setText(QCoreApplication.translate("MainWindow", u"30", None))
        self.caption6.setText(QCoreApplication.translate("MainWindow", u"Gate", None))
        self.actGateValue.setText(QCoreApplication.translate("MainWindow", u"\u2014", None))
        self.caption8.setText(QCoreApplication.translate("MainWindow", u"LoopTimes", None))
        self.loops.setText(QCoreApplication.translate("MainWindow", u"1", None))
        self.caption10.setText(QCoreApplication.translate("MainWindow", u"Loop", None))
        self.actLoopValue.setText(QCoreApplication.translate("MainWindow", u"\u2014", None))
        self.caption13.setText(QCoreApplication.translate("MainWindow", u"Pulse width (\u03bcs)", None))
        self.widthValue.setText(QCoreApplication.translate("MainWindow", u"\u2014", None))
        self.caption15.setText(QCoreApplication.translate("MainWindow", u"PhotonNum", None))
        self.photonsValue.setText(QCoreApplication.translate("MainWindow", u"\u2014", None))
        self.gateStatus.setText(QCoreApplication.translate("MainWindow", u"Idle", None))
        self.ports.setTitle(QCoreApplication.translate("MainWindow", u"Channel setting", None))
        self.channelSettings.setText(QCoreApplication.translate("MainWindow", u"CH1\u20138   Level / Delay...", None))
        self.caption19.setText(QCoreApplication.translate("MainWindow", u"Signal channels", None))
        self.signalsEdit.setText(QCoreApplication.translate("MainWindow", u"1,2", None))
        self.caption21.setText(QCoreApplication.translate("MainWindow", u"Gate CH", None))
        self.trigger.setText(QCoreApplication.translate("MainWindow", u"8", None))
        self.sequence.setTitle(QCoreApplication.translate("MainWindow", u"Runlist", None))
        self.caption33.setText(QCoreApplication.translate("MainWindow", u"VarList Path  \u00b7  Variable", None))
        self.listPath.setText("")
        self.openList.setText(QCoreApplication.translate("MainWindow", u"...", None))
        self.listLed.setText("")
        self.runList.setText(QCoreApplication.translate("MainWindow", u"Runlist", None))
        self.caption35.setText(QCoreApplication.translate("MainWindow", u"Row", None))
        self.listRowValue.setText(QCoreApplication.translate("MainWindow", u"\u2014", None))
        self.caption43.setText(QCoreApplication.translate("MainWindow", u"Variable (Run)\u3000 /\u3000 Experiment data path", None))
        self.runVariable.setText(QCoreApplication.translate("MainWindow", u"0", None))
#if QT_CONFIG(tooltip)
        self.runVariable.setToolTip(QCoreApplication.translate("MainWindow", u"\u666e\u901a Run \u7684\u6587\u4ef6\u540d\u53d8\u91cf\uff0c\u4f8b\u5982 -5 \u5bf9\u5e94 -5.csv\u3002Runlist \u4f7f\u7528\u5217\u8868\u4e2d\u7684\u503c\u3002", None))
#endif // QT_CONFIG(tooltip)
        self.folder.setText(QCoreApplication.translate("MainWindow", u"data", None))
        self.browse.setText(QCoreApplication.translate("MainWindow", u"...", None))
        self.scanControl.setTitle(QCoreApplication.translate("MainWindow", u"Scan control Cav1", None))
        self.caption45.setText(QCoreApplication.translate("MainWindow", u"VISA address", None))
        self.refreshVisa.setText(QCoreApplication.translate("MainWindow", u"\u5237\u65b0", None))
#if QT_CONFIG(tooltip)
        self.refreshVisa.setToolTip(QCoreApplication.translate("MainWindow", u"\u679a\u4e3e\u672c\u673a VISA \u8d44\u6e90\uff0c\u4fdd\u7559\u5f53\u524d\u5730\u5740", None))
#endif // QT_CONFIG(tooltip)
        self.read.setText(QCoreApplication.translate("MainWindow", u"Read Hz", None))
        self.caption47.setText(QCoreApplication.translate("MainWindow", u"Output", None))
        self.output.setItemText(0, QCoreApplication.translate("MainWindow", u"SOUR1", None))
        self.output.setItemText(1, QCoreApplication.translate("MainWindow", u"SOUR2", None))
        self.output.setItemText(2, QCoreApplication.translate("MainWindow", u"SOUR1 + SOUR2", None))

        self.caption49.setText(QCoreApplication.translate("MainWindow", u"AWG RF (Hz)", None))
        self.actualValue.setText(QCoreApplication.translate("MainWindow", u"\u2014", None))
        self.rfLabel.setText(QCoreApplication.translate("MainWindow", u"AWG (Hz)", None))
        self.rfInput.setText(QCoreApplication.translate("MainWindow", u"80000000", None))
        self.setRf.setText(QCoreApplication.translate("MainWindow", u"Set RF", None))
        self.caption52.setText(QCoreApplication.translate("MainWindow", u"Optical f\u2080 (Hz)", None))
        self.center.setText(QCoreApplication.translate("MainWindow", u"160000000", None))
        self.caption54.setText(QCoreApplication.translate("MainWindow", u"N", None))
        self.factor.setText(QCoreApplication.translate("MainWindow", u"+2", None))
        self.caption57.setText(QCoreApplication.translate("MainWindow", u"Optical \u03b4 (Hz)", None))
        self.delta.setText(QCoreApplication.translate("MainWindow", u"0", None))
        self.setFreq.setText(QCoreApplication.translate("MainWindow", u"Set (f\u2080 + \u03b4)/N", None))
        self.caption60.setText(QCoreApplication.translate("MainWindow", u"Optical step (Hz)", None))
        self.step.setText(QCoreApplication.translate("MainWindow", u"50000", None))
        self.caption62.setText(QCoreApplication.translate("MainWindow", u"Optical span (Hz)", None))
        self.span.setText(QCoreApplication.translate("MainWindow", u"2000000", None))
        self.caption65.setText(QCoreApplication.translate("MainWindow", u"Average times", None))
        self.average.setText(QCoreApplication.translate("MainWindow", u"3", None))
        self.caption67.setText(QCoreApplication.translate("MainWindow", u"Probe time (\u03bcs)", None))
        self.probe.setText(QCoreApplication.translate("MainWindow", u"1000", None))
        self.caption70.setText(QCoreApplication.translate("MainWindow", u"Count CH", None))
        self.scanChannels.setText(QCoreApplication.translate("MainWindow", u"1", None))
        self.caption72.setText(QCoreApplication.translate("MainWindow", u"Settle (ms)", None))
        self.settle.setText(QCoreApplication.translate("MainWindow", u"20", None))
        self.scanLed.setText("")
        self.scan.setText(QCoreApplication.translate("MainWindow", u"SCAN CAVITY PROFILE", None))
        self.fitLed.setText("")
        self.fit.setText(QCoreApplication.translate("MainWindow", u"FIT LORENTZ", None))
        self.stopScan.setText(QCoreApplication.translate("MainWindow", u"STOP", None))
        self.applyLed.setText("")
        self.applyFit.setText(QCoreApplication.translate("MainWindow", u"APPLY FIT", None))
        self.sign.setItemText(0, QCoreApplication.translate("MainWindow", u"Positive peak", None))
        self.sign.setItemText(1, QCoreApplication.translate("MainWindow", u"Negative dip", None))

        self.spectrumTitle.setText(QCoreApplication.translate("MainWindow", u"Cav1 \u00b7 Scan & Fit", None))
        self.resetSpectrum.setText(QCoreApplication.translate("MainWindow", u"\u6062\u590d\u5168\u56fe", None))
        self.pointKey.setText(QCoreApplication.translate("MainWindow", u"\u25cf \u5e73\u5747\u8ba1\u6570\u7387", None))
        self.fitKey.setText(QCoreApplication.translate("MainWindow", u"\u2501 \u6d1b\u4f26\u5179\u62df\u5408", None))
        self.showErrors.setText(QCoreApplication.translate("MainWindow", u"\u8bef\u5dee\u68d2 \u00b11\u03c3", None))
#if QT_CONFIG(tooltip)
        self.showErrors.setToolTip(QCoreApplication.translate("MainWindow", u"\u6bcf\u4e2a\u9891\u7387\u70b9\u91cd\u590d\u6d4b\u91cf\u7684\u6837\u672c\u6807\u51c6\u5dee", None))
#endif // QT_CONFIG(tooltip)
        self.parameters.setTitle(QCoreApplication.translate("MainWindow", u"Best fit parameters", None))
        self.caption81.setText(QCoreApplication.translate("MainWindow", u"Optical center (Hz)", None))
        self.frequencyValue.setText(QCoreApplication.translate("MainWindow", u"\u2014", None))
        self.caption83.setText(QCoreApplication.translate("MainWindow", u"Optical FWHM (Hz)", None))
        self.linewidthValue.setText(QCoreApplication.translate("MainWindow", u"\u2014", None))
        self.caption86.setText(QCoreApplication.translate("MainWindow", u"Height (cps)", None))
        self.heightValue.setText(QCoreApplication.translate("MainWindow", u"\u2014", None))
        self.caption88.setText(QCoreApplication.translate("MainWindow", u"Offset (cps)", None))
        self.offsetValue.setText(QCoreApplication.translate("MainWindow", u"\u2014", None))
        self.caption91.setText(QCoreApplication.translate("MainWindow", u"Optical shift = N \u00d7 AWG RF (Hz)", None))
        self.opticalValue.setText(QCoreApplication.translate("MainWindow", u"\u2014", None))
        self.fitStatus.setText(QCoreApplication.translate("MainWindow", u"\u7b49\u5f85\u626b\u63cf", None))
        self.rateLed.setText("")
        self.rateStatus.setText(QCoreApplication.translate("MainWindow", u"\u79bb\u7ebf \u00b7 cps", None))
        self.rateLabel1.setText(QCoreApplication.translate("MainWindow", u"CH1", None))
        self.rate1Value.setText(QCoreApplication.translate("MainWindow", u"\u2014", None))
        self.rateLabel2.setText(QCoreApplication.translate("MainWindow", u"CH2", None))
        self.rate2Value.setText(QCoreApplication.translate("MainWindow", u"\u2014", None))
        self.rateLabel3.setText(QCoreApplication.translate("MainWindow", u"CH3", None))
        self.rate3Value.setText(QCoreApplication.translate("MainWindow", u"\u2014", None))
        self.rateLabel4.setText(QCoreApplication.translate("MainWindow", u"CH4", None))
        self.rate4Value.setText(QCoreApplication.translate("MainWindow", u"\u2014", None))
        self.rateLabel5.setText(QCoreApplication.translate("MainWindow", u"CH5", None))
        self.rate5Value.setText(QCoreApplication.translate("MainWindow", u"\u2014", None))
        self.rateLabel6.setText(QCoreApplication.translate("MainWindow", u"CH6", None))
        self.rate6Value.setText(QCoreApplication.translate("MainWindow", u"\u2014", None))
        self.rateLabel7.setText(QCoreApplication.translate("MainWindow", u"CH7", None))
        self.rate7Value.setText(QCoreApplication.translate("MainWindow", u"\u2014", None))
        self.rateLabel8.setText(QCoreApplication.translate("MainWindow", u"CH8", None))
        self.rate8Value.setText(QCoreApplication.translate("MainWindow", u"\u2014", None))
        self.saveData.setText(QCoreApplication.translate("MainWindow", u"Save?", None))
#if QT_CONFIG(tooltip)
        self.saveData.setToolTip(QCoreApplication.translate("MainWindow", u"\u4fdd\u5b58\u95e8\u63a7\u5b9e\u9a8c\u8ba1\u6570\u548c\u65f6\u95f4\u6233\u3002\u624b\u52a8\u5e94\u7528\u62df\u5408\u6216\u81ea\u52a8\u6821\u51c6\u6210\u529f\u540e\u72ec\u7acb\u8ffd\u52a0\u9501\u8154\u65e5\u5fd7\u3002", None))
#endif // QT_CONFIG(tooltip)
        self.calibration.setText(QCoreApplication.translate("MainWindow", u"Cav freq calibration?", None))
#if QT_CONFIG(tooltip)
        self.calibration.setToolTip(QCoreApplication.translate("MainWindow", u"\u6bcf\u884c\u5b8c\u6210\u5168\u90e8 Loop \u540e\u91cd\u65b0\u626b\u63cf\u5e76\u5e94\u7528\u4e2d\u5fc3\u9891\u7387\uff0c\u5305\u62ec\u6700\u540e\u4e00\u884c", None))
#endif // QT_CONFIG(tooltip)
        self.syncControl.setText(QCoreApplication.translate("MainWindow", u"Control freq Sync?", None))
#if QT_CONFIG(tooltip)
        self.syncControl.setToolTip(QCoreApplication.translate("MainWindow", u"\u5f85\u786e\u8ba4\u63a7\u5236\u5149\u9891\u7387\u540c\u6b65\u5173\u7cfb", None))
#endif // QT_CONFIG(tooltip)
        self.runControl.setText(QCoreApplication.translate("MainWindow", u"Runlist Ctrl?", None))
#if QT_CONFIG(tooltip)
        self.runControl.setToolTip(QCoreApplication.translate("MainWindow", u"\u5f85\u786e\u8ba4\u63a7\u5236\u5149\u8bbe\u5907\u53ca\u6307\u4ee4", None))
#endif // QT_CONFIG(tooltip)
        self.runCavity.setText(QCoreApplication.translate("MainWindow", u"Runlist Cav?", None))
#if QT_CONFIG(tooltip)
        self.runCavity.setToolTip(QCoreApplication.translate("MainWindow", u"\u5f00\u542f\u65f6\u6bcf\u4e2a Loop \u524d\u8bbe\u7f6e \u03b4\uff0c\u5173\u95ed\u65f6 Variable \u4ec5\u7528\u4e8e\u547d\u540d\u3002\u6821\u51c6\u72ec\u7acb\u751f\u6548\u3002", None))
#endif // QT_CONFIG(tooltip)
        self.calibration2.setText(QCoreApplication.translate("MainWindow", u"Cav2 freq calibration?", None))
#if QT_CONFIG(tooltip)
        self.calibration2.setToolTip(QCoreApplication.translate("MainWindow", u"\u5355\u8154\u6a21\u5f0f", None))
#endif // QT_CONFIG(tooltip)
        self.runCavity2.setText(QCoreApplication.translate("MainWindow", u"Runlist Cav2?", None))
#if QT_CONFIG(tooltip)
        self.runCavity2.setToolTip(QCoreApplication.translate("MainWindow", u"\u5355\u8154\u6a21\u5f0f", None))
#endif // QT_CONFIG(tooltip)
        self.runScpi.setText(QCoreApplication.translate("MainWindow", u"Runlist SCPI?", None))
#if QT_CONFIG(tooltip)
        self.runScpi.setToolTip(QCoreApplication.translate("MainWindow", u"\u5916\u90e8 SCPI \u8bbe\u5907\u5c1a\u672a\u914d\u7f6e", None))
#endif // QT_CONFIG(tooltip)
        self.saveDefaults.setText(QCoreApplication.translate("MainWindow", u"\u4fdd\u5b58\u4e3a\u9ed8\u8ba4\u503c", None))
        self.status.setText(QCoreApplication.translate("MainWindow", u"\u5c31\u7eea", None))
        self.coords.setText("")
    # retranslateUi

