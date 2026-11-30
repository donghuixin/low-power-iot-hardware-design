# 交互式 2D/3D 布局规划器（`layout-planner`）

离线单文件网页（`assets/layout-planner.html`），位于阶段二（原理图）与阶段三（Layout）之间、G0–G1 放行之后：用户只摆放主器件，去耦电容、晶体、匹配网络等卫星器件由算法自动贴放，实时反馈布线复杂度与规则违规，导出布局 JSON / CSV / DXF 作为 G2 分区确认与 EDA 摆放起点。

- **适用场景**：主器件 ≥ 5 个、空间紧凑、含射频/传感器物理约束或需对比多种摆法时使用（器件极少或已在 EDA 完成布局时直接跳过）。

## 1. 生成与验收闭环

```bash
python scripts/make_layout_project.py my-project.json --check     # 仅校验字段与引用完整性
python scripts/make_layout_project.py my-project.json             # 生成离线单页 my-project-layout.html
```

1. **交付前自检**：在 2D/3D 视图核对器件表面显示可读名称（主件优先显示 `display_name`/`mpn`/`label`，阻容显示 `value`），确认托盘仅列主件，双端阻容本体与两焊盘尺寸方向正确；实测单击拾取主件时卫星件随行避障落位、撤销可完整还原（可用 `node tests/browser_layout_smoke.mjs <html路径>` 做自动化冒烟）。
2. **用户交互与回传**：用户摆好后从“导出 → 布局 JSON / 位置表 CSV / 板框 DXF / 快照 PNG”发回（截图用于 G2 确认）。
3. **修改源码构建**：源码位于 `assets/layout-planner/src/`，改动后运行 `python scripts/build_layout_planner.py` 并通过 `node --test tests/*.test.js`。

---

## 2. 从原理图整理项目 JSON

1. **板框与工艺**：尺寸、圆角、安装孔 `(x, y, d)`、结构禁布区 `keepouts`、层数、板厚、常规线宽/线距、是否双面贴装。
2. **划分主器件与卫星器件**（直接沿用 [`09-schematic-readability.md`](09-schematic-readability.md) §3 的分组）：
   - **主器件 (`parts`)**：需人工决策位置的器件（SoC/MCU、模组、天线、传感器、Flash、电源 IC、功率电感、电池、接口、按键、LED）。
   - **卫星器件 (`satellites`)**：“越贴近所属引脚越好”的外围小件（去耦/储能电容、晶振与负载电容、射频匹配、DCDC 电感与电容、源端串阻、ESD、上下拉/分压）。
3. **主器件外形与引脚组**：从封装图读取正视 `w × h × z`（mm），将引脚按接口归组，记录所在边 `N/E/S/W`（BGA 底部出线用 `C`）、沿边相对位置 `pos`（`0→1`）与线数 `count`。
4. **网络 (`nets`)**：按接口成组列出 `pins: [[位号, 引脚组], ...]`、线数 `width` 与类别 `class`（`rf / power / switch_node / high_speed / analog / clock / bus / misc`；默认完整地平面，`GND` 不单列；`rf` 默认 `max_len: 10`）。
5. **卫星归属与级联**：`parent: [主器件位号, 引脚组]`；晶振负载电容用 `near` 指向晶振，DCDC 输出电容用 `near` 指向电感；同组去耦按容值从小到大由近及远自动排布。

---

## 3. 项目 JSON 核心格式（mm / 度，左下角原点，x 向右 y 向上）

完整示例见 `assets/layout-project-example.json`：

```json
{
  "version": 1,
  "name": "BLE IMU 节点",
  "board": {
    "outline": { "type": "rect", "w": 36, "h": 28, "corner_r": 3 },
    "layers": 4, "thickness": 1.0, "track": 0.15, "space": 0.15, "via_d": 0.45,
    "two_sided": true,
    "holes": [{ "x": 3.5, "y": 25, "d": 2.2 }],
    "keepouts": [{ "x": 0, "y": 18, "w": 6, "h": 4, "reason": "外壳卡扣" }]
  },
  "parts": [
    { "ref": "U1", "role": "soc_rf", "label": "BLE SoC", "w": 6, "h": 6, "z": 0.85, "shape": "qfn",
      "pins": [{ "id": "RF", "side": "N", "pos": 0.85, "count": 1 },
               { "id": "VDD", "side": "W", "pos": 0.9, "count": 4 }], "placed": null },
    { "ref": "ANT1", "role": "antenna", "w": 5, "h": 2,
      "pins": [{ "id": "FEED", "side": "W", "pos": 0.5 }],
      "keepout": { "N": 3, "S": 3, "E": 4, "W": 0 } }
  ],
  "nets": [{ "name": "RF_FEED", "class": "rf", "max_len": 10, "pins": [["U1", "RF"], ["ANT1", "FEED"]] }],
  "satellites": [{ "ref": "C1", "kind": "decoupling", "parent": ["U1", "VDD"], "w": 1.0, "h": 0.5, "value": "100nF" }],
  "rules": []
}
```

