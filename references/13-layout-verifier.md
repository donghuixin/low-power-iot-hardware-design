# 布局布线物理场验证器（`layout-verifier`）

离线单文件网页（`assets/layout-verifier.html`，计算运行在 Web Worker，支持 2D/3D 切换），对板子执行**电流与回流、电磁受扰与平面谐振、二维热传导与散热片对比**三类简化物理模型验证：

| 阶段 | 时机与输入 | 求解性质与报告口径 |
|---|---|---|
| **阶段 P（布线前）** | 布局规划器导出的布局 JSON（含 `verify` 块） | 16 条扰动 A* 概率通道估计 + 镜像核高频回流；结论前缀带 `"估计："`（最高 P1），写成“布线时注意” |
| **阶段 R（布线后）** | 布局 JSON + 实板铜皮包（`extract_copper.py`） | 基于真实多层铜皮电导/过孔（1 mΩ）与导热网格求解；结论可直接写入 Layout 评审（注明简化二维模型，不替代全波仿真与实测） |

## 1. 生成页面与提取铜皮

```bash
# 1. 布线前（阶段 P）
python scripts/make_layout_project.py my-layout.json --verifier

# 2. 布线后提取铜皮数据包（依赖 numpy, scipy, Pillow）
# 方式 A：KiCad（须先在编辑器内按 B 填充全部铺铜并保存）
python scripts/extract_copper.py board.kicad_pcb --project my-layout.json -o copper-pack.json
# 方式 B：嘉立创 EDA / Altium（导出 Gerber 铜层 + 板框 + 勾选 IPC-D-356A 网表；嘉立创也可用 epro_import.py 读 .epro2）
python scripts/extract_copper.py --gerber top.gtl in1.g2 in2.g3 bot.gbl --outline board.gko --ipc356 board.ipc --project my-layout.json -o copper-pack.json

# 3. 布线后生成验证页（阶段 R，也可直接将 copper-pack.json 拖入已打开的网页）
python scripts/make_layout_project.py my-layout.json --verifier --copper copper-pack.json
```
> 源码位于 `assets/layout-verifier/src/`，改动后运行 `python scripts/build_layout_verifier.py` 并跑 `node --test tests/*.test.js` 与 `python -m unittest tests/test_extract_copper.py`。

---

## 2. `verify` 配置块说明

在布局 JSON 顶层添加 `verify` 对象（未填字段会补默认值并在导出报告 `defaults` 中列出；**交付用户前至少按手册填准 `loads` 电流与 `thermal` 功耗**）：

```json
"verify": {
  "gnd_net": "GND",
  "sources": [{ "net": "VDD", "part": "BT1", "pin": "PLUS", "gnd_pin": "C", "v": 3.0 }],
  "loads": [
    { "part": "U1", "pin": "VDD", "net": "VDD", "i_avg_ma": 6, "i_peak_ma": 16, "kind": "rf", "f_hz": 2.4e9 }
  ],
  "thermal": [{ "part": "U5", "p_w": 0.45, "theta_jb": 18, "tj_max": 125 }],
  "emitters": [{ "part": "ANT1", "kind": "antenna", "f_hz": 2.4e9 }, { "net": "SW", "kind": "switch_node", "f_hz": 2e6 }],
  "victims": [{ "part": "U2", "kind": "imu" }, { "net": "ADC_IN", "kind": "analog" }],
  "stackup": { "planes": [{ "layer": 1, "net": "GND" }, { "layer": 2, "net": "VDD" }], "cu_oz": [1, 0.5, 0.5, 1], "h_mm": 0.2, "er": 4.4 },
  "plane_cuts": [],
  "env": { "ta_c": 25, "airflow_m_s": 0, "sealed_k_per_w": 0, "contact_limit_c": 43 },
  "rules": { "VF-02": { "max_pct": 3 } }
}
```

---

## 3. 验证规则表（VF-01 … VF-30）

### 3.1 物理场与铜皮规则（VF-01 … VF-15）
阈值可在 `verify.rules` 覆盖：

