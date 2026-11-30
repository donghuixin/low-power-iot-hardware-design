# 设计确认闸门（G0–G6）与实板布局检查（`LAY-01…15`）

本 skill 不是“一句话自动出板工具”。过往真实翻车案例表明：在缺少外壳固定件位置、功能分区与布线优先级的情况下让 AI 隔夜盲布整板，即使 DRC 为 0，产出的也是满板任意角斜线、长绕线与射频/晶振/电源混杂的废板。因此**所有改动布局、布线、出图与交付的动作均由代码级闸门强制把关**。

## 1. 七道闸门与放行条件

状态保存在项目目录 `design-brief.json`（`python scripts/design_gate.py init` 生成；凡填“待填/待定/你定/随便/不知道”均视为未填；**前序闸门内容一旦修改，后续全部确认自动失效**）：

| 闸门 | 必须拿到并确认的信息 | 放行阶段与解锁动作 |
|---|---|---|
| **G0 需求与工艺** | 完整功能与场景描述、供电与峰值电流、无线方案（无则写“无”）、环境、层数、板厚、目标板厂 | 选型、原理图设计与评审 |
| **G1 机械约束** | 板框尺寸或外壳 DXF、外壳材质与限高、安装孔、**每个固定件**（接口/按键/灯/天线/电池/开窗）贴边与沿边坐标及容差、禁布区 | `--stage place`：开始摆放器件 |
| **G2 功能分区** | `≥2` 个功能块（位号列表、区域、理由）、电源与信号流向、**用户看过并认可的布局截图** | 执行实板布局检查 |
| **G3 布局检查** | `layout_lint.py --brief` 的 JSON 报告无 P0（哈希匹配当前 G0–G2），保留的 P1/P2 经用户书面同意 | 制定布线规划 |
| **G4 布线规划** | 各层用途、9 档布线优先级表（**从 `T1` 起逐档生成确认码确认，不可跳档**）、差分对、等长组（可选）、电源电流、验收分（`≥75`） | `--stage route`：点名逐批布线（`≤8` 网/批）、`route_fix.py`、扩展写回 |
| **G5 丝印位号泪滴** | `design_gate.py ask … G5` 的 **20 个问题逐项由用户回答**、`finish_lint.py --brief` 无 P0 且 P1 已改或写入 `accepted_exceptions`、用户核对丝印截图与极性 | `--stage finish`：导出 Gerber / BOM / 坐标 |
| **G6 交付验收** | `route_lint.py lint --json` 达验收分且无 P0、EDA 原生 DRC 错误为 0、用户看过最终布线截图 | `--stage deliver`：宣布完成交付 |

---

## 2. 确认码机制与工具强制点

```bash
# 生成摘要与 6 位 SHA-256 确认码（如 G1-4c09ae 或 T1-8b2f10）发给用户
python scripts/design_gate.py summary design-brief.json G1
# 收到包含确认码的用户原话后记录确认（终端也可由用户亲手运行 --tty）
python scripts/design_gate.py confirm design-brief.json G1 --quote "确认 G1-4c09ae"
python scripts/design_gate.py confirm-tier design-brief.json 1 --quote "确认 T1-8b2f10"
```

| 强制拦截点 | 校验条件 | 未满足表现 |
|---|---|---|
| `design_gate.py require --stage place\|route\|finish\|deliver` | 对应 G1 / G4 / G5 / G6 已确认且未过期 | 退出码 `3`，打印缺失项 |
| `design_gate.py scope <brief> --nets A,B` | `route` 已放行 + 点名网络 `1–8` 个且均在已确认档位内（拒绝 `*`/`全部`/`剩下的`） | 退出码 `3`，打印能力边界 |
| `route_lint.py gate <plan.json> --brief … --nets …` | `route` + `scope` + 八方向 135° 几何合规 | 闸门未过退出码 `3`；几何违规退出码 `1` |
| `route_fix.py … --brief` | `route` 已放行 | 退出码 `3` 拒绝改线 |
| 嘉立创扩展面板与本地桥 MCP | 确认码与逐档确认**只能在扩展面板内由人工点击/输入**（MCP 不暴露任何 `confirm` 接口）；G0–G4 未放行时 `routing_fix_apply` / `routing_gate` 直接拒绝 | 弹窗拦截并提示前往“确认”页 |

