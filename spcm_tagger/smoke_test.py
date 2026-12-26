"""Offline packaged-app test. Never opens an instrument or loads user defaults."""
import csv
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Event

import numpy as np
from . import preferences
from .cavity import fit_profile, source_hz
from .experiment import acquire


def check(window_type, app, check_sdk=False):
    import pyvisa
    import pyvisa_py
    if check_sdk:
        from .tagger import load_sdk
        assert callable(load_sdk().createTimeTagger)
    with TemporaryDirectory() as tmp:
        folder = Path(tmp)
        preferences.SETTINGS_PATH = folder / "config.ini"
        from configparser import ConfigParser
        from .app_paths import RESOURCES
        config = ConfigParser(interpolation=None)
        config.read(RESOURCES / "config.ini", encoding="utf-8-sig")
        for section in list(config.sections()):
            if section != "cav1":
                config.remove_section(section)
        with preferences.SETTINGS_PATH.open("w", encoding="utf-8") as f:
            config.write(f)
        window = window_type()
        u = window.ui
        assert u.mode.currentIndex() == 0
        from .pybsi import wait_for_run
        camera = folder / "camera"
        (camera / "images").mkdir(parents=True)
        (camera / "experiment.json").write_text('{"status":"running","cycle":3}', encoding="utf8")
        assert u.destination.currentIndex() == 0
        u.destination.setCurrentIndex(3)
        u.cameraBase.setText(str(camera))
        u.saveData.setChecked(True)
        assert window.config("run").pybsi == str(camera)
        assert wait_for_run(camera, Event()) == (camera.resolve() / "photondata", 3)
        u.destination.setCurrentIndex(0)
        from .analysis import load_files
        u.fileFormat.setCurrentIndex(1)
        u.runVariable.setText("h5test")
        u.repeat.setText("2")
        u.loops.setText("1")
        hcfg = window.config("run")
        acquire(hcfg, Event(), folder, lambda *_: None)
        assert load_files([folder/"h5test.h5"])["h5test"].measured
        u.fileFormat.setCurrentIndex(0)
        u.signalsEdit.setText("2,1,3")
        u.repeat.setText("3")
        u.loops.setText("2")
        u.folder.setText(tmp)
        u.runVariable.setText("selftest")
        window.save_preferences()
        assert preferences.SETTINGS_PATH.is_file(), u.status.text()
        cfg = window.config("run")
        assert cfg.sim
        window.prepare_traces(cfg.signals)
        acquire(cfg, Event(), folder, lambda k, d: window.receive(k, d) if k == "gate" else None)
        with (folder / "selftest.csv").open(newline="") as f:
            records = list(csv.DictReader(f))
            assert len(records) == 18 and all(int(r["duration_ps"]) > 0 for r in records)
            assert [int(r["channel"]) for r in records] == [2, 1, 3] * 6
        assert u.gateTimeout.text() == "0"
        cfg.gate_timeout_s = 0.001
        try:
            acquire(cfg, Event(), None, lambda *_: None)
        except TimeoutError:
            pass
        else:
            raise AssertionError("Gate timeout was not enforced")
        assert window.displayed == [2, 1, 3]
        np.random.seed(123)
        scan = window.config("scan")
        assert scan.sim
        scan.settle = 0
        window.prepare_scan(scan)
        from .cavity import connect
        from .tagger import TimeTaggerDevice
        from .experiment import sweep
        with TimeTaggerDevice(scan, Event()) as device, connect(scan) as source:
            sweep(device, source, scan.center,
                  lambda k, d: window.receive(k, d) if k == "point" else None)
        window.show_fit(fit_profile(window.points, False))
        assert source_hz(-160000000, -2, 1) == 80000000
        app.processEvents()
        assert not window.grab().isNull()
        desk = window.workspace
        from . import lock_history
        from .history_view import History
        old=folder/"old.csv"
        old.write_bytes(b"2024/1/1,1:02:03,70000000,123.456\r\n")
        assert lock_history.merge(folder,[old])==1
        assert lock_history.merge(folder,[old])==0
        history=History(window,folder)
        assert history.table.item(0,3).text()=="123.456"
        history.close()
        assert desk.dark and desk.cavity.isChecked()
        desk.theme.click()
        desk.cavity.click()
        window.notify("test error", True)
        assert desk.toggle.isChecked() and "test error" in desk.log.toPlainText()
        assert desk.right.isHidden()
        window.close()
        other = window_type()
        assert not other.workspace.dark and not other.workspace.cavity.isChecked()
        assert other.displayed == [2, 1, 3]
        for order in ((3,), (7, 2, 1, 4, 5, 6, 3), (2, 1)):
            other.ui.signalsEdit.setText(",".join(map(str, order)))
            other.refresh_channels()
            assert not other.workspace.dark and not other.workspace.cavity.isChecked()
            assert other.displayed == list(order)
            assert sum(not r.isHidden() for r in other.ui.channelRows) == len(order)
            for i, ch in enumerate(order):
                assert other.headers[i][0].text() == f"CH{ch} · Time Trace"
        from photon_workbench.live import PhotonWorkbench
        from .atom import Preview
        from PySide6.QtCore import Qt
        from time import monotonic, sleep
        preview=Preview(cfg)
        preview.enabled=True
        for l in (1,2):
            for g in (1,2,3):
                preview.receive(1,"selftest",l,g,0,1000000,{1:[1]*l,2:[],3:[1]})
        work=PhotonWorkbench(other)
        work.setAttribute(Qt.WA_DontShowOnScreen)
        work.spec.setText("A:1-2; B:3")
        work.rule.setText("F1=[0,2]")
        work.path.setText(tmp)
        (folder/"occupancy.csv").write_text("local_index,var_index,var_value,ID0,ID1,ID2\n1,0,selftest,1,0,1\n2,0,selftest,0,0,0\n")
        work.bind(preview)
        work.show()
        until=monotonic()+8
        while not work.records and monotonic()<until:
            app.processEvents()
            sleep(.01)
        assert len(work.records)==6, work.status.text()
        assert work.records[0][3]==1
        work.tabs.setCurrentIndex(2)
        assert work.audit.rowCount()==2
        work.tabs.setCurrentIndex(3)
        until=monotonic()+8
        while work.job is not None and monotonic()<until:
            app.processEvents()
            sleep(.01)
        assert work.correlations["A"].gates==2,work.ginfo.text()
        assert work.ca.currentData()!=work.cb.currentData()
        assert work.correlations["A"].pairs.sum()==0
        assert not work.dark
        work.apply_theme(True)
        assert work.dark and work.correlations["B"].gates==1
        assert len(work.channels.selected())==3
        work.channels.entries[2][0].click()
        work.tabs.setCurrentIndex(4)
        work.split_mode.setCurrentIndex(1)
        assert len(work.detail_pages[0].panels)>=2
        work.tabs.setCurrentIndex(7)
        assert "selftest" in work.math_page.result
        work.tabs.setCurrentWidget(work.scan)
        work.scan.kind.setCurrentIndex(1)
        assert work.scan.matrix.shape==(1,2)
        for ch,mean in ((2,0),(1,1)):
            work.scan.ch.setCurrentIndex(work.scan.ch.findData(ch))
            assert work.scan.matrix.mean()==mean
        work.scan.kind.setCurrentIndex(2)
        assert len(work.scan.lines)==1
        work.scan.selection=(("A","B"),(1,2),(1,2))
        work.scan.mode.setCurrentIndex(2)
        assert len(work.scan.active)==4
        assert len(work.scan.pairs())==2
        for panel in work.scan.active:
            assert panel.water.lines
            panel.water.grab()
        work.scan.kind.setCurrentIndex(0)
        assert len(work.scan.active[0].series)==4
        work.scan.kind.setCurrentIndex(2)
        work.scan.mode.setCurrentIndex(3)
        assert work.scan.active[0].heat.shape==(1,1)
        work.scan.kind.setCurrentIndex(6)
        assert work.scan.matrix.tolist()==[[1,0,1]]
        from photon_workbench.experiment_view import Manager
        from photon_workbench.cross import Experiment
        from dataclasses import replace
        bench=Manager(work)
        work.manager=bench
        bench.setAttribute(Qt.WA_DontShowOnScreen)
        f=folder/"compare.csv"
        f.write_text("Variable,loop,gate,channel,total count,duration_ps,timestamp\n0,1,1,1,0,100,\n0,2,1,1,2,100,1 2\n")
        a=Experiment("A",str(f),repeat=1)
        bench.items=[a,replace(a,name="B")]
        bench.rebuild()
        bench.show()
        bench.kind.setCurrentIndex(5)
        until=monotonic()+8
        while bench.job is not None and monotonic()<until:
            app.processEvents()
            sleep(.01)
        bench.op.setCurrentIndex(1)
        assert bench.export_rows and bench.export_rows[0][1:3]==[0,0],bench.status.text()
        bench.save(folder/"check.photon")
        bench.close()
        work.close()
        other.close()



