# 将嘉立创 EDA 或 KiCad 接入 AI 助手（原生 MCP）

本文说明编辑器通用 MCP 的本地 `stdio` 接入步骤（终端、AI 客户端与桌面编辑器须运行在同一本机用户环境下）。若使用本仓库配套的**嘉立创“布局布线检查助手”扩展与本地枢纽桥**，请另阅 [`26-eda-link.md`](26-eda-link.md)。

## 1. 嘉立创 EDA 专业版（官方内置 CLI MCP）

1. 安装 **V4.1.60 及以上专业版桌面客户端**（网页版不支持本地桥接），打开一个可识别名称的测试工程。[客户端下载](https://lceda.cn/page/download) · [官方 CLI 与 MCP 指南](https://prodocs.easyeda.com/cn/api/guide/cli.html)
2. 终端验证连接（第一条 `value.connected` 应为 `true`，第二条列出打开的工程窗口）：
   ```sh
   lceda-pro doctor
   lceda-pro session list
   ```
   > 找不到 `lceda-pro` 时替换为可执行文件绝对路径（如 Windows 默认 `"C:\Program Files\lceda-pro\lceda-pro.exe"`）。
3. 在 AI 客户端注册服务：
   - **Codex**：`codex mcp add lceda -- lceda-pro --mcp stdio`
   - **Claude Code**（在项目目录执行）：`claude mcp add --transport stdio lceda -- lceda-pro --mcp stdio`
4. 新开会话验证：让助手通过 `lceda` MCP 列出当前打开的会话标题与 ID，与第 2 步核对一致后按 [`10-easyeda-execution.md`](10-easyeda-execution.md) 开展操作。

---

## 2. KiCad PCB 编辑器（`kicad-mcp`）

采用社区 `HackInvent/kicad-mcp v0.3.1` 通过 KiCad IPC 接口读取当前打开的 PCB（原理图可直接读 `.kicad_sch` 文本或 PDF）。

1. 安装 KiCad 10.x 与 Python ≥3.10；在 KiCad 偏好设置的插件页启用 **KiCad API**，打开一块示例 PCB 保持窗口开启。
2. 安装服务：
   ```sh
   git clone --branch v0.3.1 --depth 1 https://github.com/HackInvent/kicad-mcp.git
   cd kicad-mcp && python3 -m venv .venv && .venv/bin/python -m pip install .
   ```
   > Windows PowerShell：`py -3 -m venv .venv` 后执行 `.\.venv\Scripts\python.exe -m pip install .`。
3. 注册只读验证模式（替换为 `.venv` 内 `kicad-mcp` 的绝对路径）：
   - **Codex**：`codex mcp add kicad -- "/abs/path/kicad-mcp/.venv/bin/kicad-mcp" serve --transport stdio --read-only`
   - **Claude Code**：`claude mcp add --transport stdio kicad -- "/abs/path/kicad-mcp/.venv/bin/kicad-mcp" serve --transport stdio --read-only`
4. 新开会话调用 `get_board_info` 与 `list_footprints` 核对板名与位号；确需写操作时再移除 `--read-only` 重启服务。

---

## 3. 常见连接排错

| 现象 | 排查步骤 |
|---|---|
| 助手中找不到 MCP 服务 | 运行 `codex mcp list` 或 `claude mcp list`；Claude Code 默认按项目目录注册，须在同一目录启动。 |
| 报找不到可执行程序 | 在同一终端测试绝对路径 `--help`，用带双引号的绝对路径重新注册。 |
| 立创 `ok: true` 但 `connected: false` | 确认桌面专业版已打开具体工程窗口；多窗口时用 `session list` 指定路径。 |
| KiCad 读不到板或读错板 | 确认 PCB 编辑器已开启 API 且只开单个实例（多实例需设 `KICAD_API_SOCKET`）；重启 KiCad 后同步重启 MCP。 |