| 规则 | 名称 | 默认级别 | 触发判据 | 阶段 | 清单号 |
|---|---|---|---|---|---|
| **VF-01** | 电流瓶颈 | P1 | P：通道窄于 IPC-2221 线宽；R：实测导线窄于载流所需线宽 | P / R | `PI-05` |
| **VF-02** | 直流压降 | P1 | 去程 + 回流总压降 > `max_pct`（默认 `2%`） | R | `PI-05` |
| **VF-03** | 过孔过流 | P2 | 单颗过孔电流 > `max_a`（默认 `0.5 A`） | R | `PI-05` |
| **VF-04** | 高频回路面积 | P1 | 走线供电回路 `> 20 mm²` 或电源脚 `3 mm` 内无去耦电容 | P | `PI-04` |
| **VF-05** | 回流绕路/缺地 | P1 | P：平面缺口致回流绕长 `> 1.5×`；R：高频供电铜下方 `> 5%` 缺相邻地或地断连 | P / R | `SI-01` |
| **VF-06** | 敏感区共用回流 | P2 | 大电流/高频回流经敏感器件下方的相对密度 `> 0.3` | P | `PI-07` |
| **VF-07** | 近场受扰等级 | P1 | 敏感对象叠加受扰电平 `≥ −20 dB`（地平面隔挡计 −30 dB、屏蔽罩 −20 dB） | P / R | `SI-06` |
| **VF-08** | 射频参考平面 | P1 / P2 | 射频线下方完整地覆盖率 `< 95%`（P1）；两侧地孔围栏间距 `> λ/20`（P2） | R | `RF-06` |
| **VF-09** | 模数并行耦合 | P2 | 模拟线与数字线同层 `并行长度 ÷ 间距 > 20` | R | `SI-06` |
| **VF-10** | 平面腔体谐振 | P2 | 电源-地平面对本征模态落在干扰源（含时钟前 5 次谐波）`±10%` 内且位于振腹（`>0.7`） | P / R | `PI-08` |
| **VF-11** | 器件结温 | P1 / **P0** | 估算 $T_j > 0.9 \times T_{j,\max}$（P1），超过 $T_{j,\max}$ 为 **P0** | P / R | `THM-01` |
| **VF-12** | 怕热器件温升 | P2 | 传感器/晶体/电池处板温升 `> 20 K` 或器件两端温差 `> 5 K` | P / R | `SEN-02` |
| **VF-13** | 接触表面温度 | **P0** | 板面最高温度 `> env.contact_limit_c`（设置了上限时生效） | P / R | `THM-01` |
| **VF-14** | 悬空地铜孤岛 | P2 | 某层 `> 1 mm²` 地铜经所有过孔均未连通主地 | R | `PI-08` |
| **VF-15** | 绕线过长 | P2 / P3 | 走线总长 `> 1.3 × 焊盘最小生成树 + 2 mm`（射频/时钟/模拟/SW 为 P2，其余 P3） | R | `RT-05` |

### 3.2 布线几何与原则规则（VF-16 … VF-30，仅阶段 R）
`extract_copper.py` 自动调用 `route_lint.py` 并将结果写入 `checks.routing`：
- **VF-16 … VF-27**（八方向、直角/锐角、微折、过孔预算、地破碎度、网络类与布线总分）：定义与权重见 [`16-routing-constraints.md`](16-routing-constraints.md) §3。
- **VF-28 … VF-30**（差分对 `RTD`、就近原则 `RTP`、优先级倒挂 `RTO` 与隔离 `RTS-06`）：定义与权重见 [`17-routing-principles.md`](17-routing-principles.md) §5。

---

## 4. 导出报告解读与模型局限

- 用户点击“导出报告”生成 `<名称>-verify-report.json`（含 `findings`、`loads`、`thermal`、`emi`、`defaults`）。将 `findings` 按严重度并入评审表，`defaults` 非空时写入“评审假设与待补参数”。
- **已知局限**：二维网格分辨率约 `0.2 mm`（`<0.1 mm` 细颈按覆盖率折算，不含趋肤效应与频域损耗）；Gerber 路线依赖 IPC-D-356 赋网名（无焊盘/过孔接触的孤铜不归网）；热模型不含外壳内部对流细节，涉及医疗/安规接触温升必须实测标定。
