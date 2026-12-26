# SPCM Time Tagger 操作手册

## 快速开始 · 模拟采集

按 [README](../README.md) 安装，在空白工作目录执行 `python -m spcm_tagger`，确认 Device 为 Simulation。若保存过 Hardware 模式，再次启动可能自动连接设备。

![模拟模式的采集、数据和 Cav1 面板](images/acquire.png)

1. 左侧 Signal CH 选 1,2，Trigger CH 选 8。触发通道独占，不要同时用作信号输入。Gates / Loop 填 3，Loops 填 2。每个 Loop 包含 3 个触发门。
2. 选择一个新目录，Variable 填 1，勾选 Save。第一次选 CSV，关闭 Runlist Cav 与 Auto Calibration。点 Run，等待采集结束。
3. 检查 1.csv。两个信号通道、两轮、每轮三门应有 12 行数据，零光子通道仍保留记录。换变量名后再采集，避免同名冲突。
4. 从顶部 Photon Workbench 打开实时分析，选 Live 并启用刷新，开始下一次 Run。离线复核请等文件关闭。详见 [分析手册](https://github.com/ChoLit/PhotonWorkbench/blob/main/docs/USAGE.md)。

## 文件和实机注意事项

- 单个 Variable 对应一个 CSV 或 HDF5 文件。时间戳相对开门上升沿，单位 ps。HDF5 要求 complete=1，status=partial 表示仅包含已完成的门。
- 使用 Runlist 时每行一个唯一变量。开启 Runlist Cav 后，变量会作为光学频率偏移参与信源设置。切换 Hardware 前先核对触发门宽、通道电平、延迟、仪器地址和输出通道。请按设备手册核实输入范围。
- Cav1 的 AWG 数字滚轮会自动提交频率。Scan 不等待外部 Gate。Apply fit 和自动校准会改动信源。仅查看数据时保持 Simulation。
- 使用 Save defaults 保存设置。恢复离线时先关闭应用，在工作目录 config.ini 的 [choices] 将 mode 设为 0。请勿把本机配置提交到源码库。

## PyBSI 联动

在 PyBSI 端确认实验目录和每轮帧数。采集端选择 PyBSI 目标，核对运行中的实验。光子文件进入实验目录下的 photondata。每轮相机帧数和每轮光子门数独立设置。确认两端从同一轮开始，再按变量和轮号匹配。
