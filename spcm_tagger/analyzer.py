"""Offline SPCM data viewer. Does not connect to instruments."""
import sys
import math
from datetime import datetime
from pathlib import Path
from PySide6 import QtCore as C, QtWidgets as W
from PySide6.QtCore import Qt
import pyqtgraph as pg
import numpy as np

if __package__:
    from . import analysis as a
else:
    import analysis as a

COLORS = ["#56cbb3","#78adf0","#eda767","#bf92df","#dc8192","#a9c96f","#70c9e5","#e0c169"]


class Task(C.QThread):
    done = C.Signal(object)
    error = C.Signal(str)

    def __init__(self, fn):
        super().__init__()
        self.fn = fn

    def run(self):
        try:
            self.done.emit(self.fn())
        except Exception as exc:
            self.error.emit(str(exc))


class Chart(W.QFrame):
    def __init__(self, name, bottom, left):
        super().__init__()
        self.setObjectName("card")
        layout = W.QVBoxLayout(self)
        layout.setContentsMargins(12,7,10,6)
        self.title = title = W.QLabel(name)
        self.scale = 1.0
        self.unit = ""
        title.setObjectName("heading")
        layout.addWidget(title)
        self.plot = p = pg.PlotWidget(background="#0c131a")
        layout.addWidget(p)
        p.setMinimumSize(215,130)
        for side, label in (("bottom",bottom),("left",left)):
            axis = p.getAxis(side)
            axis.setLabel(label, color="#9bb1bf")
            axis.setPen("#42505d")
            axis.setTextPen("#99aaba")
            axis.enableAutoSIPrefix(False)
        p.showGrid(x=True,y=True,alpha=.18)
        self.legend = p.addLegend(offset=(-6,4),labelTextColor="#aac0ce",colCount=4,brush=pg.mkBrush(11,19,26,195))
        self.value = W.QLabel("移动鼠标读取数据   ·   滚轮缩放")
        self.value.setObjectName("hint")
        self.value.setSizePolicy(W.QSizePolicy.Ignored,W.QSizePolicy.Preferred)
        layout.addWidget(self.value)
        p.scene().sigMouseMoved.connect(self.hover)
        self.errors = {}
        self.series = {}
        self.names = None

    def clear(self):
        self.legend.clear()
        self.errors.clear()
        self.series.clear()
        self.names = None
        self.plot.clear()
        self.plot.getAxis("bottom").setTicks(None)
        self.plot.enableAutoRange()
        self.value.setText("移动鼠标读取数据   ·   滚轮缩放")

    def add(self,ch,x,y,kind,slot=0,slots=1):
        p = self.plot
        color = COLORS[ch-1]
        label = f"CH{ch}"
        if kind == "trace":
            p.plot(x,y,stepMode="center",pen=pg.mkPen(color,width=1.7),name=label)
        elif kind == "hist":
            width = .86 * self.scale / slots
            centers = np.array(x)+(slot-(slots-1)/2)*width
            bar = pg.BarGraphItem(x=centers,height=y,width=width*.92,pen=color,brush=pg.mkBrush(color+"90"))
            p.addItem(bar)
            self.legend.addItem(bar,label)
        else:
            p.plot(x,y,symbol="o",symbolSize=7,symbolBrush=color,symbolPen=None,
                   pen=pg.mkPen(color,width=1.7),connect="finite",name=label)
        self.series[ch]=(np.asarray(x),np.asarray(y),kind)

    def trend_line(self,ch,x,y,sem):
        x,y,sem = map(lambda arr: np.asarray(arr,dtype=float), (x,y,sem))
        self.errors[ch] = sem
        ok = np.isfinite(y) & np.isfinite(sem)
        if ok.any():
            step = np.min(np.diff(x)) if len(x)>1 else 1.
            self.plot.addItem(pg.ErrorBarItem(x=x[ok], y=y[ok], top=sem[ok], bottom=sem[ok],
                beam=step*.12, pen=pg.mkPen(COLORS[ch-1],width=1.6)))
        self.add(ch,x,y,"trend")

    def hover(self,pos):
        view = self.plot.getViewBox()
        if not self.series or not view.sceneBoundingRect().contains(pos):
            return
        v = view.mapSceneToView(pos).x()
        x,y,kind = next(iter(self.series.values()))
        if kind=="trace":
            i = min(len(y)-1,max(0,int(np.searchsorted(x,v,side="right"))-1))
            text = f"{x[i]:g}–{x[i+1]:g} μs"
        elif kind=="hist":
            i = max(0,round(v/self.scale))*self.scale
            text = f"{i:.7g} {self.unit or 'photons'}"
        else:
            i = int(np.argmin(abs(x-v)))
            text = f"Variable {self.names[i]}"
        for ch,(xx,yy,_) in self.series.items():
            if kind=="hist":
                k = np.searchsorted(xx,i)
                count = yy[k] if k<len(xx) and xx[k]==i else 0
                text += f"   CH{ch} {count}"
            else:
                val = f"{yy[i]:.5g}" if np.isfinite(yy[i]) else "—"
                text += f"   CH{ch} {val}"
                if ch in self.errors and np.isfinite(yy[i]):
                    err = self.errors[ch][i]
                    text += f" ± {err:.4g}" if np.isfinite(err) else " ± —"
        if self.unit and kind != "hist":
            text += f"  {self.unit}"
        self.value.setText(text)
        self.value.setToolTip(text)
        if kind == "trend":
            self.plot.setToolTip(text)