| 关键字段 | 取值与说明 |
|---|---|
| `board.outline` | `rect`（`w, h, corner_r`）、`circle`（`d`）或 `polygon`（`points`；支持胶囊/倒角/L 形/自定义多边形编辑） |
| `parts[].role` | `soc_rf / mcu / rf_module / antenna / imu / magnetometer / temp_humidity / barometer / microphone / optical / dcdc / ldo / charger / inductor / battery / connector / button / led / flash / motor_driver / other` |
| `edge` / `edge_face` | `edge: true` 强制贴边；`edge_face` 指定连接器/侧按键必须朝向板外的局部开口边 |
| `satellites[].kind` | `decoupling(2) / bulk(5) / crystal(4) / xtal_load(2) / rf_match(1) / dcdc_inductor(3) / dcdc_cap(2) / series_r(3) / esd(3) / pull(6) / divider(6)`（括号内为缺省 `max_dist` mm） |
| 原生 PCB 导入扩展字段 | 从实板导入时可在 `parts[]` 中携带 `visualPackage: {kind, body: {x,y,w,h,z}, pads: [{n,x,y,w,h,angle}]}`、`placementRole`（`main / satellite / board_feature`）、`placementParent`、`placementOffset` 与 `placementLimits` 以保持真实焊盘包络与分组约束 |

---

## 4. 六项启发式指标与默认规则

### 4.1 复杂度指标（`metrics.js`）
| 指标 | 计算方式 | 良好 / 留意 / 需处理 |
|---|---|---|
| **总线长** | 引脚组曼哈顿最小生成树 × 线数，按 `总线数 × √面积` 归一化 | `≤ 0.6` / `≤ 1.0` / `> 1.0` |
| **交叉密度** | 异网生成树边相交数 ÷ 板面积（个/cm²） | `≤ 1.0` / `≤ 2.5` / `> 2.5` |
| **拥挤度峰值** | 1 mm 网格 L 形路径平摊需求 ÷ 可用通道容量（合格卫星不扣容量） | `≤ 70%` / `≤ 100%` / `> 100%` |
| **关键网络** | 射频等按 45° 走线估算长度及全部卫星距离上限 | 全达标 / 超限 `<1.5×` / 其他 |
| **出线压力** | `≥8` 脚芯片每边需穿出线数 ÷ 外侧 3 mm 可用通道数 | `≤ 60%` / `≤ 100%` / `> 100%` |
| **层数建议** | 含射频、2L 拥挤 `>100%`、交叉 `>2.5/cm²` 或焊盘密度 `>12/cm²`（2L 板 P90）建议 4 层 | 建议层数 `≤` 当前层数 |

### 4.2 内置空间规则（可在顶层 `"rules"` 中按 `id` 覆盖 `min`、`disabled: true` 或自定义 `min_distance`）
| 规则 ID | 默认要求 | 级别 | 对应清单 |
|---|---|---|---|
| `overlap` / `inside_board` / `edge_min_all` | 禁重叠/出板/进禁布区/压孔（P0）；非贴边件距板边 `≥0.5 mm`（P1） | P0 / P1 | `DFM-06` |
| `connector_edge` | 连接器/侧按键贴边 `≤0.5 mm` 且开口朝外 | **P0** | `ASM-02` |
| `antenna_edge` / `antenna_keepout` / `antenna_feed` | 天线贴边 `≤0.5 mm`、净空区无件（P1）；馈点禁朝板外（P2） | P1 / P2 | `RF-01/05` |
| `antenna_metal` / `rf_feed_len` | 天线距电池/连接器/屏蔽件 `≥5 mm`（P1）；射频馈线 `≤10 mm`（P2） | P1 / P2 | `RF-03/04` |
| `imu_edge` / `imu_stress` / `imu_heat` | IMU 距板边 `≥3 mm`、距孔/接口/按键 `≥5 mm`、距热源 `≥5 mm` | P2 | `SEN-01` |
| `temp_edge` / `temp_heat` | 温湿度贴边 `≤3 mm`（P3）、远离热源 `≥8 mm`（P2） | P3 / P2 | `SEN-02` |
| `mag_sources` | 磁力计远离电感/电池/电机驱动 `≥10 mm` | P1 | `SEN-03` |
| `xtal_heat` / `xtal_noise` | 晶体远离热源与天线/DCDC `≥4 mm` | P2 | `SI-04` |
| `inductor_antenna` / `inductor_sensitive` | 电感距天线 `≥8 mm`（P1）、距晶体/敏感传感器 `≥4 mm`（P2） | P1 / P2 | `PI-03` |
| `heat_battery` / `power_flow` | 热源距电池 `≥5 mm`（P2）；电源链顺流向排布（P3） | P2 / P3 | `THM-01`/`LAY-03` |
| `satellite_distance` | 各类卫星器件不超 `max_dist`（自动标出挡路器件与移让距离） | P1–P3 | `PI/SI/RF/EMC` |

---

## 5. 导出结果解读与后续衔接

1. 检查导出 JSON 的 `result.unplaced_parts` 为空；将 `result.issues` 与 `result.metrics` 转入评审报告（注明属布线前启发式估计，叠层/地平面/3D 高度干涉仍按 [`07-layout.md`](07-layout.md) 审查）。
2. **导入 EDA**：将导出的 DXF 板框与 CSV 坐标导入嘉立创 EDA / KiCad 作为初始摆位（核对原点与旋转正方向差异），再按结构外壳图精修最终板框。
3. **衔接物理验证**：同一份布局 JSON 补入 `verify` 块即可直接生成布线前验证页（[`13-layout-verifier.md`](13-layout-verifier.md)）。
