# EdgeWright（开物）
开物: 无线混合信号硬件设计Agent。

开物成务：从一句需求出发，造出一块能工作的板子。

[![GitHub stars](https://img.shields.io/github/stars/donghuixin/low-power-iot-hardware-design?style=social)](https://github.com/donghuixin/low-power-iot-hardware-design/stargazers)
[![GitHub forks](https://img.shields.io/github/forks/donghuixin/low-power-iot-hardware-design?style=social)](https://github.com/donghuixin/low-power-iot-hardware-design/fork)
[![License: MIT](https://img.shields.io/badge/License-MIT-green.svg)](LICENSE)

一个面向**低功耗物联网与高性能混合信号硬件**的工程级 Skill：覆盖需求挖掘、无线与器件选型、原理图绘制与逐状态可靠性审查、功耗预算、2D/3D 交互式布局规划、物理场验证、PCB 布局布线质量把关及打样后 Bring-up 全流程。

A Claude, Codex, and Antigravity skill for low-power IoT and mixed-signal hardware design: requirements elicitation, part/wireless selection, schematic reliability review, power budgeting, interactive 2D/3D PCB placement & verification, routing lint/fix gates, and bring-up.

> [!IMPORTANT]
> **本仓库已停止功能更新，现有内容仍可正常使用。** 后续开发转到两个新项目，欢迎 ⭐ Star 和 Fork：
>
> - **EdgeWright（开物）**：面向无线混合信号嵌入式硬件的约束驱动全流程设计 Agent
>   https://github.com/donghuixin/EdgeWright
> - **TraceSurgeon（游刃）**：面向无线与混合信号板卡的约束驱动局部重布线与版图快速求解引擎
>   https://github.com/leeechsh/TraceSurgeon

## 项目状态与后续计划

这个 skill 会保持现状：SKILL.md、参考资料、检查脚本、测试和嘉立创 EDA 扩展都留在原处，照常可以安装和使用，只是不再加新功能。已知的严重问题仍会修复。

不再扩展的原因是它承担的事情太多了：需求、选型、原理图、功耗、布局、布线、丝印、bring-up 都在一个 skill 里，规则和脚本越积越多，一次加载的上下文越来越大，规则之间也开始互相牵制。实际用下来，最有价值的两部分性质完全不同，放在一起反而互相拖累：

- 一部分是**理解需求、做跨域取舍、按步骤推进设计**，适合交给大模型，配合逐级确认；
- 另一部分是**在版图上做几何计算和局部修改**，要求确定、可复现、可以放进 CI，不需要大模型。

所以后续按这两部分拆成两个项目，各自精简：

| 新项目 | 继承了什么 | 精简和新增了什么 |
|---|---|---|
| [**EdgeWright（开物）**](https://github.com/donghuixin/EdgeWright)：面向无线混合信号嵌入式硬件的约束驱动全流程设计 Agent | 逐级确认（G0–G6）、需求澄清、原理图可靠性和低功耗规则，作为每一级的检查关卡 | 去掉内嵌的布局布线几何代码，交给 TraceSurgeon；规则按射频、模拟、电源、数字四个域组织，只在需要时加载；新增从需求生成工程、模拟前端设计计算、约束锁定的增量改版；直接读写嘉立创 EDA 的 `.eprj3` 工程，通过官方 CLI 和 MCP 接入 |
| [**TraceSurgeon（游刃）**](https://github.com/leeechsh/TraceSurgeon)：面向无线与混合信号板卡的约束驱动局部重布线与版图快速求解引擎 | 布局布线检查、局部修复、等长补偿、丝印检查的几何内核（即本仓库的 `route_lint` / `route_fix` / `length_match` 和布局布线检查扩展） | 不依赖大模型，独立成命令行、MCP 和 EDA 插件三种入口；新增锁定式局部推挤与拆线重连、按射频/模拟/电源/数字分域的跨域规则、阻抗/压降/环路面积等版图快速求解 |

两者的分工是：EdgeWright 决定改什么，TraceSurgeon 决定怎么改。

### 欢迎 Star 和 Fork

- 觉得本仓库有用，欢迎 ⭐ Star 或 Fork 一份自己的副本，内容仍可作为参考和直接使用；问题反馈请提 Issue。
- 更欢迎到两个新仓库 Star、Fork 和参与开发，新功能的讨论和 Pull Request 请提交到那里：
  - EdgeWright（开物）：https://github.com/donghuixin/EdgeWright
  - TraceSurgeon（游刃）：https://github.com/leeechsh/TraceSurgeon

## 使用前必读：这不是“一句话一键出板”工具，这个工程主要是为了让初学者了解标准规范化的硬件开发

DRC 为零不代表板子能用——缺少外壳约束、功能分区与布线优先级的隔夜自动布线，只会产出满板任意角斜线与长绕线的废板（复盘见 [`references/19-design-gate.md`](references/19-design-gate.md)）。因此本 skill 内置**代码级七道强制确认闸门**：

| 闸门 | 你需要给出并输入确认码放行 | 解锁阶段 |
|---|---|---|
| **G0 需求与工艺** | 功能与场景、供电与峰值电流、无线、环境、层数、板厚、板厂 | 选型与原理图 |
| **G1 机械约束** | 板框尺寸/DXF、限高、固定孔、每个接口/按键/灯/天线/电池贴边位置、禁布区 | 摆放器件 |
| **G2 功能分区** | 功能块划分、信号与电源流向、你看过并认可的布局截图 | 布局检查 |
| **G3 布局检查** | `layout_lint.py` 无 P0，保留项经你同意 | 布线规划 |
| **G4 布线规划** | 各层用途、**9 档布线优先级逐档确认**、差分对、电源电流、验收分数 | 点名布线 / 几何修复 |
| **G5 丝印位号泪滴** | 出图前 20 个决定逐项回答、`finish_lint.py` 合规、你核对过丝印截图与极性 | 导出 Gerber / BOM |
| **G6 交付验收** | 布线评分达标且无 P0、原生 DRC 为零、你看过最终布线截图 | 宣布完成 |

- **人工确认锁**：每级生成带哈希的确认码（如 `G1-4c09ae`），前序内容改动则后续确认自动失效；未放行时 `route_fix.py`、`route_lint.py gate` 与嘉立创扩展写回均直接拒绝（退出码 `3`）。
- **布线能力边界**：只做**已有布线检查与局部几何修复**，以及**按你点名的网络逐批布线（每批 ≤ 8 个网络，且在已确认档位内）**。对“帮我把整板布完 / 全局布线 / 剩下的都布了”会直接拒绝——普通网络可由你在 EDA 内跑自动布线器后再交回检查与斜切修复。

![交互式布局规划器](docs/images/overview-2d.png)

## 核心流程与能力

| 阶段 / 模块 | 核心内容 |
|---|---|
| **阶段 0 · EDA 联动** | 主动引导配置 [嘉立创 EDA 专业版 / KiCad 原生 MCP](references/11-eda-mcp-setup.md) 或 [本仓库嘉立创检查扩展 + 本地桥](references/26-eda-link.md)，直接读取当前工程。 |
| **阶段 1 · 需求与架构** | 场景指标量化、主动挖掘隐性风险（内阻压降、低温末期、OTA、运输模式、认证、产测）、无线带宽与能量对比、传感器与天线物理约束、首版功耗预算闭合。 |
| **阶段 2 · 原理图与功耗** | 7 种状态逐网审查（上下拉、开漏/三态、电平兼容、**断电域反灌**、驱动余量）；电源树与偏压降额；**“左-中-右”三栏高可读性原理图规范**（四面功能符号、成排共地电容、跨页对端脚号导航、右栏数据手册图表号与脚位级设计考量卡片）。 |
| **阶段 2.5 · 交互规划与验证** | [2D/3D 布局规划器](#交互式布局规划器)（摆主件、卫星自动贴放、实时复杂度与规则反馈）+ [物理场验证器](#布局布线验证器)（电流回流、受扰地图与平面谐振、温升与散热片分屏对比）。 |
| **阶段 3 · Layout 与布线** | 叠层阻抗、射频净空、热回路、传感器应力与热磁隔离；[板厂价格档位对照](#设计规则与板厂工艺)；[八方向 135° 走线约束、实心铜区复核与质量评分](#布线约束与质量评分)；G5 丝印/位号/泪滴 20 项核查。 |
| **阶段 4 · Bring-up 与量产** | 分级限流上电、空固件睡眠电流实测、漏电/近距/死机故障树排查、认证与产测治具规划。 |
| **混合信号 / 医疗手持扩展** | 满足任一门槛（持续功耗 >1 W、>50 MHz/LVDS、>50 V、FPGA、ADC ≥10 MSPS、接触人体医疗用途）自动启用（[`references/20`–`25`](references/20-hv-pulser-tr-safety.md)），强制闭合功耗-热、数据率-存储、纹波同步、时钟抖动四项预算与高压硬件联锁。 |

所有阶段统一输出 **P0–P3 分级问题表**（含具体位号/网络、物理后果与参数级改法）。

## 原理图绘制流程

按 [`references/09-schematic-readability.md`](references/09-schematic-readability.md) 十步成图：数据手册预核查（图表号/VREF/默认上下拉） → 划分单页或高内聚子系统页 → 建立“左-中-右”三栏网格预算 → 四面功能符号门禁 → 卫星器件成排共地直连 → 跨页端口对端脚号导航与显式 `X`（NC） → 右栏六类数据手册考量卡片上板 → 消除问号位号与 ERC 清零 → 双尺度截图自检：

![原理图绘制流程：从框图到设计意图注释](docs/images/schematic-drawing.gif)

## 交互式布局规划器

离线单文件网页（[`assets/layout-planner.html`](assets/layout-planner.html)，内置示例，双击即用）。用户只摆核心器件（主控、传感器、天线、接口、电池与板框），去耦电容、晶体、匹配网络等卫星小件由算法自动贴放，并实时评估布线难度。

### 单击拾取，卫星跟着环绕

单击拿起主器件，其周围卫星器件沿倾斜轨道悬浮跟随；再次单击落位，卫星按“离所属引脚最近、不堵出线通道、远离干扰源”自动贴放到最佳位置（支持 `R`/右键旋转、托盘放回、`Esc` 取消、拖拽模式及 **✦ 动效** 开关）：

| 2D | 3D |
|---|---|
| ![2D：单击拾取、卫星环绕、落地贴放](docs/images/planner-satellites.gif) | ![3D：拾取后卫星在立体轨道上环绕，放下时飞落贴放](docs/images/planner-satellites-3d.gif) |

### 2D 默认，一键切到 3D

默认 2D Canvas 俯视秒开；点击 **2D | 3D**（快捷键 `T`）按需加载 Three.js 切入立体视图（支持右键旋转、`B` 翻面），2D/3D 共享同一套拾取与评估交互：

| 3D 视图 | 3D 中拾取主控 |
|---|---|
| ![3D 视图](docs/images/view-3d.png) | ![3D 中拾取](docs/images/pick-3d.png) |

### 每一步都有反馈

- **布线复杂度与移动差值**：实时计算总线长、交叉数、拥挤度峰值、关键网络（45° 估算）、出线压力与层数建议，每次落位弹出差值卡片并点名引起交叉的网络。
- **朝向建议**：试算其余三个朝向，更优时显示半透明幽灵预览，按 `Enter` 一键采纳。

![朝向建议与移动差值](docs/images/orientation-suggestion.png)

- **物理规则检查**：覆盖天线贴边与净空、电池/金属间距、IMU 应力与隔热、磁力计远离电感、连接器开口朝外等，点击问题直接高亮定位。

![规则反馈：电池压进天线净空区](docs/images/rule-feedback.png)

- **拥挤热力图**：直观标出出线瓶颈区域（2D 色块 / 3D 柱高）。

![拥挤热力图：Flash 紧贴主控](docs/images/congestion-heatmap.png)

- **多形状板框与导出**：支持矩形/圆角、胶囊形、倒角、L 形、圆形与自定义多边形顶点编辑，支持 M2/M2.5/M3 安装孔增删拖动，一键导出**布局 JSON、位置表 CSV、板框 DXF 与 PNG 快照**（详见 [`references/12-layout-planner.md`](references/12-layout-planner.md)）。

## 布局布线验证器

独立的离线单文件网页（[`assets/layout-verifier.html`](assets/layout-verifier.html)，Web Worker 后台多重网格预条件求解，几百毫秒出结果），分别在**布线前（概率通道估计）**与**布线后（提取 KiCad / Gerber 真实铜皮求解）**回答电流回流、电磁干扰与温升问题（详见 [`references/13-layout-verifier.md`](references/13-layout-verifier.md)）：

### 电流与回流

暖色显示供电去程、冷色显示地回流（高频回流紧贴去程，遇地平面开槽自动展现绕行路径，右侧给出回路面积、建议线宽与压降）：

| 2D | 3D |
|---|---|
| ![2D 电流与回流](docs/images/verifier-current.gif) | ![3D 电流与回流](docs/images/verifier3d-current.gif) |

### 电磁：受扰地图与平面谐振

叠加天线、射频线、开关节点、电感与时钟的近远场衰减生成受扰地图，并求解电源/地平面对本征谐振模态（振型、节线与谐振频率）：

| 受扰地图 · 2D | 受扰地图 · 3D |
|---|---|
| ![2D 受扰地图](docs/images/verifier-emi.gif) | ![3D 受扰地图](docs/images/verifier3d-emi.gif) |
| **平面谐振 · 2D** | **平面谐振 · 3D** |
| ![2D 平面谐振](docs/images/verifier-plane-modes.gif) | ![3D 平面谐振](docs/images/verifier3d-modes.gif) |

### 温度：加散热片前后对比

支持逐器件配置散热片、风速、环境温度与密闭外壳，左右拖动分割线直观对比降温幅度：

| 2D | 3D |
|---|---|
| ![2D 温度对比](docs/images/verifier-thermal.gif) | ![3D 温度对比](docs/images/verifier3d-thermal.gif) |

### 布线后：从实际铜皮复核

导入真实铜皮数据包后，自动检出细颈压降、射频参考地开槽、地孔围栏过稀、模数长距并行及顶层孤立地铜并在板面精确定位（规则 `VF-01…VF-30`）：

![布线后：实际铜皮上的电流，逐条点开结论在板上定位](docs/images/verifier-routed.gif)

## 设计规则与板厂工艺

`scripts/fab_rules.py` 内置嘉立创工艺档案（[`assets/fab-profiles/jlcpcb.json`](assets/fab-profiles/jlcpcb.json)），支持导入自有板厂 CSV/Markdown/xlsx 工艺表，自动核对板子落在**经济 / 标准 / 加价 / 极限**哪一档、由哪个参数触发加价及如何降档省钱（详见 [`references/15-design-rules-and-process.md`](references/15-design-rules-and-process.md)）：

```text
$ python scripts/fab_rules.py check demo.kicad_pro demo.kicad_pcb
- 按 4 层、1 oz 铜对照
- 价格档位：加价 — 孔 < 0.3 mm 且外径 ≤ 0.4 mm，或 0.15 mm 孔，下单系统加收费用
- 决定档位的参数：过孔 0.25/0.4（孔径/外径）
- 降档办法：改成不小于 0.2/0.45 可回到「标准」档
```

## 布线约束与质量评分

将“走线整齐、可靠”固化为代码可检的硬约束（[`references/16`–`18`](references/16-routing-constraints.md)）：
- **几何与铜皮约束**：仅许 `0/45/90/135°` 八方向、**所有网络拐角只许 `135°`（禁直角 P0、禁锐角）**、沿焊盘长轴出线、电源/地载流必用实心铜区（禁平行叠线伪造铜面）、严控过孔预算与地破碎度。
- **走线决策原则**：9 档关键信号优先（抓 `RTO-01` 优先级倒挂）、就近原则（`RTP`）、差分对称等长（`RTD`）、攻击与敏感隔离（`RTS-06`）。
- **检查、局部修复与写入闸门**：`route_lint.py` 输出 14 项加权百分制评分；`route_fix.py --local` 精准斜切直角与锐角；AI 落线前必先过 `route_lint.py gate`。

```text
$ python scripts/route_lint.py lint tests/fixtures/route-bad.kicad_pcb
得分 61.0 / 100 · 不通过（有 P0）   任意角度 9、锐角 4、晶振线打过孔、底层长跳线 …
$ python scripts/route_fix.py tests/fixtures/route-bad.kicad_pcb --brief design-brief.json -o fixed.kicad_pcb
已写入 fixed.kicad_pcb：修复 9 段走线，删除 22 条、新增 18 条线段
$ python scripts/route_lint.py lint fixed.kicad_pcb
得分 93.3 / 100   任意角度 0、锐角 0；剩下晶振过孔和底层跳线是拓扑问题，要人决定
```

### 嘉立创 EDA 扩展“布局布线检查助手”

位于 [`eext/lpiot-layout-routing-check`](eext/lpiot-layout-routing-check)（安装包在 [`release/`](eext/lpiot-layout-routing-check/release)，可单独安装或上架扩展广场），内置与 Python 逐条对齐的 TypeScript 规则引擎及本地 MCP/HTTP 枢纽桥（[`references/26-eda-link.md`](references/26-eda-link.md)）。

**演示视频**（真实板：nRF5340 / MDBT53 可穿戴主板，6 层 24.5 × 35.3 mm、96 个器件）：[▶ demo.mp4（1 分 44 秒）](eext/lpiot-layout-routing-check/docs/demo.mp4)

[![演示视频](eext/lpiot-layout-routing-check/docs/demo-poster.jpg)](eext/lpiot-layout-routing-check/docs/demo.mp4)

| ① 逐级确认 | ② 布局检查 | ③ 优先级逐档确认 |
|---|---|---|
| ![逐级确认](eext/lpiot-layout-routing-check/docs/step-confirm.gif) | ![布局检查](eext/lpiot-layout-routing-check/docs/step-layout.gif) | ![优先级逐档确认](eext/lpiot-layout-routing-check/docs/step-priority.gif) |
| 每级核对摘要后手动输入确认码 | 磁力计离电感 5.7 mm、天线离 TF 卡座 2.6 mm | 按功能梳理成档，逐档确认 |
| **④ 布线检查与局部修复** | **⑤ 等长补偿** | **⑥ 丝印、位号与泪滴** |
| ![布线检查与局部修复](eext/lpiot-layout-routing-check/docs/step-fix.gif) | ![等长补偿](eext/lpiot-layout-routing-check/docs/step-length.gif) | ![丝印检查](eext/lpiot-layout-routing-check/docs/step-finish.gif) |
| 只改 P0：直角斜切、锐角分支，其他走线不动 | 只在偏短的线上加一小段蛇形线，放不下交给人 | 出图前 20 个决定逐项回答，再检查 |

## 目录结构

```text
SKILL.md                         主入口规程与阶段路由（触发后加载）
references/
  01-requirements.md             需求维度、隐性需求挖掘、需求→硬件形态映射
  02-wireless-selection.md       BLE / WiFi / Thread / LoRa / 蜂窝带宽与能耗选型
  03-sensor-placement.md         IMU、磁力计、温湿度、气压、麦克风、光学、天线物理约束
  04-schematic-signals.md        原理图审查：逐状态信号、电平转换、断电反灌与驱动
  05-power-architecture.md       电源架构：电池体系、稳压、充电、保护与偏压降额
  06-power-budget.md             功耗预算：睡眠电流逐项清点、峰值压降与续航估算
  07-layout.md                   PCB Layout 审查总纲：叠层、射频、PI/SI、传感器、DFM/DFT
  08-bringup-production.md       可测试性、分级上电、常见故障树排查、认证与量产
  09-schematic-readability.md    原理图十步绘制法、一板一图与可读性规范
  10-easyeda-execution.md        嘉立创 EDA 专业版原图标准化、API 几何防呆与保存验收
  11-eda-mcp-setup.md            嘉立创 EDA CLI 与 KiCad 原生 MCP 安装与排错
  12-layout-planner.md           2D/3D 交互式布局规划器数据格式、指标与规则
  13-layout-verifier.md          布局布线物理场验证器（电流回流 / EMI / 温升 / VF-01…30）
  14-routing-practice.md         2 层板密度基准、单网升级阶梯、换层代价与自动布线预期
  15-design-rules-and-process.md 三层规则法、嘉立创价格档位与自有板厂工艺导入
  16-routing-constraints.md      八方向 135° 几何约束、实铜多边形复核与质量评分（VF-16…27）
  17-routing-principles.md       9 档优先级、就近、差分、隔离原则与评分（VF-28…30）
  18-routing-philosophy.md       按功能块推进的五步闭环与 ADI/TI 经典布局物理法则
  19-design-gate.md              G0–G6 强制确认闸门与实板布局检查规则（LAY-01…15）
  20-hv-pulser-tr-safety.md      扩展：>50 V 高压脉冲、T/R 保护、硬件与门联锁与 IPC 间距
  21-ultrasound-afe-clock.md     扩展：高速超声 AFE、子孔径合成、时钟抖动与多普勒同源锁相
  22-low-noise-power-thermal.md  扩展：1S 数瓦路径、PSRR 纹波反推、开关同步与手持热闭环
  23-highspeed-lvds-fpga.md      扩展：LVDS 偏斜与训练、FPGA 核心板载板与全链路数据率预算
  24-medical-handheld-safety.md  扩展：医疗漏电流、MOPP 隔离、声输出与可换探头头安全底线
  25-mixed-signal-bringup.md     扩展：混合信号与高压板十二级禁发上电与排错
  26-eda-link.md                 本地 AI、Python 脚本与嘉立创检查扩展联动拓扑
  27-silkscreen-annotation-teardrop.md  G5 出图前 20 项决定与丝印/位号/泪滴检查规则
  checklists.md                  A–E 全阶段收尾核对总清单
scripts/
  design_gate.py                 G0–G6 强制确认闸门、优先级草稿、确认码与阶段放行
  layout_lint.py                 实板布局检查（LAY-01…15 + RTP 就近原则）
  route_lint.py                  走线八方向闸门、质量评分（VF-16…30）、顺序与约束生成
  route_principles.py            走线决策原则检查（就近、差分、优先级倒挂、隔离）
  route_fix.py                   走线几何自动修复（135° 斜切直角、修任意角与锐角）
  length_match.py                G4 等长组检查与局部八方向蛇形补齐
  power_copper.py                排查平行叠线伪造电源铜皮（RTW-11）与线宽跳变
  copper_area_review.py          实铜多边形连通性、孤铜、窄颈与净距复核（Shapely）
  finish_lint.py                 G5 出图前丝印（SLK）、位号（ANN）与泪滴（TDR）检查
  fab_rules.py                   板厂工艺档位对照、自有工艺导入与规则生成
  make_layout_project.py         生成 2D/3D 布局规划单页或物理场验证器单页
  build_layout_planner.py        从源码构建 assets/layout-planner.html
  build_layout_verifier.py       从源码构建 assets/layout-verifier.html
  extract_copper.py              从 KiCad 或 Gerber + IPC-D-356 提取铜皮数据包
  epro_import.py                 解析嘉立创 .epro2 导出铜皮数据包与丝印/泪滴模型
  eda_bridge.py                  经本地桥与嘉立创检查扩展同步确认、导板与交叉核对
  power_budget.py                睡眠/事件功耗预算、续航与峰值内阻压降核算
  hw_calc.py                     I2C 上拉/储能电容/分压/晶振/抖动/纹波/高压电容/数据率速算
eext/lpiot-layout-routing-check/ 嘉立创 EDA 专业版扩展源码、预构建包与本地 MCP/HTTP 桥
assets/                          单页规划器与验证器产物及源码、工艺档案、JSON 示例、文档模板
tests/                           Node.js 与 Python 单元测试及合成测试板
docs/                            README 演示配图、动图与录制脚本
```

## 安装

**推荐先 Fork 再克隆到技能目录**，方便保留自有定制并随时同步上游更新：

```bash
git clone https://github.com/<你的用户名>/low-power-iot-hardware-design.git \
  ~/.claude/skills/low-power-iot-hardware-design
cd ~/.claude/skills/low-power-iot-hardware-design
git remote add upstream https://github.com/donghuixin/low-power-iot-hardware-design.git
```

直接安装或项目级安装（`.claude/skills/` / `.agents/skills/`）同理；Claude 桌面端/网页版可将本仓库打包为根目录含 `SKILL.md` 的 zip 上传。

## 使用示例

- **原理图 / PCB 评审与排障（直接提问）**：
  - *"这是我的 nRF52840 原理图（附 PDF），CR2032 供电，睡眠目标 ≤ 5 µA，帮我逐网审一下。"*
  - *"样板回来睡眠电流 300 µA（预期 4 µA），附原理图与实测条件，怎么步步排查？"*
- **参与布局与点名布线（首条消息给出结构与分区约束）**：
  > 做一个腕戴动作记录器，CR2032 供电、BLE 连手机、-10–45 °C。外壳 38 × 30 mm 圆角矩形（附 DXF），顶面限高 2.5 mm、底面贴电池。USB-C 放下边居中，按键在右边距上角 8 mm，天线朝上边（6 mm 净空）。分区想法：天线与 nRF52 在上半部、电源左下、IMU 中下。请先按七道闸门逐级确认，再开始摆放。

## 常用脚本命令

```bash
# 1. 强制确认闸门 (G0–G6) 与实板布局检查
python scripts/design_gate.py init -o design-brief.json
python scripts/design_gate.py status design-brief.json
python scripts/design_gate.py summary design-brief.json G1
python scripts/design_gate.py confirm design-brief.json G1 --quote "确认 G1-4c09ae"
python scripts/layout_lint.py board.kicad_pcb --brief design-brief.json --json layout-lint.json
python scripts/design_gate.py priorities design-brief.json --board board.kicad_pcb --write
python scripts/design_gate.py scope design-brief.json --nets RF_OUT,RF_ANT

# 2. 布线检查、局部修复、等长补偿与出图前检查 (G5)
python scripts/epro_import.py 工程.epro2 -o board-pack.json --finish finish-model.json
python scripts/eda_bridge.py export -o board-pack.json
python scripts/route_lint.py order board.kicad_pcb
python scripts/route_lint.py lint board.kicad_pcb -o 布线报告.md
python scripts/route_fix.py board.kicad_pcb --brief design-brief.json --local -o fixed.kicad_pcb
python scripts/length_match.py board-pack.json --brief design-brief.json -o matched.json --clearance 0.1
python scripts/power_copper.py board.kicad_pcb --width-steps
python scripts/design_gate.py ask design-brief.json G5
python scripts/finish_lint.py board.kicad_pcb --brief design-brief.json --bom bom.csv --json finish-lint.json

# 3. 交互式规划器、物理验证器、板厂工艺与硬件计算
python scripts/make_layout_project.py assets/layout-project-example.json --check
python scripts/make_layout_project.py assets/layout-verify-example.json --verifier
python scripts/extract_copper.py board.kicad_pcb --project 布局.json -o copper-pack.json
python scripts/fab_rules.py show --layers 4
python scripts/fab_rules.py check board.kicad_pro board.kicad_pcb
python scripts/power_budget.py assets/power-budget-example.json
python scripts/hw_calc.py -h
```

**依赖与测试**：除铜皮提取与几何修复（需 `numpy`、`scipy`、`Pillow`；实铜多边形审计需 `shapely`；导入 xlsx 需 `openpyxl`）外仅依赖 Python 3 标准库。运行测试：
- JS 规划器与验证器核心：`node --test tests/*.test.js`（Node 18+，零第三方依赖）
- Python 工具链：`python -m unittest discover -s tests -p 'test_*.py'`

## 说明与许可

文档中的经验数值用于快速方向判断与缺陷筛查，具体设计请严格以所选器件官方 Datasheet、参考设计及实测结果为准。

[MIT License](LICENSE)（布局规划器内置的 Three.js 同为 MIT 许可，见 [`assets/layout-planner/vendor/three.LICENSE`](assets/layout-planner/vendor/three.LICENSE)）。
