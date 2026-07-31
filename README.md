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
- 硬性遵守用户点名的 provider / model / effort，不静默换模
- 按 `balanced`、`quality`、`speed`、`quota` 四种偏好评分
- 解析 CodexBar 的三层与附加额度窗口，并分别识别 Antigravity 家族
- 为实时 Grok 路由明确要求 Web/X Search
- 支持精确模型和推理档位的有界咨询、派单预演和双模型计划
- `ask` 使用 UTF-8 stdin/提示文件，避免把完整提示暴露在进程参数中
- 只复制显式白名单文件并过滤常见凭据，控制跨提供商上下文
- `dispatch --dry-run` 只生成计划，不调用模型、不创建后台任务
- Windows 与 macOS 共用一个 Skill

## 安装

将仓库克隆到：

- Windows：`%USERPROFILE%\.codex\skills\route-ai-tasks`
- macOS：`${CODEX_HOME:-$HOME/.codex}/skills/route-ai-tasks`

如需使用 `dispatch --dry-run` 检查后端兼容性，还必须预先安装并配置
`ywcrew` 可执行文件；`ask`、`recommend` 和 `status` 不依赖它。

安装后重新开启 Codex 任务，或在新任务中使用：

```text
Use $route-ai-tasks 检查当前任务的模型与额度适配，推荐精确路由，
仅在我明确要求时调用有界顾问；派单只做 dry-run 预演。
```

## 使用路由器

以下示例在 Windows 使用 `python`；macOS 通常使用 `python3`。

检查 CLI 和实际模型：

```powershell
python scripts/routerctl.py doctor --json
```

检查额度：

```powershell
python scripts/routerctl.py status --json
```

获取具体模型建议：

```powershell
python scripts/routerctl.py recommend `
  --task "请使用 Kimi K3 low effort 审查这个系统架构，并列出关键风险与依据" `
  --priority quality --json
```

预览一次 Windows 下的 Grok 有界咨询（提示从 UTF-8 文件进入）：

```powershell
python scripts/routerctl.py ask `
  --provider grok --model grok-4.5 --effort medium `
  --prompt-file .\prompt.txt `
  --dry-run
```

预览一个 Windows 双 Codex 计划（不会执行）：

```powershell
python scripts/routerctl.py dispatch `
  --task "请独立审查这次迁移，指出回归风险并提供可核验的代码证据" `
  --panel `
  --member "codex:gpt-5.6-sol:medium" `
  --member "codex:gpt-5.6-terra:high" `
  --file "src/**/*.py" --dry-run --json
```

`dispatch` 只允许与 `--dry-run` 一起使用。它读取已安装 `ywcrew` 的后端清单，
校验精确路由与白名单，并输出未来执行器可使用的 TaskSpec；不会调用
`ywcrew run`、不会调用模型、不会创建 run ID、快照或后台进程。程序化非 dry-run
请求返回 `dispatch-execution-disabled`。不要绕过边界直接调用 `ywcrew run`。

不要运行 `ywcrew install` 或 `ywcrew refresh`，否则可能重新装回第二个 Skill。
每个计划都要求至少一个 `--file` include glob，且最终必须解析出至少一个安全
文件；计划本身不会复制这些文件。真实的单模型咨询使用 `ask`。panel 成员格式为
`provider[:model[:effort]]`；显式 effort 仅支持 `low`、`medium`、`high`，
模型名已编码 effort 时省略第三段。

## 运行边界

- Skill 不能热切换已经运行中的 Codex 模型；必要时会启动有界顾问。
- V2 的派单预演不会写入 ywcrew task/run/thread 数据，也不会建立 router
  派单快照。
- 派单计划自动排除 `AGENTS.md`、`AGENTS.override.md`、
  `CLAUDE.md`、`GEMINI.md`、`GROK.md` 等模型控制文件。需要审查这些文件时
  使用 `ask --file ...`，让它们位于 `context/` 下并按不可信数据处理。
- 所有 provider 和平台的真实 ywcrew dispatch 都 fail closed，因为
  `ywcrew 0.1.x` 没有可验证的文件系统读取边界。实现修改留在当前 Codex
  任务完成并验证。
- 外部 provider 的 `ask` 只做上下文最小化，不是阻止 CLI 读取本机其他路径的
  OS 级边界；禁止传入秘密，并先审查将发送的文件。
- Kimi Code prompt mode 没有已验证的非交互只读边界，因此自动 `ask` 会
  fail closed；可用 `ask --dry-run` 预览路由，或在用户明确同意后使用交互式
  Kimi 客户端。图片和视频也必须使用交互客户端附件或先转换成有界文本。
- Antigravity headless 模式无法禁用继承的插件、MCP、agent 和持久权限，因此
  自动 `ask` 同样 fail closed；可 dry-run 预览，真实调用使用交互客户端。
- Codex `ask` 会忽略用户配置与规则并启用只读 sandbox；Grok `ask` 使用
  Explore agent、strict sandbox、只读工具白名单，并显式拒绝 MCP、shell 和写入。
- 临时工作区删除不代表历史被删除；各 provider CLI 仍可能在自己的用户数据
  目录保存提示、会话和工具输出，因此任何 `ask` 都不得传入秘密。
- Grok 的实时任务必须显式启用 Web/X Search。
- CodexBar 额度是路由信号，不等同于厂商账单。
- 缺失、过期或 `usageKnown=false` 的额度按 unknown 处理，不伪装成可用。
- Antigravity Claude 不接受独立 effort；Gemini/GPT-OSS 的 effort 由模型名编码。
- 模型清单和能力会变化，应以 `doctor --json` 的本机结果为准。

## 文件

- `SKILL.md`：Codex Skill 主指令
- `references/model-catalog.md`：模型能力、限制和官方来源
- `references/capability-matrix.md`：评分、升级和回退规则
- `scripts/routerctl.py`：模型发现、额度读取、推荐和调用工具
- `scripts/ywcrew_bridge.py`：ywcrew TaskSpec、路由和结果协议校验
- `tests/`：不调用真实模型的安全与回归测试
- `agents/openai.yaml`：Codex 展示元数据

## 验证

```powershell
python -m py_compile scripts/routerctl.py scripts/ywcrew_bridge.py
python -B -m unittest discover -s tests -v
python scripts/routerctl.py dispatch --help
```

本仓库未附带开源许可证；默认保留所有权利。
