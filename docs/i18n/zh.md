<div align="center" dir="ltr">

[Русский](../../README.md) · [English](./en.md) · [Deutsch](./de.md) · [Español](./es.md) · [Français](./fr.md) · [Português](./pt.md) · **简体中文** · [हिन्दी](./hi.md) · [العربية](./ar.md) · [বাংলা](./bn.md) · [اردو](./ur.md)

# CadStudio

适用于 Windows x64 版 AutoCAD 的图纸排版与通风设计工具

### [下载 Windows 版 CadStudio](https://github.com/bit-mp3/CadStudio/releases/latest/download/CadStudio-Setup-x64.exe)

[命令手册](./commands-zh.md) · [发行版本](https://github.com/bit-mp3/CadStudio/releases)

</div>

![标题栏编辑器中选中的单元格和签字人员列表](../images/zh/stamp.png)

如果要在二十张图纸上更改审核人的姓名，请打开<strong>标题栏</strong>，展开<strong>图纸</strong>并勾选目标图纸。在预览中修改姓名，再点击<strong>应用到图纸</strong>。<strong>确认前请核对整行内容。</strong> 空白字段会清除原有值。 [选择批量更新的字段 (俄语)](../commands.md#как-обновить-несколько-штампов)

## 界面语言

从 CadStudio 1.6 开始，首次启动时可从 11 种语言中选择界面语言。以后可在选项板搜索框旁切换。重新启动 AutoCAD 后，原生选项板标题将使用新语言。

工作时可点击地球图标切换语言。设置按 Windows 用户保存在本机，离线也能使用。支持按译名、俄文原名或 AutoCAD 命令代码搜索。切换语言不会改动 DWG 中的标题栏内容、图层名称或图块名称。

安装程序提供俄语、英语、德语、西班牙语、法语、巴西葡萄牙语和阿拉伯语。AutoCAD 功能区（CUIX）和 AutoLISP 提示仍为俄语，部分消息可能以英语或俄语显示。

## 制图标准和图纸语言

在<strong>图框</strong>或<strong>标题栏</strong>中，可以分别选择<strong>制图标准</strong>和<strong>图纸语言</strong>。例如，可以使用基于 GB/T 的图框和标题栏，同时用英文标注。预览和 DWG 中的“设计”“校核”等预设标签会使用所选语言。姓名和自行输入的项目文字保持原样。

新建空白草稿时，默认模板取决于界面语言。中文界面使用基于 GB/T 的模板，俄文界面使用 SPDS 模板，其他语言使用国际 ISO 模板。巴西和美国有各自的纸张设置，多个国家共用 ISO 模板。出图前请按项目要求核对模板。[标准及来源（俄文）](../drawing-standards.md)

在 AutoCAD 2021 及更高版本中，内置 AutoLISP 表格的多语言表头需要 Unicode 模式（`LISPSYS` 为 `1` 或 `2`）。

## 兼容性

同一个安装程序适用于 Windows 10 或 11 x64 上的完整版 AutoCAD。请先确认所用的 AutoCAD 版本能在当前 Windows 系统上运行。

| AutoCAD | 如何打开 CadStudio |
| --- | --- |
| 2015-2027 | 安装程序会为每个版本复制相应的库文件。打开 DWG，在功能区中选择<strong>Чертежи</strong>选项卡。 |
| 2012-2014 | AutoLISP 会在图形上方打开编辑器。如果看不到选项卡，请手动加载`Start.lsp`。 |
| 2010-2011 | 手动加载`Start.lsp`以启用选项板和功能区。 |
| 2007-2009 | 手动加载后可使用选项板和命令。这些版本没有<strong>Чертежи</strong>选项卡。 |

在 AutoCAD 2027 中已测试程序连接，并在 Core Console 中运行过命令。对于 2007-2026 版，仅验证了文件选择和组件，未实际启动 AutoCAD。完整安装流程以及 AutoCAD 内的窗口操作仍待验证。 [各版本测试结果 (俄语)](../build.md#проверки)

AutoCAD 2007-2024 需要 .NET Framework 4.8。要在 AutoCAD 2007-2020 中显示俄文，Windows 系统代码页需为 Windows-1251。

不支持 AutoCAD LT、macOS、网页版、32 位 Windows 和 2007 年之前的 AutoCAD。 [Autodesk 接口对比](https://help.autodesk.com/cloudhelp/2025/ENU/AutoCAD-LT-Customization/files/GUID-E6429154-36DF-4D84-8ABC-9FCA15B66158.htm)

## 安装

1. 保存图形，关闭 AutoCAD，下载 [CadStudio-Setup-x64.exe](https://github.com/bit-mp3/CadStudio/releases/latest/download/CadStudio-Setup-x64.exe)。安装文件没有数字签名，请在运行前核对已发布的 [SHA-256](https://github.com/bit-mp3/CadStudio/releases/latest/download/SHA256.txt) 校验值。
2. 运行 EXE，点击安装。需要管理员权限和 [WebView2](https://developer.microsoft.com/microsoft-edge/webview2/)。安装包已包含 Python。使用 CadStudio 无需注册账号或订阅。
3. 首次启动时仅运行一个 AutoCAD 实例，打开 DWG 副本。如果选项板未显示，请输入 `CADSTUDIOPALETTE`。

### 手动加载

输入 `APPLOAD`，在文件选择对话框中粘贴以下路径，然后点击加载。

```text
%ProgramFiles%\Autodesk\ApplicationPlugins\CadStudio.bundle\Contents\legacy\Start.lsp
```

也可以从 Windows 开始菜单中的 CadStudio 打开该文件夹。加载器适用于 2007-2020 版。如果切换 DWG 后提示命令未知，请在该图形中重新加载。无需修改全局安全设置。

## 制作第一张图纸

<img src="../images/zh/palette.png" align="right" width="270" alt="带命令搜索框的选项板">

在<strong>图纸设置</strong>中打开<strong>图框</strong>，选择纸张尺寸和方向。如果只需要图框，请不要勾选<strong>同时插入图框和标题栏</strong>。

勾选后可以直接填写项目名称、设计阶段和图号。创建下一张图纸时，启用沿用数据和自动编号，这样只需更改图名。

在<strong>标题栏</strong>中点击预览单元格，可以修改职务、调整行顺序并保存常用签字人员组合。

输入部分命令名称即可搜索，例如<strong>编号</strong>。如果 AutoCAD 正在等待指定点或选择对象，请先完成当前操作，或点击<strong>取消命令</strong>。

<br clear="right">

[设置图纸 (俄语)](../commands.md#лист-с-рамкой) · [标题栏编辑器 (俄语)](../commands.md#редактор-штампа)

| 图框 | 图纸目录 |
| --- | --- |
| ![纸张尺寸、方向与边距](../images/zh/frame.png) | ![核对图名与图号](../images/zh/book.png) |

## 通风与房间面积

先用已知尺寸核对比例。模型中的一个单位应等于一毫米。在<strong>房间面积</strong>中选择房间内轮廓、墙体轴线或两组轮廓。比较净面积和按墙体轴线计算的面积，再在平面图上放置标注。

也可以从<strong>住宅换气</strong>中直接打开测量工具。填入各户数据，将明细表保存为 CSV，再把风量传入<strong>风管选型</strong>。

用开放多段线或直线段绘制风管中心线。选中轴线，打开<strong>沿轴线布管</strong>，点击<strong>读取轴线</strong>。核对截面，设置各个风口后点击<strong>绘制</strong>。

### 在同一条风管上使用不同的风口符号

将样式设为<strong>详细</strong>，打开<strong>出口</strong>，点击预览图中的编号。每个风口均可从五种符号中选择一种，也可使用当前 DWG 中的图块。可分别调整旋转角度和比例，编号只在预览中显示。

| 节点 | 出口 |
| --- | --- |
| ![五种通风符号](../images/zh/nodes.png) | ![为第三个风口指定当前图形中的图块](../images/zh/outlets.png) |

如果图块保存在单独的文件中，打开<strong>节点</strong>并选择<strong>DWG 文件</strong>。 [使用三个不同图块的示例 (俄语)](../../sheet-studio/Вентиляция.md#как-поставить-разные-блоки-на-одной-трассе)

### 检查管线

打开<strong>管线检查</strong>。对于 CadStudio 已绘制的风管，选择<strong>已绘风管</strong>并点击<strong>检查</strong>。对于管道，请在模型空间中选中中心线，再选择<strong>所选轴线</strong>。供水管和回水管应分别放在不同图层。

列表显示间隙、重叠段和标高不同的接头。指定墙体图层后，还可查看平面图中的穿墙位置。选择一行并点击<strong>在图中查看</strong>可放大该处。点击<strong>上一视图</strong>返回之前的视图。

![结果列表中选中的 12 毫米间隙](../images/zh/check.png)

检查不会修改几何图形。穿墙处的标高和预留洞口需要自行核对。编辑后请重新检查。 [检查范围与限制 (俄语)](../../sheet-studio/Вентиляция.md#проверка-трасс)

### 测量与选型

| 房间面积 | 住宅换气 | 沿轴线布管 |
| --- | --- | --- |
| ![同一房间的两组测量轮廓](../images/zh/area.png) | ![各户风量明细表](../images/zh/air.png) | ![风管路径参数](../images/zh/route.png) |

根据风量和风速得出的截面仅用于初步选型。还需单独核算压力损失、噪声和项目要求。通风系统自动轴测图功能目前已停用。

[用多段线生成风管 (俄语)](../commands.md#от-полилинии-до-воздуховода) · [通风指南 (俄语)](../../sheet-studio/Вентиляция.md)

## 工具概览

功能区共有 73 个条目，包括打开选项板的按钮。通过选项板搜索还可找到 7 个通风和测量工具。 [命令手册](./commands-zh.md)

- **注释与排版**。带编号复制、标注尺寸、对齐文字，以及创建图框、标题栏、表格和明细表。
- **编辑与实用工具**。编辑多段线、替换图块、批量变换对象，并管理图层、布局和绘图顺序。
- **计算、构件与图纸**。汇总长度和面积、计算钢筋与网片、管理构件编号与材料表、添加轴线、标高、引线和视口，以及打印 PDF。

[个人构件库 (俄语)](../../sheet-studio/catalog/README.md)

## 更新与卸载

### 更新中心

1.8.1 版会根据窗口大小调整布局，并在风管截面预览中标注尺寸。新建文字会根据图纸设置和文字种类选用 Windows 中已安装的字体。安装包不含字体。中文优先使用仿宋，其次使用黑体。

升级至 **CadStudio 1.8.1** 需要完整安装包。使用 1.7.0 时，可从 Windows 通知区域打开更新中心。更早版本的用户请通过页首链接下载完整安装包。在 AutoCAD 中启动编辑器后，Windows 通知区域会显示 CadStudio 图标。退出 AutoCAD 后，图标仍会保留。也可以通过 **开始 > CadStudio > CadStudio 更新中心** 打开更新中心。

1. CadStudio 每天向 GitHub 查询一次更新，不会发送图纸数据。可以关闭“**每天检查一次**”，随时点击“**检查更新**”手动查询。
2. 选择“**图纸和标题栏**”、“**通风**”、“**房间面积**”或“**语言**”，点击“**下载**”保存所选组件的安装包。下载后即可离线安装。如果共用组件有变动，请使用完整安装包。
3. 保存图纸并关闭 AutoCAD。点击“**安装**”，在 Windows 提示时授予管理员权限，然后确认安装。

CadStudio 会验证更新清单的 RSA 签名和每个安装包的 SHA-256 校验值。EXE 文件没有 Authenticode 签名。

### 旧版本、设置与卸载

从 `1.1.2` 更新时，安装程序可能会询问是否将原文件夹移到备份位置。确认后继续。如果发现两个副本，请把多余的副本移到 `ApplicationPlugins` 文件夹之外。

设置和草稿保存在 `%LOCALAPPDATA%\SheetStudio`。编辑器使用本地端口 8766。如果另一个实例占用该端口，请先在该实例中保存工作，然后将其关闭。

关闭 AutoCAD，从 Windows 已安装的应用中卸载 CadStudio。如果曾手动加载功能区，可通过 `CUIUNLOAD` 卸载相应菜单。

## 获取帮助

[从源代码构建 (俄语)](../build.md) · [报告问题](https://github.com/bit-mp3/CadStudio/issues/new)

请注明 AutoCAD 版本、更新编号和出现问题的具体步骤。提交示例前请移除实际工程图纸和个人信息。
