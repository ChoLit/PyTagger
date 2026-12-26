"""History viewer, kept separate from instrument acquisition."""
from PySide6 import QtCore as C, QtWidgets as W
from . import lock_history as history


class History(W.QDialog):
    def __init__(self,window,folder):
        super().__init__(window)
        self.window=window
        self.folder=folder
        self.setWindowTitle("Cavity Log  ·  锁腔历史")
        self.resize(770,540)
        box=W.QVBoxLayout(self)
        top=W.QHBoxLayout()
        box.addLayout(top)
        self.mode=W.QComboBox()
        self.mode.addItems(["实机历史","模拟记录"])
        top.addWidget(self.mode)
        top.addStretch()
        self.merge=W.QPushButton("合并旧日志…")
        self.merge.clicked.connect(self.import_files)
        top.addWidget(self.merge)
        refresh=W.QPushButton("刷新")
        refresh.clicked.connect(self.refresh)
        top.addWidget(refresh)
        self.info=W.QLabel()
        self.info.setWordWrap(True)
        self.info.setTextFormat(C.Qt.PlainText)
        self.info.setTextInteractionFlags(C.Qt.TextSelectableByMouse)
        box.addWidget(self.info)
        self.table=W.QTableWidget(0,4)
        self.table.setHorizontalHeaderLabels(["日期","时间","RF (Hz)","FWHM (Hz)"])
        self.table.horizontalHeader().setSectionResizeMode(W.QHeaderView.Stretch)
        self.table.verticalHeader().hide()
        self.table.setEditTriggers(W.QAbstractItemView.NoEditTriggers)
        box.addWidget(self.table)
        pager=W.QHBoxLayout()
        box.addLayout(pager)
        pager.addWidget(W.QLabel("最新在前  ·  历史频率和线宽保留原始数值"))
        pager.addStretch()
        pager.addWidget(W.QLabel("页码"))
        self.page=W.QSpinBox()
        pager.addWidget(self.page)
        self.page.valueChanged.connect(self.fill)
        self.mode.currentIndexChanged.connect(self.refresh)
        self.refresh()

    def refresh(self,*_,note=""):
        sim=self.mode.currentIndex()==1
        self.merge.setEnabled(not sim)
        path=self.folder/(history.DEMO if sim else history.NAME)
        try:
            self.rows=history.read(path)
            self.rows.sort(key=lambda r:r[0][0],reverse=True)
            self.info.setText(f"{note}共 {len(self.rows):,} 条   ·   {path}")
        except (OSError,ValueError) as exc:
            self.rows=[]
            self.info.setText(str(exc))
        with C.QSignalBlocker(self.page):
            self.page.setRange(1,max(1,(len(self.rows)+199)//200))
            self.page.setValue(1)
        self.fill()

    def fill(self,*_):
        start=(self.page.value()-1)*200
        rows=self.rows[start:start+200]
        self.table.setRowCount(len(rows))
        for i,(_,line) in enumerate(rows):
            for j,field in enumerate(line.split(",")):
                self.table.setItem(i,j,W.QTableWidgetItem(field))

    def import_files(self):
        files,_=W.QFileDialog.getOpenFileNames(self,"合并实机 CAVITY_LOCK_LOG.csv",str(self.folder),"CSV (*.csv)")
        if not files:return
        if self.window.worker is not None:
            self.info.setText("请等待正在进行的操作结束再合并日志。")
            return
        try:
            n=history.merge(self.folder,files)
            self.refresh(note=f"新增 {n:,} 条   ·   ")
        except (OSError,ValueError,RuntimeError) as exc:
            self.info.setText("合并失败 · "+str(exc))
