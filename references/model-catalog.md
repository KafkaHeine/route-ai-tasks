# Verified model catalog

Snapshot date: **2026-07-31**. This catalog combines official documentation
with models observed from the installed CLIs. It is portable across Windows and
macOS, but the snapshot is not a promise of availability. Re-run
`routerctl.py doctor --json` after moving machines or updating a CLI.

Evidence labels:

- **Local**: observed from the installed CLI/configuration.
- **Official**: stated by the model provider.
- **Routing inference**: a conservative task-allocation judgment; not a
  provider guarantee or a controlled cross-provider benchmark.

## Contents

- [Invocation semantics](#invocation-semantics)
- [ywcrew 0.1.x dispatch planning](#ywcrew-01x-dispatch-planning)
- [Codex / ChatGPT](#codex--chatgpt)
- [Grok / SuperGrok](#grok--supergrok)
- [Kimi Code](#kimi-code)
- [Google Antigravity](#google-antigravity)
  - [Gemini family](#gemini-family)
  - [Claude family](#claude-family)
  - [`gpt-oss-120b-medium`](#gpt-oss-120b-medium)
- [Runtime availability snapshot](#runtime-availability-snapshot)

## Invocation semantics

Pass only reasoning controls that the installed provider exposes:

| Route family | Reasoning control |
|---|---|
| Codex GPT-5.6 | Pass a supported effort such as `low`, `medium`, `high`, `xhigh`, `max`, or `ultra`, subject to the exact tier discovered at runtime |
| Grok 4.5 | Pass `low`, `medium`, or `high` |
| Kimi Code | Pass the effort accepted by the selected local alias; K3 normally uses `low`, `high`, or `max` |
| Antigravity Gemini | The level is part of the exact model ID (`...-low`, `...-medium`, or `...-high`); omit a separate effort |
| Antigravity Claude | Antigravity manages Thinking internally; always omit `--effort` and never relabel the route High or Max; reject an explicitly requested Claude effort rather than silently ignoring it |
| Antigravity GPT-OSS | `medium` is part of the exact model ID; omit a separate effort |

Runtime discovery and CLI validation override this table. Start a fresh
delegate session when changing model or reasoning level.

## ywcrew 0.1.x dispatch planning

V2 uses an already installed `ywcrew` executable only to inspect compatible
backends and preview TaskSpecs. `routerctl.py dispatch --dry-run` never calls
`ywcrew run`, invokes a model, creates a run ID, copies a snapshot, or writes
ywcrew task/run/thread data. A non-dry request fails closed with
`dispatch-execution-disabled`.

Do not run `ywcrew install` or `ywcrew refresh`, because either may expose a
second user-facing Skill. Do not bypass the router with `ywcrew run`: ywcrew
0.1.x does not provide a verified filesystem-read boundary, and edit-worktree
setup can fall back to the original working tree.

Every plan requires at least one `--file` include glob. Planning excludes
model-control files such as `AGENTS.md`,
`AGENTS.override.md`, `CLAUDE.md`, `GEMINI.md`, and `GROK.md`, even when an
include glob matches them. Audit such a file with `ask --file ...`, which nests
it below `context/` and labels included files as untrusted data. Do not place a
control file at the delegated workspace root.

| Provider | Windows plan | macOS plan | Actual dispatch |
|---|---|---|---|
| Codex | Exact route and TaskSpec preview | Exact route and TaskSpec preview | Fails closed |
| Grok | Backend is not eligible for an executable plan; use bounded `ask` | Same | Fails closed |
| Kimi | Backend is not eligible; automatic `ask` also fails closed | Same | Fails closed |
| Antigravity | Backend is not eligible; automatic `ask` also fails closed | Same | Fails closed |

Codex `ask` ignores user config/rules and uses its read-only sandbox. Grok
`ask` uses the Explore agent, `dontAsk`, a strict sandbox, a read-only built-in
tool allowlist, and explicit denials for MCP, Bash, Edit, and Write. These calls
still minimize supplied context rather than proving that the whole machine is
unreadable. Kimi Code prompt mode has no verified non-interactive read-only
boundary. Antigravity headless mode cannot disable inherited plugins, MCP,
agents, and persistent permissions. V2 permits only dry-run previews for Kimi
and Antigravity `ask`.

Provider CLIs may retain transcripts, prompts, or tool output in their own user
data directories even after the temporary workspace is deleted. Never include
secrets. Panel member syntax is `provider[:model[:effort]]`; the plan preserves
each exact member route but does not execute either member.

## Codex / ChatGPT

The last observed Codex runtime exposed these GPT-5.6 tiers with a 272,000-token
harness window. The underlying API may advertise a larger envelope; route by
the value reported on the current machine.

| Local model ID | Relative profile | Best-fit tasks | Effort |
|---|---|---|---|
| `gpt-5.6-sol` | Highest capability, slowest/costliest 5.6 tier | hardest coding, architecture, security, difficult debugging, critical review, sustained agents | `high`, `xhigh`, or `max`; `ultra` only when multi-agent delegation is useful |
| `gpt-5.6-terra` | Balanced everyday tier | normal implementation, repo analysis, migrations, tests, docs, reviews | `medium` default; `high` for harder work |
| `gpt-5.6-luna` | Fastest and most affordable tier | small fixes, transformations, routine tests, bulk/repetitive tasks, latency-sensitive work | `low` or `medium` |

All three improve agentic coding and frontend design judgment over earlier
tiers. Prefer local Codex when edits, terminal commands, tests, and reproducible
verification are central.

Do not automatically select `gpt-5.5`, `gpt-5.4`, or `gpt-5.4-mini` while the
corresponding 5.6 route is available.

Primary sources:

- https://openai.com/index/gpt-5-6/
- https://developers.openai.com/api/docs/guides/latest-model

## Grok / SuperGrok

### `grok-4.5`

- **Local:** the only currently exposed Grok model.
- **Official:** frontier/default model for coding, agentic engineering,
  workflow automation, and knowledge work; 500K API context; text/image input;
  reasoning is always on with `low`, `medium`, and `high`.
- **Official speed claim:** about 80 output tokens/second. This is decode
  throughput, not a time-to-first-token or end-to-end latency guarantee.
- **Distinctive tools:** real-time X Search plus Web Search, code execution,
  function calling, and long-running Grok Build workflows.
- **Best fit:** live X/web research, technical investigation, shell-heavy
  engineering, long-horizon repo work, adversarial critique.
- **Avoid/default limits:** short extraction when a cheaper non-reasoning model
  is adequate; current facts when search is disabled; native audio/video
  generation; autonomous high-stakes decisions.
- **Effort:** `low` for simple/latency-sensitive calls, `medium` for normal
  research/data/agent work, `high` for difficult multi-step reasoning.

Its official knowledge cutoff is 2026-02-01. Search must be enabled for later
events. Treat vendor-reported benchmark strengths as directional, not proof that
it wins every coding task.

Primary sources:

- https://docs.x.ai/developers/grok-4-5
- https://docs.x.ai/developers/model-capabilities/text/reasoning
- https://docs.x.ai/developers/tools/overview
- https://x.ai/news/grok-4-5

## Kimi Code

All four aliases in the snapshot reported **262,144 tokens**. The hosted K3
model can theoretically support 1M, but this router must not assume that
entitlement until the current installed client reports it.

| Local model alias | What it is | Best-fit tasks | Important limits |
|---|---|---|---|
| `kimi-code/k3-256k` | K3 within 256K; official output quality is the same as K3 in this range while using about half the quota | Kimi default; complex Chinese synthesis; hard coding; screenshot-driven frontend; long agent work | no video input; use `low/high/max`, normally `high` |
| `kimi-code/k3` | Full K3 service alias, but capped at 256K in the snapshot | higher-quality video-assisted coding/analysis; difficult K3 work when video is present | about 2× K3-256K quota in the same range; do not assume local 1M |
| `kimi-code/kimi-for-coding` | K2.7 Code, coding-focused agent model; local metadata includes video input | routine coding, single/small-file work, tests, mechanical refactors, quota-efficient video fallback | weaker public aggregate results than K3; Thinking is always on |
| `kimi-code/kimi-for-coding-highspeed` | same K2.7 Code capability with faster generation; local metadata includes video input | latency-first coding/video fallback when response generation dominates | about 5–6× model output speed but about 3× quota; tools/tests are not accelerated |

### K3 strengths and caveats

- Official K3 material emphasizes long-horizon programming, large repos,
  terminal orchestration, complex knowledge work, and vision-in-the-loop
  frontend/game/CAD work.
- K3 is a sensible route for Chinese-heavy analysis because Kimi Code follows
  the user's language and K3 is its current flagship, but there is no official
  Chinese-specific benchmark proving cross-provider superiority. Label this a
  routing inference, not a fact.
- Public K3 benchmark results are mostly at `max`; do not attribute those
  scores to `low` or `high`.
- Preserve complete thinking/tool-call history in multi-turn work. Switching
  model or effort invalidates prompt cache and can destabilize old sessions.
- K3 may be over-proactive. Constrain write scope and require confirmation for
  consequential actions.
- Do not disable Thinking: official docs say that can route to an older model.
- The bundled `routerctl.py ask` transports text only. Image/video routing
  describes model capability, but actual media must be attached in a direct
  Kimi client or converted into bounded text by the current session.

Primary sources:

- https://www.kimi.com/code/docs/en/kimi-code/models.html
- https://www.kimi.com/blog/kimi-k3
- https://github.com/MoonshotAI/Kimi-K3
- https://huggingface.co/moonshotai/Kimi-K2.7-Code

## Google Antigravity

The last observed Antigravity runtime exposed 11 exact choices.

### Gemini family

| Local model ID | Relative profile | Best-fit tasks | Limits |
|---|---|---|---|
| `gemini-3.6-flash-low` | lowest latency/cost | small scoped fixes, tests, extraction, quick multimodal analysis | may stop exploration too early on complex work |
| `gemini-3.6-flash-medium` | default workhorse | everyday repo work, migrations, multimodal analysis, video/audio/PDF, browser/tool workflows | deepest reasoning may need High/Pro |
| `gemini-3.6-flash-high` | more reasoning and validation | cross-file implementation, difficult debugging, long tool chains, hard multimodal work | slower first token and more tool calls |
| `gemini-3.5-flash-low/medium/high` | older stable Flash family | 3.6 quota fallback, project-specific regression comparison, compatibility | 3.6 generally improves coding, token efficiency, and tool loops |
| `gemini-3.1-pro-low` | deeper Pro style with bounded effort | clear-scope architecture or creative UI concepts when latency matters | Antigravity exposes no Medium |
| `gemini-3.1-pro-high` | deepest Gemini route here | algorithms, scientific reasoning, architecture, research-to-code, complex migrations, 3D/animation/novel interactive UI | slower/Preview; Pro is not automatically better than 3.6 for ordinary agentic coding |

Gemini 3.6 Flash is the current Antigravity workhorse and officially improves
coding, knowledge work, multimodal reasoning, token use, and unwanted-edit/tool
loops over 3.5. The underlying models accept text, image, video, audio, and PDF.
Their advertised 1M envelope is not a guarantee that the Antigravity harness
will expose the entire window after tool history and compaction.

`low`, `medium`, and `high` represent relative maximum thinking depth, not
fixed token budgets. For 3.1 Pro, only Low and High are locally available.

Primary sources:

- https://antigravity.google/docs/models
- https://antigravity.google/blog/gemini-3-6-flash-in-google-antigravity
- https://ai.google.dev/gemini-api/docs/generate-content/thinking
- https://ai.google.dev/gemini-api/docs/models/gemini-3.6-flash
- https://deepmind.google/models/gemini/pro/

### Claude family

| Local model ID | Relative profile | Best-fit tasks | Limits |
|---|---|---|---|
| `claude-sonnet-4-6` | strong speed/intelligence balance | production frontend/UI polish, everyday complex coding, large-repo work, computer use, knowledge/document work | escalate only exceptionally deep refactors/planning to Opus |
| `claude-opus-4-6-thinking` | deepest Antigravity Claude option | hardest refactors, root-cause debugging, critical review, sustained agents, multi-agent coordination | slow and quota-heavy; wasteful for simple tasks |

Sonnet has unusually strong official evidence for reading context before edits,
reducing overengineering/false completion, and producing better layouts,
animations, and design. Opus is stronger for careful planning and sustained
codebase-scale reasoning.

Both support vision/PDF but not native audio/video. Antigravity controls Claude
Thinking internally and does not expose a separate effort. Omit `--effort`;
do not call either route High or Max. `thinking` in
`claude-opus-4-6-thinking` is part of the discovered model ID, not a selectable
effort.

Primary sources:

- https://www.anthropic.com/news/claude-sonnet-4-6
- https://www.anthropic.com/news/claude-opus-4-6
- https://platform.claude.com/docs/en/build-with-claude/effort

### `gpt-oss-120b-medium`

- Text-only open-weight reasoning model, hosted through Antigravity here.
- Best for bounded text reasoning, code/math, structured output, tool calling,
  and an independent second opinion.
- Not a default for visual UI, image/video/audio, or unverified factual
  retrieval. Its training data is mostly English and its knowledge cutoff is
  older than the frontier routes.
- `Medium` means balanced reasoning detail. Open weights do **not** make this
  Antigravity invocation local or private.

Primary sources:

- https://openai.com/index/introducing-gpt-oss/
- https://openai.com/index/gpt-oss-model-card/

## Runtime availability snapshot

Model IDs observed locally on 2026-07-31:

```text
Codex:
  gpt-5.6-sol
  gpt-5.6-terra
  gpt-5.6-luna

Grok:
  grok-4.5

Kimi:
  kimi-code/k3-256k
  kimi-code/k3
  kimi-code/kimi-for-coding
  kimi-code/kimi-for-coding-highspeed

Antigravity:
  gemini-3.6-flash-low
  gemini-3.6-flash-medium
  gemini-3.6-flash-high
  gemini-3.5-flash-low
  gemini-3.5-flash-medium
  gemini-3.5-flash-high
  gemini-3.1-pro-low
  gemini-3.1-pro-high
  claude-sonnet-4-6
  claude-opus-4-6-thinking
  gpt-oss-120b-medium
```

The discovery command, not this static list, is authoritative.
