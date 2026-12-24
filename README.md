# GPT-Image 2 CLI

🌃 **项目网页：** [lijinzh.github.io/gpt-image-2-cli](https://lijinzh.github.io/gpt-image-2-cli/) · 安装步骤、交互式命令生成器与示例画廊

📚 **完整文档：** [Getting Started](https://lijinzh.github.io/gpt-image-2-cli/getting-started/) · [Using](https://lijinzh.github.io/gpt-image-2-cli/using/) · [Features](https://lijinzh.github.io/gpt-image-2-cli/features/) · [Guides and Tutorials](https://lijinzh.github.io/gpt-image-2-cli/guides/) · [Developer Guide](https://lijinzh.github.io/gpt-image-2-cli/developer-guide/) · [Reference](https://lijinzh.github.io/gpt-image-2-cli/reference/)

> [!TIP]
> **复制下面这一句话给 Codex，即可自动安装和安全配置：**

```text
请从 https://github.com/Lijinzh/gpt-image-2-cli 安装并配置 gpt-image-2-cli，优先读取我本机当前的 CC-Switch Codex 供应商；先运行 gpt-image doctor 和一次不计费的 --dry-run，禁止打印、复制或保存 API Key；如果没有 CC-Switch，就指导我在本机设置 GPT_IMAGE_API_BASE 和 GPT_IMAGE_API_KEY，不要让我在聊天中粘贴 Key；验证成功后告诉我安装位置和一条可直接生成图片的命令。
```

<p align="center">
  <img src="docs/assets/icons/pixel-terminal.svg" width="58" alt="像素终端图标">
  &nbsp;&nbsp;&nbsp;
  <img src="docs/assets/icons/pixel-image.svg" width="58" alt="像素图片图标">
  &nbsp;&nbsp;&nbsp;
  <img src="docs/assets/icons/pixel-shield.svg" width="58" alt="像素安全盾牌图标">
</p>

[![CI](https://github.com/Lijinzh/gpt-image-2-cli/actions/workflows/ci.yml/badge.svg)](https://github.com/Lijinzh/gpt-image-2-cli/actions/workflows/ci.yml)
[![Release](https://github.com/Lijinzh/gpt-image-2-cli/actions/workflows/release.yml/badge.svg)](https://github.com/Lijinzh/gpt-image-2-cli/actions/workflows/release.yml)
[![Website](https://img.shields.io/badge/GitHub%20Pages-8--bit%20neon-13f4ef?style=flat-square)](https://lijinzh.github.io/gpt-image-2-cli/)

一个面向 OpenAI 兼容中转站的稳健文生图 CLI。它可以自动读取当前 CC-Switch Codex
供应商，也可以通过环境变量连接任意兼容 API。

项目重点解决旧脚本在大图生成时的几个问题：无法传入横图/竖图尺寸、等待时间太短、
返回大体积 Base64 时缺少校验、只兼容一种响应结构，以及超时后容易误重试并重复计费。

## 🕹️ 直观示例：Star Wars 像素风

<p align="center">
  <img src="docs/assets/examples/star-wars-pixel-art.png" width="860" alt="Star Wars 致敬风格的像素艺术示意图">
</p>

<p align="center"><sub>非官方 Star Wars 致敬像素风示意图，不包含官方 Logo；README 资产可通过 <code>scripts/render_readme_pixel_art.py</code> 复现。</sub></p>

用 CLI 生成属于你自己的 AI 版本：

```powershell
gpt-image generate "Star Wars 宇宙中的 16-bit 像素艺术场景：Luke Skywalker 手持蓝色光剑，与 R2-D2 站在双日落下的沙漠山脊，远处有 X-wing，复古游戏配色，无文字、无 Logo" `
  --size landscape --quality high `
  -o .\artifacts\star-wars-pixel.png
```

更多可直接尝试的提示词：

| 风格 | 提示词 |
| --- | --- |
| 赛博朋克 | `雨夜霓虹街道上的像素风机甲快递员，16-bit RPG 场景，蓝紫配色` |
| 可爱机器人 | `一只在月球泡咖啡的迷你像素机器人，掌机游戏截图风格` |
| 中国科幻 | `长城上空的像素风星舰编队，日出云海，复古街机美术` |

## 特性

- 支持 `1024x1024`、`1536x1024`、`1024x1536`，以及 `square`、`landscape`、
  `portrait` 别名。
- 默认使用 `gpt-image-2.6-flare`，支持 `quality`、`background` 和一次生成多张图片。
- 自动读取 `~/.cc-switch/cc-switch.db` 中当前 Codex 供应商，不复制、不打印 API Key。
- 也可使用 `GPT_IMAGE_API_BASE` 与 `GPT_IMAGE_API_KEY`，适合 Linux、CI 和其他用户。
- 兼容 `b64_json`、Base64 data URI、HTTP(S) URL、直接图片响应及简单 SSE 响应。
- 生成完成后用 Pillow 验证文件格式和实际像素尺寸，再原子写入目标文件。
- 显式指定尺寸时默认严格拒绝不匹配画布；可用 `--fit-output-size` 主动选择居中裁切并缩放。
- 大图请求默认允许等待 30 分钟，并在等待期间输出心跳。
- 可用 `--jsonl-progress` 将 `request_started`、`request_submitted`、`heartbeat`、
  `completed` / `failed` / `interrupted` 脱敏事件写入 stderr，便于长任务调用方持续跟踪。
- 读超时或连接中断后不会自动重试，因为服务端可能已经生成并计费。
- 仅在请求尚未提交的连接建立失败时有限重连；不会重试可能已计费的请求。
- 自动使用显式 `--proxy`、代理环境变量或启用的 Windows 系统代理；可用 `--no-proxy` 禁用。
- 可检测自身版本，并从 GitHub、Gitee、GitCode Release 中选择一致的最新版本。
- 自更新前校验固定仓库、wheel 文件名、文件大小、SHA-256、包名和包内版本。

## 安装

需要 Python 3.11+ 和 [uv](https://docs.astral.sh/uv/)。

推荐从正式 Release wheel 安装。这样 `gpt-image update` 可以确认当前工具由 `uv tool`
管理，并安全替换整个隔离环境：

```powershell
uv tool install "https://github.com/Lijinzh/gpt-image-2-cli/releases/download/v0.3.0/gpt_image_2_cli-0.3.0-py3-none-any.whl"
gpt-image --version
```

GitHub 源码安装仍然可用，但建议正式用户使用 Release wheel：

```powershell
uv tool install "git+https://github.com/Lijinzh/gpt-image-2-cli.git"
```

以上命令在 Windows PowerShell、macOS 和 Linux 的 Bash/Zsh 中均可使用。

## 自动更新

CLI 会在交互式运行 `doctor` 或 `generate` 成功后，最多每 24 小时检查一次正式 Release。
发现更新时，它会下载并完成全部安全校验，然后在当前命令退出后自动更新隔离环境，避免运行
过程中替换自己。下一次调用会直接使用新版，并显示类似提示：

```text
Verified gpt-image 0.3.0 from gitee; it will install automatically after this command exits.
```

脚本或 CI 使用 `--json` 时不会触发自动更新。如需完全关闭低频检查和自动更新，可设置
`GPT_IMAGE_DISABLE_UPDATE_CHECK=1`；仍然可以随时手动运行 `gpt-image update --check`。

只检查版本，不修改安装：

```powershell
gpt-image update --check
gpt-image update --check --json
```

检查、下载并安排在命令退出后安装最新正式版：

```powershell
gpt-image update
```

从 0.2.7 起，Windows、Linux 和 macOS 共用 `gpt-image-2.6-flare` 默认值。安装后运行
`gpt-image --version` 和 `gpt-image doctor`，确认版本以及当前供应商是否列出这个模型。
要跟随新版默认值，请移除启动环境里固定的 `GPT_IMAGE_MODEL`，并让调用脚本省略
`--model`。若供应商只支持旧模型，可显式指定 `--model gpt-image-2`。
脚本和 CI 可显式运行 `gpt-image update`，等后台安装完成并确认版本后再启动生成任务。

默认 `--source auto` 会同时检查已配置的 GitHub、Gitee、GitCode Release。它会选择可获得
的最高版本；如果同一版本在多个镜像上的 wheel 大小或 SHA-256 不一致，更新会立即停止，
不会安装任何文件。也可诊断单一源：

```powershell
gpt-image update --check --source github
gpt-image update --check --source gitee
gpt-image update --check --source gitcode
```

更新下载完成后，CLI 会依次验证：HTTPS 和固定仓库边界、预期 wheel 文件名、声明字节数、
SHA-256、wheel 内的包名与版本。验证通过才调用 `uv tool install --force` 原子重建工具环境。
如果当前副本是由系统包管理器、`pipx` 或源码虚拟环境安装，CLI 只会给出对应提示，不会擅自
修改那个环境。

从源码安装或参与开发：

```powershell
git clone https://github.com/Lijinzh/gpt-image-2-cli.git
cd gpt-image-2-cli
uv sync
uv run gpt-image --version
```

## 使用 CC-Switch

先执行不计费检查：

```powershell
gpt-image doctor
gpt-image generate "一辆未来感电动跑车，摄影棚产品照" `
  --size landscape --quality high `
  -o .\artifacts\car.png --dry-run
```

确认后生成横向大图：

```powershell
gpt-image generate "一辆未来感电动跑车，摄影棚产品照" `
  --size 1536x1024 --quality high `
  -o .\artifacts\car.png
```

CLI 默认要求服务端实际返回 `1536x1024`；如果兼容中转偶发返回其他画布，会报错且不覆盖
原文件。确实希望自动得到精确画布时，可显式选择居中裁切和高质量缩放：

```powershell
gpt-image generate "一辆未来感电动跑车，摄影棚产品照" `
  --size 1536x1024 --quality high --fit-output-size `
  -o .\artifacts\car.png
```

代理选择优先级为 `--proxy`、`HTTP_PROXY` / `HTTPS_PROXY` / `ALL_PROXY`、启用的 Windows
系统代理，最后才是直连。`gpt-image doctor --json` 会显示脱敏后的 `proxy_mode` 和代理地址。
如果需要明确覆盖或绕过：

```powershell
gpt-image doctor --proxy http://127.0.0.1:7890
gpt-image doctor --no-proxy
```

竖图：

```powershell
gpt-image generate "雨夜中的未来城市街道，电影感构图" `
  --size portrait --quality high `
  -o .\artifacts\city.png
```

从 UTF-8 文件读取长提示词：

```powershell
gpt-image generate --prompt-file .\prompt.txt `
  --size landscape -o .\artifacts\result.png
```

## 保存和切换供应商

从 0.3.0 起，可以将 API 地址、默认模型和密钥来源保存在安装目录之外。
下面的地址是示例。请使用自己的可信服务地址，常规接口地址应包含 `/v1`。

Windows 可使用当前用户的 DPAPI 加密存储。运行时按提示输入密钥，终端不会显示输入内容。

```powershell
gpt-image profile add studio --api-base https://images.example/v1 --model gpt-image-2 --store-key --activate
gpt-image doctor --json
```

Windows、Linux 和 macOS 均可通过 `--key-env` 引用本机密钥管理器提供的环境变量。
参数只填写变量名。第二个配置不会自动替换已启用的供应商。

```sh
gpt-image profile add work --api-base https://work.example/v1 --key-env WORK_IMAGE_KEY
gpt-image profile list --json
gpt-image doctor --profile work
gpt-image profile use work
gpt-image generate "纸艺天文台" --profile studio -o demo.png --dry-run
```

- `--profile` 仅作用于本次命令。否则使用已启用的配置。配置内的模型优先于
  `GPT_IMAGE_MODEL`，仍可用 `--model` 单次覆盖。
- 使用配置时不能临时改写 API 地址或 CC-Switch 数据库。凭据缺失、解密失败或连接池校验失败会直接报错。
- `profile add` 加上 `--replace` 可重设同名配置，需重新提供密钥来源。
  `profile clear` 取消默认配置并恢复环境变量和 CC-Switch 解析。
  `profile remove work` 删除未启用的本地配置，不会撤销服务端的令牌。
- 配置文件为 Windows 的 `%LOCALAPPDATA%\gpt-image-2-cli\profiles.json`、
  macOS 的 `~/Library/Application Support/gpt-image-2-cli/profiles.json` 或
  Linux 的 `$XDG_CONFIG_HOME/gpt-image-2-cli/profiles.json`（默认在 `~/.config` 下）。
  不要提交、共享或在机器间复制配置文件。换机时用新的专用密钥重新创建配置。

### 可选的本地连接池

已有可单独使用的本地 API 时，直接将其回环地址作为 `--api-base`。
需要 CLI 自动启动和验证连接池时，提供可信的 Node.js 脚本及实际 HTTPS 上游。

```powershell
gpt-image profile add pooled --api-base https://images.example/v1 --model gpt-image-2 --pool-script ./public-pool.cjs --pool-port 13002 --store-key --activate
gpt-image doctor --json
```

连接池由用户提供，须只监听 IPv4 回环地址，并将 `/v1/` 请求通过 HTTPS 转发至指定主机。
启动时 CLI 设置 `BENCH_PUBLIC_HOST`，不向子进程传递 API 密钥。脚本须自行监听配置的端口。
`GET /_health` 必须返回 JSON 字段 `host`、`port`、`pid`。CLI 校验脚本摘要、进程、
监听端口和上游主机，绕过系统代理访问回环接口。只应使用经过审查的脚本。
即使执行 `--dry-run` 也会检查或启动池。更新脚本后需审查并重新配置。

## 不使用 CC-Switch

PowerShell：

```powershell
$env:GPT_IMAGE_API_BASE = "https://relay.example/v1"
$env:GPT_IMAGE_API_KEY = "your-key"
gpt-image doctor
```

Bash：

```bash
export GPT_IMAGE_API_BASE="https://relay.example/v1"
export GPT_IMAGE_API_KEY="your-key"
gpt-image doctor
```

为了避免密钥进入 shell 历史，CLI 不提供 `--api-key` 参数。

## API Key 安全

- 仓库不包含任何真实 API Key，也不会把 Key 写入生成图片或请求元数据。
- 使用 CC-Switch 时，CLI 仅以只读方式从当前用户本机数据库读取当前 Codex 供应商；
  数据库和 Key 不会被复制到项目目录。
- 使用环境变量时，`.env` 和 `.env.*` 默认被 Git 忽略，仓库只保留占位用的
  `.env.example`。
- 错误信息会清理 Bearer Token 和当前 API Key；配置对象的调试表示也不会显示 Key。
- 每位使用者应配置自己的供应商和 Key，不要通过聊天、Issue 或提交记录共享真实 Key。

## 可靠性说明

“请求稳定”和“服务端永不失败”不是一回事。CLI 会尽量兼容常见响应、延长大图等待时间、
验证落盘文件并给出可诊断错误，但无法保证第三方中转站、上游模型或网络永远可用。

如果 POST 请求已经到达服务端后发生读超时，CLI 会明确提示“可能已经计费”，且不会自动
再次提交。确认供应商后台没有生成记录后，再由使用者决定是否重试。

长任务调用方还必须区分“执行工具暂时 yield”和“CLI 进程已经退出”。如果上层执行器返回
后台 `session_id` 或等价句柄，应持续轮询直到取得最终退出码；不能因为首次 30 秒没有退出就
重新运行生成命令。CLI 的 `--timeout` 默认是 1800 秒；特别复杂或耗时不可预测的图片可以使用
`--timeout 0` 取消读取阶段的时限。工具层的 yield 不等于 API ReadTimeout。

需要机器可读进度时，可以同时使用最终 JSON 与 JSON Lines 进度：

```powershell
gpt-image generate "一辆未来感电动跑车，摄影棚产品照" `
  --size landscape --quality high -o .\artifacts\car.png `
  --json --jsonl-progress
```

最终结果仍单独写入 stdout；进度事件写入 stderr。请求体发送完成后，事件会包含
`request_submitted=true`、`possibly_billed=true`、`automatic_retry=false`。收到 Unix
`SIGTERM` / `SIGHUP`、Windows Ctrl+Break（`SIGBREAK`）或 Ctrl+C / `KeyboardInterrupt`
时，也会输出相同的脱敏中断状态。强制终止（例如 `SIGKILL`、任务管理器结束进程或
`TerminateProcess`）无法保证最后一条提示能够输出。

部分兼容中转会在 HTTP 200 响应中包裹 `error` 对象，或忽略请求画布。CLI 会将前者按真实
错误显示，将后者在文件写入前拒绝；两种情况都不会伪装成生成成功。

## 与 Cherry Studio 的兼容依据

实现参考了 Cherry Studio 仓库在提交 `d1ffaa82cec263f7e59d7816f29b078f2da6e1f4`
附近的图像模型配置和兼容补丁，采用了以下行为：

- `gpt-image-2` 的生成尺寸包含 `1024x1024`、`1536x1024` 和 `1024x1536`。
- 对 `gpt-image-*` 兼容路由不主动发送 `response_format`；部分实现会以
  `400 Unknown parameter: 'response_format'` 拒绝它。
- 同时接受 `data[].b64_json`、Base64 data URI、HTTP(S) 图片输出，以及 Cherry 兼容的
  `message.images[].image_url.url` 结构，并在下载完成后统一验证。

本项目是独立的 Python 实现，没有复制 Cherry Studio 的大段源码。

Cherry Studio 的稳定性还来自统一的网络出口：其图像请求经 Electron `net.fetch` 发出，并由
全局代理服务把系统或自定义代理应用到 Electron 会话及 Node 网络栈。本 CLI 使用 `httpx`，
并通过 `--proxy`、代理环境变量或 Windows 系统代理实现等价的代理感知；旧版 Skill 中直接使用
`urllib` 的独立请求实现已经废弃，避免同一台机器上出现 Cherry Studio 可用而旧脚本走另一条
网络路径的情况。

## 项目结构

```text
src/gpt_image_cli/
├── cli.py          # 参数解析和命令编排
├── config.py       # 环境变量与 CC-Switch 只读配置
├── proxy.py        # 显式、环境变量与 Windows 系统代理解析
├── models.py       # 请求参数和结果数据模型
├── responses.py    # JSON、SSE、Base64 和 URL 响应解析
├── client.py       # HTTP 请求、超时和计费风险处理
├── image_io.py     # 图片验证与原子写入
├── updater.py      # Release 多源检查、完整性验证和 uv 自更新
└── errors.py       # 可安全展示的错误与退出码
```

模块按职责分开，但保持单进程、同步调用和少量依赖，便于审查 API Key 流向，也避免为小型
CLI 引入不必要的框架。

## 测试与构建

```powershell
uv run pytest
uv run ruff check .
uv build
```

维护者推送 `vX.Y.Z` 标签后，Release 工作流测试、构建并发布 wheel 和 `latest.json`。
[Sync Gitee](https://github.com/Lijinzh/gpt-image-2-cli/actions/workflows/gitee.yml)
在推送、正式发布或 Release 工作流成功后核对所有分支、标签及正式发行版，每日再检查一次。
需要补同步时可在 Actions 中选择该工作流，使用 `main` 手动运行。

同步只向前更新分支，保留已有标签和镜像独有的内容。发行包以 GitHub 公布的文件为准，
先验证清单和摘要，再补传缺失的附件并匿名下载比对。遇到分叉、标签冲突或同名附件内容不同，
请先核对两端差异。撤销或轮换授权时，只需在 Gitee 管理该仓库的专用令牌，并更新 GitHub
的 `gitee-mirror` 环境密钥 `GITEE_TOKEN`。该环境只允许 `main` 分支使用。
镜像任务失败时，GitHub 已发布的版本仍可用。

## 开源与贡献

项目使用 MIT License。欢迎提交 Issue 和 Pull Request；请勿在公开内容中粘贴真实 API
Key、供应商凭据或带鉴权参数的请求地址。开发方式见 [CONTRIBUTING.md](CONTRIBUTING.md)，
安全问题见 [SECURITY.md](SECURITY.md)。