class Window(W.QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("SPCM   /   Photon analysis     ·     离线光子分析")
        self.resize(1390,830)
        self.data = {}
        self.masks = [{},{}]
        self.task = None
        self.folder = Path.cwd()
        root = W.QWidget()
        root.setObjectName("centralwidget")
        self.setCentralWidget(root)
        outer = W.QVBoxLayout(root)
        top = W.QHBoxLayout()
        outer.addLayout(top)
        brand = W.QLabel("SPCM    /    Photon analysis")
        brand.setObjectName("brand")
        top.addWidget(brand)
        top.addStretch()
        self.btn(top,"打开数据",self.open_files)
        self.btn(top,"批量打开文件夹",self.open_folder,"run")
        self.btn(top,"导入 Mask",self.import_mask)
        self.btn(top,"保存 Mask",self.write_mask)
        self.btn(top,"导出结果",self.write_results,"scan")
        middle = W.QHBoxLayout()
        outer.addLayout(middle,1)
        card = W.QFrame()
        card.setObjectName("card")
        card.setMinimumWidth(245)
        card.setMaximumWidth(310)
        side = W.QVBoxLayout(card)
        middle.addWidget(card,1)
        self.summary = W.QLabel("请选择数据文件")
        self.summary.setObjectName("heading")
        side.addWidget(self.summary)
        self.variables = W.QListWidget()
        self.variables.currentRowChanged.connect(self.choose)
        side.addWidget(self.variables,3)
        line = W.QHBoxLayout()
        side.addLayout(line)
        line.addWidget(W.QLabel("Time bin  /  μs"))
        self.bin = W.QDoubleSpinBox()
        self.bin.setDecimals(6)
        self.bin.setRange(.000001,1000000)
        self.bin.setSingleStep(.1)
        self.bin.setValue(1)
        self.bin.setKeyboardTracking(False)
        self.bin.valueChanged.connect(self.redraw)
        line.addWidget(self.bin)
        self.units = W.QComboBox()
        self.units.addItem("Count   /   光子数", "counts")
        for unit in a.RATE_UNITS:
            self.units.addItem(f"计数率   /   {unit}", unit)
        self.units.currentIndexChanged.connect(self.redraw)
        side.addWidget(self.units)
        duration = W.QHBoxLayout()
        side.addLayout(duration)
        duration.addWidget(W.QLabel("Gate 宽度 / μs"))
        self.gate = W.QDoubleSpinBox()
        self.gate.setDecimals(6)
        self.gate.setRange(0,1e9)
        self.gate.setSpecialValueText("未指定")
        self.gate.setToolTip("输入所有文件共用的固定门宽。未指定时只有时间曲线换算为计数率。")
        self.gate.setKeyboardTracking(False)
        self.estimate_ref = None
        self.gate.valueChanged.connect(self.manual_width)
        duration.addWidget(self.gate)
        self.note = W.QLabel()
        self.note.setWordWrap(True)
        self.note.setStyleSheet("color:#dfb17b;")
        side.addWidget(self.note)
        self.channel = W.QComboBox()
        self.channel.addItem("全部通道",None)
        self.channel.currentIndexChanged.connect(self.redraw)
        side.addWidget(self.channel)
        self.estimate_button = self.btn(side,"从当前平均 Trace 估宽",self.estimate_width)
        self.sem_by = W.QComboBox()
        self.sem_by.addItem("SEM  ·  按 Gate","gate")
        self.sem_by.addItem("SEM  ·  按 Loop 分组","loop")
        self.sem_by.setToolTip("同一轮 Gate 可能相关时选 Loop。少于两个样本不显示误差棒。")
        self.sem_by.currentIndexChanged.connect(self.redraw)
        side.addWidget(self.sem_by)
        self.scope = W.QComboBox()
        self.scope.addItems(["独立 Mask  ·  每个 Variable","全局 Mask  ·  所有 Variable"])
        self.scope.currentIndexChanged.connect(self.switch_mask)
        side.addWidget(self.scope)
        self.selection = W.QLabel("Loop mask")
        self.selection.setObjectName("heading")
        side.addWidget(self.selection)

        controls = W.QHBoxLayout()
        side.addLayout(controls)
        self.btn(controls,"全选",lambda:self.mark(True))
        self.btn(controls,"清空",lambda:self.mark(False))
        self.btn(controls,"反选",lambda:self.mark(None))
        self.loops = W.QListWidget()
        self.loops.itemChanged.connect(self.toggle)
        side.addWidget(self.loops,4)
        self.btn(side,"重置当前模式的全部 Mask",self.reset_mask)
        charts = W.QVBoxLayout()
        middle.addLayout(charts,4)
        self.detail = W.QLabel("选择 Variable 查看各通道统计")
        self.detail.setWordWrap(True)
        self.detail.setObjectName("heading")
        charts.addWidget(self.detail)
        self.trace = Chart("平均 Time Trace","相对 Gate 起点  /  μs","平均光子数 / Bin / Gate")
        grid = W.QGridLayout()
        charts.addLayout(grid,1)
        self.hist = Chart("Count 直方图","光子数 / Gate","Gate 数")
        self.trend = Chart("平均光子数  ± SEM","Variable","平均光子数 / Gate")
        self.rate_trend = Chart("平均计数率  ± SEM","Variable","平均计数率 / cps")
        for i,graph in enumerate((self.trace,self.hist,self.trend,self.rate_trend)):
            grid.addWidget(graph,i//2,i%2)
        self.rate_trend.plot.setXLink(self.trend.plot)
        self.status = W.QLabel("离线分析   ·   不连接硬件   ·   Mask 默认保留所有 Loop")
        self.status.setWordWrap(True)
        outer.addWidget(self.status)
        style = Path(__file__).with_name("workspace.qss").read_text(encoding="utf8")
        self.setStyleSheet(style+"""
        QWidget { font-family:'Microsoft YaHei UI';font-size:13px; }
        QFrame#card {background:#101820;border:1px solid #283947;border-radius:6px;}
        QLabel#brand {color:#89cfbf;font-size:18px;font-weight:600;padding:6px;}
        QLabel#heading {color:#a9c8d8;font-size:14px;font-weight:600;padding:3px;}
        QLabel#hint {color:#95b4c2;font-family:Consolas,'Microsoft YaHei UI';}
        QPushButton {padding:4px 9px;}
        QListWidget::item {padding:5px 3px;}
        QListWidget::indicator {width:12px;height:12px;border:1px solid #495d69;border-radius:3px;background:#101820;}
        QListWidget::indicator:checked {background:#5ab39d;border:1px solid #64cbb0;}
        QListWidget::item:selected {background:#214b4b;color:#bee9df;}
        """)

    def btn(self,layout,text,fn,name=""):
        b = W.QPushButton(text)
        b.setObjectName(name)
        b.clicked.connect(lambda:fn())
        layout.addWidget(b)
        return b

    def message(self,text):
        self.status.setText(str(text))

    def start(self,fn,callback):
        if self.task is not None:
            return
        self.message("处理中…")
        self.centralWidget().setEnabled(False)
        self.task = Task(fn)
        self.task.done.connect(callback)
        self.task.error.connect(self.message)
        self.task.finished.connect(self.finish)
        self.task.start()

    def finish(self):
        self.task.deleteLater()
        self.task = None
        self.centralWidget().setEnabled(True)

    def closeEvent(self,event):
        if self.task is not None:
            event.ignore()
            self.message("请等待本次处理完成")
        else:
            event.accept()

    def open_files(self):
        paths,_ = W.QFileDialog.getOpenFileNames(self,"打开一个或多个光子文件",str(self.folder),"Photon data (*.csv *.h5 *.hdf5)")
        if paths:
            self.start(lambda:a.load_files(paths),self.loaded)

    def open_folder(self):
        folder = W.QFileDialog.getExistingDirectory(self,"选择数据目录",str(self.folder))
        if folder:
            self.start(lambda:a.load_folder(folder),self.loaded)

    def loaded(self,data):
        self.variables.clear()
        self.estimate_ref = None
        self.gate.setValue(0)
        self.data = data
        with C.QSignalBlocker(self.channel):
            self.channel.clear()
            self.channel.addItem("全部通道",None)
            for ch in sorted({ch for d in data.values() for ch in d.channels}):
                self.channel.addItem(f"仅显示 CH{ch}",ch)
        self.folder = next(iter(data.values())).path.parent
        self.masks = [dict.fromkeys(a.all_keys(data),True), a.global_mask(data,lambda l:True)]
        self.summary.setText(f"Variable   /   {len(data)} 个文件")
        for v,d in data.items():
            item = W.QListWidgetItem(v)
            item.setToolTip(str(d.path))
            item.setData(Qt.UserRole,v)
            self.variables.addItem(item)
        self.variables.setCurrentRow(0)
        self.reset_labels()
        self.notice()

    def notice(self):
        issues = [f"{v} · {', '.join(d.warnings)}" for v,d in self.data.items() if d.warnings]
        self.message(("请检查数据，按实际记录统计   " + "；".join(issues[:3])) if issues else
                     f"{self.folder}    ·    优先使用 duration_ps，零光子 Gate 纳入分母")

    def current(self):
        item = self.variables.currentItem()
        return self.data[item.data(Qt.UserRole)] if item else None

    def reset_labels(self):
        for i,(v,d) in enumerate(self.data.items()):
            self.variables.item(i).setText(f"{v}     ·     {len(a.selected(d,self.mask))}/{len(d.loops)} loops")

    @property
    def mask(self):
        return self.masks[self.scope.currentIndex()]

    def switch_mask(self,*_):
        self.reset_labels()
        self.choose()

    def mask_keys(self,d):
        return sorted(self.mask) if self.scope.currentIndex() else [(d.variable,l) for l in d.loops]

    def choose(self,*_):
        d = self.current()
        if d is None:
            return
        with C.QSignalBlocker(self.loops):
            self.loops.clear()
            for key in self.mask_keys(d):
                loop = key if isinstance(key,int) else key[1]
                item = W.QListWidgetItem(f"Loop  {loop}")
                item.setData(Qt.UserRole,loop)
                item.setCheckState(Qt.Checked if self.mask[key] else Qt.Unchecked)
                self.loops.addItem(item)
        self.redraw()

    def toggle(self,item):
        loop = item.data(Qt.UserRole)
        key = loop if self.scope.currentIndex() else (self.current().variable,loop)
        self.mask[key] = item.checkState()==Qt.Checked
        self.reset_labels()
        self.redraw()

    def mark(self,value):
        d = self.current()
        if d is not None:
            for key in self.mask_keys(d):
                self.mask[key] = not self.mask[key] if value is None else value
            self.switch_mask()

    def reset_mask(self):
        self.masks[self.scope.currentIndex()] = dict.fromkeys(self.mask,True)
        self.switch_mask()

    def manual_width(self):
        self.estimate_ref = None
        self.redraw()

    def estimate_width(self):
        d = self.current()
        if d is None:
            return self.message("请先选择参考文件")
        try:
            us, ch = a.estimate_width(d,channel=self.channel.currentData(),mask=self.mask)
        except ValueError as exc:
            self.message(str(exc)+"。原设置未变。")
            return
        self.estimate_ref = f"Trace {d.variable} / CH{ch}"
        with C.QSignalBlocker(self.gate):
            self.gate.setValue(us)
        if self.units.currentIndex()==0:
            self.units.setCurrentIndex(1)
        else:
            self.redraw()
        self.message(f"按 {self.estimate_ref} 下降沿估宽 ≈ {us:.5g} μs，应用于全部变量。该值非实测 TTL 宽度；更改 Mask 后可重新估宽。")

    def redraw(self,*_):
        d = self.current()
        if d is None:
            return
        for graph in (self.trace,self.hist,self.trend,self.rate_trend):
            graph.clear()
        keys = self.mask_keys(d)
        self.selection.setText(f"保留 Loop   ·   {sum(self.mask[k] for k in keys)} / {len(keys)}")
        unit = self.units.currentData()
        gate = self.gate.value() or None
        rate = unit != "counts"
        whole = rate and (gate is not None or d.measured)
        self.gate.setEnabled(not d.measured)
        self.estimate_button.setEnabled(not d.measured)
        self.note.setText(f"≈ {gate:.5g} μs · {self.estimate_ref} 估计，全部变量共用" if self.estimate_ref else
                          "未填门宽，仅 Time Trace 换算计数率。" if rate and not whole else
                          "假设全部文件的 Gate 等宽。" if gate else "")
        if d.measured:
            widths = np.concatenate([c.durations_ps for c in d.channels.values()])
            self.note.setText(f"使用实测门宽 {widths.min()/1e6:.6g}–{widths.max()/1e6:.6g} μs")
        self.trace.unit = unit if rate else ""
        rate_unit = unit if rate else "cps"
        self.hist.unit = unit if whole else ""
        self.rate_trend.unit = rate_unit
        self.trend.unit = "counts/Gate"
        self.hist.title.setText(("估算计数率直方图" if self.estimate_ref and not d.measured else "计数率直方图") if whole else "Count 直方图")
        sem_by = self.sem_by.currentData()
        suffix = f"  ± SEM  ·  {sem_by.title()}"
        self.trend.title.setText("平均光子数"+suffix)
        self.rate_trend.title.setText(("估算平均计数率" if self.estimate_ref else "平均计数率")+suffix)
        self.trace.plot.setLabel("left",f"计数率 / {unit}" if rate else "平均光子数 / Bin / Gate")
        self.hist.plot.setLabel("bottom",f"计数率 / {unit}" if whole else "光子数 / Gate")
        self.rate_trend.plot.setLabel("left",f"平均计数率 / {rate_unit}")
        try:
            fixed_width = None if self.estimate_ref else gate
            if fixed_width:
                for item in self.data.values():
                    a.edges_for(item,self.bin.value(),gate)
            stats = a.analyze(d,bin_us=self.bin.value(),mask=self.mask,gate_us=fixed_width)
        except ValueError as exc:
            self.detail.setText(str(exc))
            return
        only = self.channel.currentData()
        if only is not None:
            stats = {ch:s for ch,s in stats.items() if ch == only}
        display_unit = unit if whole else "counts"
        values = a.trends(self.data,self.mask,unit=rate_unit,gate_us=gate,sem_by=sem_by)
        scale, histograms = a.distribution(stats,display_unit,gate)
        self.hist.scale = scale
        parts = []
        for slot,(ch,s) in enumerate(stats.items()):
            if not s.n_gates:
                continue
            self.trace.add(ch,s.edges_us,a.trace_values(s,unit),"trace")
            self.hist.add(ch,np.array(list(histograms[ch]))*scale,list(histograms[ch].values()),"hist",slot,len(stats))
            point = values[d.variable][ch]
            rate_text = f"{point.rate:.5g} {rate_unit}" if np.isfinite(point.rate) else "待填门宽"
            parts.append(f"CH{ch}   {point.count:.5g} / Gate   ·   {rate_text}")
        if parts:
            max_count = max((max(h,default=0) for h in histograms.values()),default=0)
            if max_count <= (6 if whole else 20):
                self.hist.plot.getAxis("bottom").setTicks([[(k*scale,f"{k*scale:.4g}") for k in range(max_count+1)]])
        self.detail.setText(f"Variable  {d.variable}     |     "+("      ".join(parts) if parts else ("没有保留的 Gate" if stats else "该文件没有此通道")))
        names = list(values)
        self.trend.names = self.rate_trend.names = names
        try:
            x = [float(v) for v in names]
            if not all(map(math.isfinite,x)) or len(set(x)) != len(x):
                raise ValueError
        except ValueError:
            x = list(range(len(names)))
            skip = max(1,math.ceil(len(x)/10))
            for plot in (self.trend,self.rate_trend):
                plot.plot.getAxis("bottom").setTicks([list(zip(x,names))[::skip]])
        for ch in sorted({c for row in values.values() for c in row}):
            if only is not None and only != ch:
                continue
            for graph,attr in ((self.trend,"count"),(self.rate_trend,"rate")):
                y = [getattr(row.get(ch),attr,np.nan) for row in values.values()]
                errors = [getattr(row.get(ch),attr+"_sem",np.nan) for row in values.values()]
                if any(map(math.isfinite,y)):
                    graph.trend_line(ch,x,y,errors)
        if not self.rate_trend.series:
            self.rate_trend.value.setText("请填写门宽或从参考 Trace 估宽" if self.trend.series else "暂无有效数据")

    def import_mask(self):
        if not self.data:
            return self.message("请先打开数据")
        path,_ = W.QFileDialog.getOpenFileName(self,"导入 Mask",str(self.folder),"CSV (*.csv)")
        if path:
            try:
                mask = a.load_mask(path,self.data)
                index = int(a.is_global(mask))
                self.masks[index] = mask
                with C.QSignalBlocker(self.scope):
                    self.scope.setCurrentIndex(index)
                self.switch_mask()
                self.message(f"已导入 {path}   ·   保留 {sum(self.mask.values())}/{len(self.mask)} 个 Loop")
            except (OSError,ValueError) as exc:
                self.message(exc)

    def write_mask(self):
        if not self.data:
            return self.message("请先打开数据")
        path,_ = W.QFileDialog.getSaveFileName(self,"另存为新 Mask",str(self.folder/"mask.csv"),"CSV (*.csv)")
        if path:
            try:
                a.save_mask(path,self.data,self.mask)
                self.message(f"已保存 {path}")
            except (OSError,ValueError) as exc:
                self.message(exc)

    def write_results(self):
        if not self.data:
            return self.message("请先打开数据")
        parent = W.QFileDialog.getExistingDirectory(self,"选择导出位置，将创建独立结果目录",str(self.folder))
        if parent:
            folder = Path(parent)/datetime.now().strftime("analysis_%Y%m%d_%H%M%S_%f")
            width = self.bin.value()
            unit, gate = self.units.currentData(), self.gate.value() or None
            sem_by = self.sem_by.currentData()
            ref = self.estimate_ref
            self.start(lambda:a.export(folder,self.data,bin_us=width,mask=self.mask,unit=unit,gate_us=gate,estimate_ref=ref,sem_by=sem_by),
                       lambda path:self.message(f"已导出全部变量的结果和 Mask   ·   {path}"))


def main():
    app = W.QApplication(sys.argv)
    w = Window()
    if "--self-test" in sys.argv:
        from tempfile import TemporaryDirectory
        with TemporaryDirectory() as temp:
            p = Path(temp)
            for v in ("-1","2"):
                (p/(v+".csv")).write_text(",".join(a.HEADER)+f"\n{v},1,1,1,0,\n{v},2,1,1,2,0 1000000\n")
            w.loaded(a.load_folder(p))
            assert w.trend.series[1][1].tolist() == [1,1]
            w.loops.item(0).setCheckState(Qt.Unchecked)
            assert w.trend.series[1][1].tolist() == [2,1]
            assert np.isnan(w.trend.errors[1][0]) and w.trend.errors[1][1]==1
            w.scope.setCurrentIndex(1)
            w.loops.item(1).setCheckState(Qt.Unchecked)
            assert w.trend.series[1][1].tolist()==[0,0]
            w.scope.setCurrentIndex(0)
            assert w.trend.series[1][1].tolist()==[2,1]
            w.sem_by.setCurrentIndex(1)
            w.units.setCurrentIndex(1)
            assert np.allclose(w.trace.series[1][1], [1e6,1e6])
            assert w.trend.series[1][1].tolist() == [2,1]
            w.gate.setValue(2.5)
            assert np.allclose(w.rate_trend.series[1][1], [800000,400000])
            assert np.allclose(w.hist.series[1][0], [800000])
            w.units.setCurrentIndex(2)
            assert np.allclose(w.rate_trend.series[1][1], [800,400])
            assert np.isclose(w.rate_trend.errors[1][1],400)
            w.units.setCurrentIndex(0)
            assert w.trend.series[1][1].tolist() == [2,1]
            a.export(p/"results",w.data,mask=w.mask)
            assert not w.grab().isNull()
            (p/"new.csv").write_text(",".join(a.WIDTH_HEADER)+"\n3,1,1,1,1,1000000,0\n3,2,1,1,0,3000000,\n")
            w.loaded(a.load_folder(p))
            w.variables.setCurrentRow(2)
            w.units.setCurrentIndex(1)
            assert np.allclose(w.trace.series[1][1],[500000,0,0])
            assert w.rate_trend.series[1][1][-1]==250000
            assert not w.gate.isEnabled()
            w.close()
            return 0
    w.resize(w.size().boundedTo(w.screen().availableGeometry().size()-C.QSize(20,50)))
    w.show()
    if "--browse" in sys.argv:
        w.folder = Path(sys.argv[sys.argv.index("--browse")+1])
        w.message("请打开已完成的 CSV / HDF5 或文件夹 · 不会自动读取正在采集的文件")
    elif len(sys.argv)>1:
        p = Path(sys.argv[1])
        w.start(lambda:a.load_folder(p) if p.is_dir() else a.load_files(sys.argv[1:]),w.loaded)
    return app.exec()


if __name__ == "__main__":
    sys.exit(main())
