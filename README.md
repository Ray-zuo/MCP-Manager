# MCP Installer

Windows 上的 MCP 快速安装和管理工具。用户下载 Release 里的 `mcp-installer.exe` 后，可以用交互式菜单或命令行把热门 MCP 服务写入 Codex CLI 和 Claude Code 配置。

## 功能

- 支持 Codex CLI 和 Claude Code。
- 自动选择适配方式：优先调用 `codex mcp` / `claude mcp` 官方命令，缺失时在可安全处理的位置直接写配置。
- 内置热门 MCP 清单：Filesystem、Memory、Sequential Thinking、Playwright、Context7、GitHub、Notion、Sentry、DBHub、Airtable。
- 支持 Windows 常见 PowerShell 执行策略限制：内部优先调用 `.cmd` / `.exe`，避免被 `.ps1` 拦截。
- 可检查和修复基础依赖：`doctor --fix` 会在缺少 Node.js 时尝试通过 winget 安装 Node.js LTS。
- MIT 协议。

## 快速使用

双击源码目录或 Release 包里的 `start.bat`，即可进入交互式安装器。

```powershell
mcp-installer.exe interactive
```

列出内置 MCP：

```powershell
mcp-installer.exe list
```

给 Codex 和 Claude Code 同时安装 Memory 与 Context7：

```powershell
mcp-installer.exe install memory context7 --client both
```

给 Codex 安装本地文件系统 MCP：

```powershell
mcp-installer.exe install filesystem --client codex --set MCP_FS_ROOT=C:\Users\you\Documents
```

给 Claude Code 的项目级配置安装 Playwright：

```powershell
mcp-installer.exe install playwright --client claude --scope project --project-dir C:\path\to\repo
```

移除 MCP：

```powershell
mcp-installer.exe remove memory --client both
```

查看已配置 MCP：

```powershell
mcp-installer.exe status --client both
```

检查环境：

```powershell
mcp-installer.exe doctor
mcp-installer.exe doctor --fix
```

## 配置策略

Codex:

- 优先调用 `codex mcp add/remove`。
- 如果找不到 Codex CLI，可直接写入 `%USERPROFILE%\.codex\config.toml` 的 `[mcp_servers.<name>]` 配置块。

Claude Code:

- 优先调用 `claude mcp add-json/remove`，支持 `local`、`user`、`project` scope。
- 如果找不到 Claude Code CLI，仅支持直接写项目级 `.mcp.json`。

## 开发

```powershell
python -m pip install -e .
python -m mcp_installer list
python -m unittest discover -s tests
```

构建 Windows 单文件 exe：

```powershell
.\build.ps1 -Clean
```

如果本机 PowerShell 禁止运行脚本：

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File .\build.ps1 -Clean
```

构建产物位于：

```text
dist\mcp-installer.exe
```

## 发布到 GitHub

1. 在 GitHub 创建一个空仓库，例如 `mcp-installer`。
2. 本地初始化并推送：

```powershell
git init
git add .
git commit -m "Initial release"
git branch -M main
git remote add origin https://github.com/<your-name>/mcp-installer.git
git push -u origin main
```

3. 创建版本标签后推送，GitHub Actions 会自动构建 exe 并附加到 Release：

```powershell
git tag v0.1.0
git push origin v0.1.0
```

## 参考

- Codex MCP 命令：`codex mcp --help`
- Claude Code MCP 命令：`claude mcp --help`
- Claude Code MCP 文档：https://docs.anthropic.com/en/docs/claude-code/mcp
- Codex 配置参考：https://developers.openai.com/codex/config-reference
