<div align="center" dir="ltr">

[Русский](../../README.md) · [English](./en.md) · [Deutsch](./de.md) · [Español](./es.md) · [Français](./fr.md) · [Português](./pt.md) · **简体中文** · [हिन्दी](./hi.md) · [العربية](./ar.md) · [বাংলা](./bn.md) · [اردو](./ur.md)

# CadStudio

适用于 Windows x64 的 AutoCAD 与 nanoCAD 25 图纸编制和建筑机电设计工具

### [下载 Windows 版 CadStudio](https://github.com/bit-mp3/CadStudio/releases/latest/download/CadStudio-Setup-x64.exe)

[命令手册](./commands-zh.md) · [发行版本](https://github.com/bit-mp3/CadStudio/releases) · [图解指南 · PDF](https://github.com/bit-mp3/CadStudio/releases/download/v3.0.0/CadStudio-3.0.0-Guide-ZH.pdf)

</div>

CadStudio 3.0 将通风、给水、排水和供暖系统放在同一模型中。可以检查碰撞，将房间送风量用于供暖计算，并导出汇总材料表。nanoCAD 25 新增独立工具面板。

> 截图来自更新后的源代码，示例数据已翻译。原版 3.0.0 安装包中仍有部分俄文标签。用户在 DWG 中填写的文字保持原样。

![机电模型 · 碰撞](../images/zh/model.png)

**项目 → 机电模型 → 示例**

在“项目”下打开“机电模型”，选择“示例”。在平面图与轴测图之间切换，隐藏四个系统中的一个，观察管线如何穿过两个房间。

选择第三处碰撞。两管段之间的净距为 13.98 mm，要求为 50 mm。前两组管段发生重叠。给排水管的半径附加值应计入管壁和保温层厚度。

## 界面语言

点击搜索框旁的地球图标，在 11 种语言中选择。重新启动 AutoCAD 后，原生面板标题会更新。

设置按 Windows 用户保存在本机，离线也能使用。支持按译名、俄文原名或 AutoCAD 命令代码搜索。切换语言不会改动 DWG 中的标题栏内容、图层名称或图块名称。

![界面语言](../images/zh/languages.png)

安装程序提供俄语、英语、德语、西班牙语、法语、巴西葡萄牙语和阿拉伯语。AutoCAD 功能区（CUIX）和 AutoLISP 提示仍为俄语，部分消息可能以英语或俄语显示。

## 兼容性

同一个安装程序适用于 Windows 10 或 11 x64 上的完整版 AutoCAD。请先确认所用的 AutoCAD 版本能在当前 Windows 系统上运行。

| CAD | 如何打开 CadStudio |
| --- | --- |
| AutoCAD 2015-2027 | 安装程序会选择相应版本的库文件。打开 DWG 后输入 `CADSTUDIOPALETTE`。 |
| AutoCAD 2012-2014 | AutoLISP 会在图形上方打开编辑器。如果看不到选项卡，请手动加载`Start.lsp`。 |
| AutoCAD 2010-2011 | 手动加载`Start.lsp`以启用选项板和功能区。 |
| AutoCAD 2007-2009 | 手动加载 `Start.lsp` 即可使用面板和命令。这些版本没有 CadStudio 功能区选项卡。 |
| nanoCAD 25 x64 | 仅启动一个 nanoCAD 25 x64 实例并打开 DWG。从 Windows 开始菜单启动 **CadStudio nanoCAD**。选择并读取对象，修改后重新读取。该面板需要 .NET Framework 4.8。 |

AutoCAD 2007-2024 需要 .NET Framework 4.8。要在 AutoCAD 2007-2020 中显示俄文，Windows 系统代码页需为 Windows-1251。

不支持 AutoCAD LT、macOS、网页版、32 位 Windows 和 2007 年之前的 AutoCAD。 [Autodesk 接口对比](https://help.autodesk.com/cloudhelp/2025/ENU/AutoCAD-LT-Customization/files/GUID-E6429154-36DF-4D84-8ABC-9FCA15B66158.htm)

## 安装

可从 1.8.1 直接升级。由于共享核心已更新，请使用完整安装包。保存工作并关闭 CAD 程序和面板。手动安装前还需从系统托盘退出 CadStudio。四个模块安装包只能用于兼容的核心版本。

1. 保存图形，关闭 AutoCAD，下载 [CadStudio-Setup-x64.exe](https://github.com/bit-mp3/CadStudio/releases/latest/download/CadStudio-Setup-x64.exe)。安装文件没有数字签名，请在运行前核对已发布的 [SHA-256](https://github.com/bit-mp3/CadStudio/releases/latest/download/SHA256.txt) 校验值。
2. 运行 EXE，点击安装。需要管理员权限和 [WebView2](https://developer.microsoft.com/microsoft-edge/webview2/)。安装包已包含 Python。使用 CadStudio 无需注册账号或订阅。
3. 首次启动时仅运行一个 AutoCAD 实例，打开 DWG 副本。如果选项板未显示，请输入 `CADSTUDIOPALETTE`。

### 手动加载

输入 `APPLOAD`，在文件选择对话框中粘贴以下路径，然后点击加载。

```text
%ProgramFiles%\Autodesk\ApplicationPlugins\CadStudio.bundle\Contents\legacy\Start.lsp
```

也可以从 Windows 开始菜单中的 CadStudio 打开该文件夹。加载器适用于 2007-2020 版。如果切换 DWG 后提示命令未知，请在该图形中重新加载。无需修改全局安全设置。

### nanoCAD 25 x64

设置和历史记录与 AutoCAD 分开保存。通过 JSON 传递计算数据。关联其他 DWG 时请重新读取几何信息。在图中预先绘制轴线和块。此面板不提供 AutoLISP、AutoCAD 功能区、逐点布线和外部 DWG 块库功能。

![nanoCAD 25 · 给水](../images/zh/nano-water.png)

## 自 1.8.1 以来的更新

### 3.0 · 机电模型

核对末端所属的房间。在“房间”中选择客厅，点击“采用风量”。送风量从 45 增至 120 m³/h 时，总负荷从 2,173.05 增至 3,278.55 W，散热器总片数从 18 增至 27。保存前请核对新风比例和热回收。

![采用风量](../images/zh/model-review.png)

每张图保留最近十个版本。还原时会创建新版本。可将汇总表插入 DWG，也可导出包含七张工作表的 Excel 工作簿。保存为 JSON 可获得独立副本。

检查范围包括直管段和散热器本体。墙体、结构、管件与散热器支管需另行核对。位于房间边界的末端请手动指定房间。

### 3.0 · CADBereit

导出精确的 `.ap` 模型，或导出包含平面图和轴测图的副本。确认前检查变径段位置与管内底标高。可将 `report.json` 导入为新模型，也可核对几何和截面后只更新流量。

![CADBereit · AP](../images/zh/model-cadbereit.png)

S1 系统中，N3-N4 管段的直径从 160 毫米变为 180 毫米。只有导出的副本会将变径管移至距三通 450 毫米处。

### 2.3 · 热损失与散热器

绘制各房间的边界，核查墙体尺寸、窗户、温度和传热系数。将围护结构与通风热损失同散热器功率和所需片数对照。

核实散热器安装净距与并联支路压降。将散热器布置到 DWG 中，导出包含六张工作表的 Excel 报告。

| 热损失与散热器 | 墙与窗 |
| --- | --- |
| ![热损失与散热器](../images/zh/heating.png) | ![墙与窗](../images/zh/heat-wall.png) |

导入风量前，客厅需要 11 片散热器，书房需要 7 片。平面图上方的总数应为 18 片。

### 2.2 · 给水

对 V1、T3 和 T4，检查引入点、标高、用水器具数量、设计流量、管内径和水头损失。选泵前核对所需流量与扬程。

把工况点与水泵曲线对照。可从 Excel 粘贴数据或导入 CSV、TSV 文件。订货前核实使用条件和制造商的实际曲线。

| 给水 | 水泵曲线 |
| --- | --- |
| ![给水](../images/zh/water.png) | ![水泵曲线](../images/zh/pump-curve.png) |

示例流量为 1.872 m³/h，所需扬程为 14.552 米。曲线在该流量下的扬程为 19.58 米，请核对 5.028 米的差值。

### 2.2 · 排水

对 K1 和 K2，检查坡度、管内底标高、充满度、流速和跌水。立管需单独校核。放置连接块，按设计坡度绘制三维管内底线。导出前检查轴测图。

| 排水 | 轴测图 |
| --- | --- |
| ![排水](../images/zh/drain.png) | ![排水 · 轴测图](../images/zh/drain-axon.png) |

从淋浴接口 N9（+3.194 米）沿箭头追踪至 N1（+0.000 米），确认水流方向指向立管。

### 2.1 · 风管阻力和材料表

读取所选轴线，指定连接点与各风口的风量，选择圆形或矩形风管。沿最不利环路查看流速、沿程阻力、局部阻力和各支路压差。

![轴测图](../images/zh/axon.png)

核对轴测图、管段长度、表面积、弯头和三通。可将材料表导出到 Excel 或插入图中。

| 风管阻力和材料表 | 材料表 |
| --- | --- |
| ![风管阻力和材料表](../images/zh/network.png) | ![材料表](../images/zh/network-spec.png) |

沿 N1 到 N8 查看最不利环路。选中一段风管，在图中定位并核对该段的压力损失。

### 2.0 · 图纸发布

运行 `CADSTUDIOISSUE`，检查已打开图纸中的缺号、重号和打印设置。更新关联目录前先预览，原图纸备注会保留。`CSTSHEETBOOK` 仍打开 AutoCAD 自带的 `PUBLISH` 对话框。

![图纸发布](../images/zh/release.png)

把当前 DWG 的标题栏导出为 XLSX。修改两个单元格后重新载入工作簿，逐行对照再确认写入。

![审查更改 · Excel](../images/zh/excel-review.png)

可生成带书签的单个 PDF 或包含各页 PDF 的 ZIP。确认首次出图后，系统将重新打印并比较页面，可仅输出有变化的图纸。请逐页设置纸张和 PDF 绘图仪。每批最多 100 张，总计 96 MB。

### 1.9 · 标题栏

选中多张图纸，仅勾选要修改的列。例如只改姓氏时，取消勾选签名和日期。写入前对照新旧值。默认跳过空白字段，清空内容需另行确认。

![标题栏 · 检查更改](../images/zh/compare-stamps.png)

点击星号收藏常用命令，切换语言后仍可使用。住宅通风计算草稿按 DWG 分开保存。重新打开图纸即可继续，也可以通过 JSON 传递草稿。覆盖较新的修改前请先处理冲突。

![住宅换气](../images/zh/air-draft.png)

### 3.0.0 · 检查

AutoCAD 忙碌时，面板会重试连接，不会重复执行编辑命令。切换选项卡后会核对当前图纸与布局。减少了嵌入字体重复打印时的差异误报。关闭窗口时会保存最后一次修改。

3.0.0 通过了 599 项自动化测试。升级保留原设置，安装的 348 个文件均与安装包一致。在 AutoCAD 2027 和 nanoCAD 25 中，已用测试图纸验证计算、标题栏、目录、Excel、打印、保存和重新打开。较早的 AutoCAD 版本仅核对了组件选择。

> 请在 DWG 副本上操作，先确认一个图形单位等于一毫米。管网应采用无环路的树状结构。计算结果仅供初步选型，出图前请核对输入、设备参数和结果。

## 制图标准和图纸语言

在<strong>图框</strong>或<strong>标题栏</strong>中，可以分别选择<strong>制图标准</strong>和<strong>图纸语言</strong>。例如，可以使用基于 GB/T 的图框和标题栏，同时用英文标注。预览和 DWG 中的“设计”“校核”等预设标签会使用所选语言。姓名和自行输入的项目文字保持原样。

新建空白草稿时，默认模板取决于界面语言。中文界面使用基于 GB/T 的模板，俄文界面使用 SPDS 模板，其他语言使用国际 ISO 模板。巴西和美国有各自的纸张设置，多个国家共用 ISO 模板。出图前请按项目要求核对模板。

在 AutoCAD 2021 及更高版本中，内置 AutoLISP 表格的多语言表头需要 Unicode 模式（`LISPSYS` 为 `1` 或 `2`）。

## 制作第一张图纸

<img src="../images/zh/palette.png" align="right" width="270" alt="带命令搜索框的选项板">

在<strong>图纸设置</strong>中打开<strong>图框</strong>，选择纸张尺寸和方向。如果只需要图框，请不要勾选<strong>同时插入图框和标题栏</strong>。

勾选后可以直接填写项目名称、设计阶段和图号。创建下一张图纸时，启用沿用数据和自动编号，这样只需更改图名。

在<strong>标题栏</strong>中点击预览单元格，可以修改职务、调整行顺序并保存常用签字人员组合。

输入部分命令名称即可搜索，例如<strong>编号</strong>。如果 AutoCAD 正在等待指定点或选择对象，请先完成当前操作，或点击<strong>取消命令</strong>。

<br clear="right">

![标题栏编辑器中选中的单元格和签字人员列表](../images/zh/stamp.png)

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

如果图块保存在单独的文件中，打开<strong>节点</strong>并选择<strong>DWG 文件</strong>。

### 检查管线

打开<strong>管线检查</strong>。对于 CadStudio 已绘制的风管，选择<strong>已绘风管</strong>并点击<strong>检查</strong>。对于管道，请在模型空间中选中中心线，再选择<strong>所选轴线</strong>。供水管和回水管应分别放在不同图层。

列表显示间隙、重叠段和标高不同的接头。指定墙体图层后，还可查看平面图中的穿墙位置。选择一行并点击<strong>在图中查看</strong>可放大该处。点击<strong>上一视图</strong>返回之前的视图。

![结果列表中选中的 12 毫米间隙](../images/zh/check.png)

检查不会修改几何图形。穿墙处的标高和预留洞口需要自行核对。编辑后请重新检查。

### 测量与选型

| 房间面积 | 住宅换气 | 沿轴线布管 |
| --- | --- | --- |
| ![同一房间的两组测量轮廓](../images/zh/area.png) | ![各户风量明细表](../images/zh/air.png) | ![风管路径参数](../images/zh/route.png) |

根据风量和风速得出的截面仅用于初步选型。

![风管选型](../images/zh/section.png)

## 工具概览

[命令手册](./commands-zh.md) · 可按中文名称、俄文原名或命令代码搜索。AutoCAD 功能区保留俄文名称。部分命令需要在命令行继续输入。

- **注释与排版**。带编号复制、标注尺寸、对齐文字，以及创建图框、标题栏、表格和明细表。
- **编辑与实用工具**。编辑多段线、替换图块、批量变换对象，并管理图层、布局和绘图顺序。
- **计算、构件与图纸**。汇总长度和面积、计算钢筋与网片、管理构件编号与材料表、添加轴线、标高、引线和视口，以及打印 PDF。

## 更新与卸载

### 更新中心

![CadStudio 1.8.1 → 3.0.0](../images/zh/updates.png)

1. CadStudio 每天向 GitHub 查询一次更新，不会发送图纸数据。可以关闭“**每天检查一次**”，随时点击“**检查更新**”手动查询。
2. 选择“**图纸和标题栏**”、“**通风**”、“**房间面积**”或“**语言**”，点击“**下载**”保存所选组件的安装包。下载后即可离线安装。如果共用组件有变动，请使用完整安装包。
3. 保存图纸并关闭 AutoCAD、nanoCAD 和工具选项板。点击“**安装**”，在 Windows 提示时授予管理员权限，然后确认安装。

CadStudio 会验证更新清单的 RSA 签名和每个安装包的 SHA-256 校验值。EXE 文件没有 Authenticode 签名。

### 旧版本、设置与卸载

从 `1.1.2` 更新时，安装程序可能会询问是否将原文件夹移到备份位置。确认后继续。如果发现两个副本，请把多余的副本移到 `ApplicationPlugins` 文件夹之外。

两款软件的设置和草稿分别保存。AutoCAD 使用 `%LOCALAPPDATA%\SheetStudio` 和本地端口 8766，nanoCAD 使用 `%LOCALAPPDATA%\SheetStudio\nanoCAD` 和端口 8767。如果端口被占用，请先保存另一个实例中的工作，再关闭该实例。

如果手动加载了 AutoCAD 功能区，请先用 `CUIUNLOAD` 将其卸载。保存图纸并关闭 AutoCAD、nanoCAD 和工具选项板。从系统托盘退出 CadStudio，然后在 Windows 设置中卸载。

## 获取帮助

[报告问题](https://github.com/bit-mp3/CadStudio/issues/new)

请注明 AutoCAD 或 nanoCAD 版本、更新编号和出现问题的具体步骤。提交示例前请移除实际工程图纸和个人信息。
