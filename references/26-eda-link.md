# 本地 AI、Python 脚本与嘉立创检查扩展联动（`eda_bridge`）

说明本仓库的嘉立创 EDA 专业版扩展 **`eext/lpiot-layout-routing-check`**（TypeScript 规则引擎，与 Python 版逐条对齐）如何通过本地枢纽桥 `bridge.mjs` 与 AI 客户端（MCP）及 `scripts/eda_bridge.py` 协同工作。（若仅使用嘉立创官方自带 `lceda-pro --mcp stdio` 或 KiCad MCP，见 [`11-eda-mcp-setup.md`](11-eda-mcp-setup.md)。）

## 1. 通信拓扑与分工

```text
AI 客户端 A (stdio MCP) ──► bridge.mjs --mcp (枢纽: WS 49731 / HTTP 49732, ~/.lpiot/bridge.json)
AI 客户端 B (stdio MCP) ──► bridge.mjs --mcp (自动转为转发端) ──────▲
Python 脚本 (eda_bridge.py) ── HTTP + X-LPIOT-Token ───────────────┘
                                                                   ▲ WebSocket (扩展主动连出)
嘉立创 EDA 专业版 ── 扩展主线程 (eda.* 读板/检查/可撤销命令组写回) ⇄ 面板 iframe (人工输入确认码/看动画)
```

- **单枢纽多客户端**：嘉立创扩展运行在沙箱内，仅能经 `eda.sys_WebSocket` 主动外连（须在**扩展管理器**中开启本扩展的**“允许外部交互”**权限，并在菜单点击 **布局布线检查 → 连接本地 AI 助手…**，此后启动自动静默重连）。首个 `bridge.mjs` 监听 `127.0.0.1:49731/49732` 并生成随机令牌写入 `~/.lpiot/bridge.json`（仅本机当前用户可读，拒绝任何带浏览器 `Origin` 头的请求）；后续进程自动作为转发端复用同一连接。
- **人机权限硬隔离**：G0–G6 确认码输入、布线优先级逐档点击确认、写回弹窗放行**仅限人工在扩展面板内完成**；MCP 与 HTTP 接口不提供任何确认函数。

---

## 2. 三种调用方式

1. **AI 客户端 MCP 注册**：
   ```json
   { "mcpServers": { "lpiot-eda": { "command": "node", "args": ["/abs/path/eext/lpiot-layout-routing-check/bridge/bridge.mjs", "--mcp"] } } }
   ```
   暴露工具：`bridge_status`、`design_brief_status`、`design_brief_get`、`design_brief_update`、`priority_draft`、`layout_check`、`board_export`、`routing_check`、`routing_order`、`routing_locate`、`routing_fix_plan`、`routing_fix_apply`、`routing_gate`。
2. **Python 脚本客户端（`scripts/eda_bridge.py`）**：
   ```bash
   python scripts/eda_bridge.py status
   python scripts/eda_bridge.py export -o board-pack.json       # 导出实板铜皮数据包供离线脚本使用
   python scripts/eda_bridge.py brief-pull -o design-brief.json # 同步扩展内的设计确认记录（反向用 brief-push）
   python scripts/eda_bridge.py priorities --write              # 让扩展按板功能生成 G4 优先级草稿
   python scripts/eda_bridge.py crosscheck                      # 比对扩展 TS 核心与本地 Python 评分一致性
   ```
3. **原生 HTTP RPC**：`POST http://127.0.0.1:49732/rpc`（请求头带 `X-LPIOT-Token`，正文 `{"tool": "routing_check", "params": {"limit": 30}}`）；`GET /status` 查连接状态。

---

## 3. 高效联动与排错

- **先拉结论，大几何落盘**：日常循环优先调 `layout_check` / `routing_check`（仅返回 KB 级得分与违规坐标）+ `routing_locate`（画布高亮定位）+ `routing_fix_plan` / `routing_fix_apply`；需要完整几何时用 `board_export` 直接写本机文件，避免塞爆对话上下文。
- **常见故障**：
  - *扩展未连接*：确认已勾选“允许外部交互”并在顶部菜单点击“连接本地 AI 助手…”。
  - *令牌错误*：枢纽重启后令牌刷新，重读 `~/.lpiot/bridge.json`。
  - *端口冲突*：通过环境变量 `LPIOT_WS_PORT` / `LPIOT_HTTP_PORT` 改端口并在扩展连接弹窗同步修改。
  - *`crosscheck` 差异*：确认已绘制闭合板框（无板框时扩展按器件包络估算），且扩展版本与仓库一致（协议一致性由 `eext/.../test/parity.test.ts` 保障）。
