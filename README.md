# SPCM Time Tagger 20

**[中文使用说明 · 快速开始与界面图解](docs/USAGE.md)**

门控多通道光子采集、模拟、PyBSI 联动与 Cav1 扫描。硬件使用另需 Swabian Instruments 官方驱动和 Python SDK。

## 源码安装

将 [SPCM-TimeTagger](https://github.com/ChoLit/SPCM-TimeTagger) 与 [PhotonWorkbench](https://github.com/ChoLit/PhotonWorkbench) 克隆到同一父目录。使用独立 Python 3.13 环境，在父目录运行以下命令。两个仓库采用可编辑安装，修改源码后重启即可生效。

```powershell
python -m pip install -e "./SPCM-TimeTagger[gui]" -e "./PhotonWorkbench"
python -m spcm_tagger --self-test
```

建议从仓库外独立的空白工作目录启动，避免加载旧 config.ini。采集端和分析端配套版本均为 1.7.3。使用 PySide6，请与 PyQt6 程序分开安装。

启动采集界面用 `python -m spcm_tagger`。仅需采集时可以只安装本仓库的 gui 依赖，联合自检与 Photon Workbench 入口需安装两个包。

© Hao Lab @ GSCAEP。第三方组件权利归原作者所有。
