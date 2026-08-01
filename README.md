# route-ai-tasks

一个面向 Codex 的订阅大模型智能路由 Skill。它会根据任务能力、速度、
推理深度、模态和剩余额度，在以下本地 CLI 中选择具体模型：

- Codex / ChatGPT：GPT-5.6 Sol、Terra、Luna
- Grok / SuperGrok：Grok 4.5
- Kimi Code：K3、K3-256K、K2.7 Coding、K2.7 Coding Highspeed
- Google Antigravity：Gemini 3.6/3.5 Flash、Gemini 3.1 Pro、
  Claude Sonnet/Opus 4.6、GPT-OSS 120B

路由结果不是只选提供商，而是：

```text
provider / model / reasoning effort / quota family / fallback
```

## 主要能力

- 自动发现本机实际可用模型，避免依赖过期静态列表
- 按 `balanced`、`quality`、`speed`、`quota` 四种偏好评分
- 分别识别 Antigravity 的 Gemini 与 Claude/GPT 额度家族
- **Grok 周配额**：CodexBar 读不到 Cookie 时，回退 Grok CLI billing（SuperGrok 周包含额度 + Build/Chat 拆分）
- 为实时 Grok 路由明确要求 Web/X Search
- 支持精确模型和推理档位的只读/规划式委派
- 保留隐私边界、模态限制、同系列升级和跨系列回退规则
- **Windows 友好**：自动找 `codexbar-cli.exe`、各 CLI 的 `.exe` 路径，兼容蛇形 JSON 字段

## 安装

**macOS / Linux（Codex skills）**

```bash
git clone https://github.com/KafkaHeine/route-ai-tasks.git \
  ~/.codex/skills/route-ai-tasks
```

**Windows**

```powershell
git clone https://github.com/KafkaHeine/route-ai-tasks.git %USERPROFILE%/.codex/skills/route-ai-tasks
```

或任意目录后用 `python scripts/routerctl.py ...` 直接调用。

安装后重新开启 Codex 任务，或在新任务中使用：

```text
Use $route-ai-tasks 为当前任务选择并调用最合适的订阅模型。
```

## 使用路由器

检查 CLI 和实际模型：

```bash
python scripts/routerctl.py doctor --json
```

检查额度（Codex/Kimi/Antigravity 走 CodexBar；Grok 优先周配额）：

```bash
python scripts/routerctl.py status --json
```

获取具体模型建议：

```bash
python scripts/routerctl.py recommend \
  --task "根据截图还原一个生产级 React 页面" \
  --priority quality \
  --json
```

预览精确调用：

```bash
python scripts/routerctl.py ask \
  --provider antigravity \
  --model claude-sonnet-4-6 \
  --prompt "分析这个前端方案" \
  --dry-run
```

## 运行边界

- Skill 不能热切换已经运行中的 Codex 模型；必要时会启动独立只读顾问。
- Kimi 的自动 wrapper 只传输文本。图片和视频需要直接客户端附件，或先转换
  成有界文本。
- Grok 的实时任务必须显式启用 Web/X Search。
- CodexBar 额度是路由信号，不等同于厂商账单。
- **Grok**：`status` 在 Windows 上常需 `~/.grok/auth.json` 或 Hermes 的
  `xai-oauth` token；读到的是 **每周 SuperGrok 包含额度**（`creditUsagePercent`），
  不是 2 小时短窗。
- 模型清单和能力会变化，应以 `doctor --json` 的本机结果为准。

## 文件

- `SKILL.md`：Codex Skill 主指令
- `references/model-catalog.md`：模型能力、限制和官方来源
- `references/capability-matrix.md`：评分、升级和回退规则
- `scripts/routerctl.py`：模型发现、额度读取、推荐和调用工具
- `agents/openai.yaml`：Codex 展示元数据

## 验证

```bash
python -m py_compile scripts/routerctl.py
python scripts/routerctl.py doctor --json
python scripts/routerctl.py status --json
```

本仓库未附带开源许可证；默认保留所有权利。