> 注：`route_lint.py lint/order`、`layout_lint.py`、`finish_lint.py` 等**只读检查不受闸门限制**，可在提问阶段先行运行作为依据。

---

## 3. `design-brief.json` 关键字段约定

完整示例见 `tests/fixtures/brief-principles.json`：
- `roles`（可选）：`{"U1": "mcu", "U3": "dcdc", "ANT1": "antenna"}`，覆盖按位号/型号推断的器件角色。
- `G1_mechanical.fixed[]`：`{ref, what, edge: "left|right|top|bottom|inner", along_mm, tol_mm, side, reason}`（上下边从左量，左右边从下量）。
- `G1_mechanical.keepouts[]`：`{rect_frac: [fx0, fy0, fx1, fy1], reason}`（左下角原点比例）或 `{rect_mm: [x0, y0, x1, y1], reason}`。
- `G2_partition.blocks[]`：`{name, parts: [...], region, why}`（`region` 支持 `left/right/top/bottom/center/top-left/.../left-third` 或比例矩形；天线匹配件归入天线所在块即不误判占净空）。
- `G4_routing_plan`：先用 `design_gate.py priorities --board 板子 --write` 生成草稿并结合电路功能修正（如芯片内部稳压去耦归入电源档）；`method` 取 `手工 / 工具辅助 / 铺铜`；`length_groups` 由用户指定需等长的网络组（不要替几 MHz 的烧录口或低速 SPI 强加等长）。
- `G5_finish`：字段与规则见 [`27-silkscreen-annotation-teardrop.md`](27-silkscreen-annotation-teardrop.md)（旧版以 G5 为验收的文件加载时自动迁移至 `G6_acceptance`）。

---

## 4. 实板布局检查规则（`layout_lint.py`）

补充 EDA 原生 DRC 不检查的物理合理性（同时执行 [`17-routing-principles.md`](17-routing-principles.md) 的 `RTP-01…08` 就近检查）：

| 规则编号 | 级别 | 检查内容 |
|---|---|---|
| **LAY-01** | **P0** | 器件超出板框（连接器、板边天线允许伸出） |
| **LAY-02** | **P0** | 同面器件焊盘区域重叠 |
| **LAY-03** | **P0** / P1 | 固定件未贴指定板边（P0），或沿边位置超出 `tol_mm`（P1） |
| **LAY-04** | P1 | 功能块内器件落在该块声明的 `region` 之外 |
| **LAY-05** | P2 | 两个功能块的主器件包络交叠超过 30% |
| **LAY-06** | P1 | 天线未贴板边，或天线 3 mm 净空区内有其他功能块的器件 |
| **LAY-07** | P1 / P2 | 天线距电池/连接器 `< 5 mm`（P1），电感距天线 `< 8 mm`（P1），晶振距电感/天线 `< 4 mm`（P2） |
| **LAY-08** | **P0** | 器件落入 `keepouts` 禁布区 |
| **LAY-09** | P2 | 主器件（IC/接口/晶振/电感/天线/电池/按键）未分配进任何功能块 |
| **LAY-10** | P1 | `design-brief.json` 中填写的位号在实板上不存在 |
| **LAY-11** | P2 | IMU 距板边 `< 3 mm`，或距接口/按键/固定孔 `< 5 mm`（机械应力） |
| **LAY-12** | P2 | 怕热件靠近热源（DCDC/LDO/充电 IC）：温湿度 `< 8 mm`、IMU `< 5 mm`、晶振 `< 4 mm`、电池 `< 5 mm` |
| **LAY-13** | P1 | 磁力计距电感、电池或磁性器件 `< 10 mm` |
| **LAY-14** | P2 | 功率电感距 IMU、温湿度、麦克风、气压计 `< 4 mm` |
| **LAY-15** | P3 | 电源流向折返（稳压器距主控比上游充电芯片更远） |
