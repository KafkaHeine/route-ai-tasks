# Exact-model routing matrix

Use this reference to turn task requirements into an exact model route. Read
`model-catalog.md` for evidence, limitations, and current local model IDs.

## Decision tree

```text
explicit provider/model/effort
  -> use exactly that route if available

video/audio/large multimodal input
  -> Gemini 3.6 Flash Medium
  -> Gemini 3.6 Flash High for hard reasoning
  -> direct-client Kimi K3 when Chinese/video-assisted coding is dominant
  -> K2.7 as the lower-cost/faster Kimi video fallback

live X/Twitter or current public discourse
  -> Grok 4.5 Medium with X/Web Search
  -> High for difficult long-horizon research

visual frontend/UI polish
  -> Claude Sonnet 4.6 Thinking
  -> Kimi K3-256K High for screenshot-in-the-loop frontend work
  -> Gemini 3.1 Pro High for 3D, animation, novel interaction, research-to-UI

hardest refactor/root-cause debug/critical code review/multi-agent plan
  -> GPT-5.6 Sol High/XHigh/Max when working locally in Codex
  -> Claude Opus 4.6 Thinking as an independent deep specialist
  -> Kimi K3-256K Max for Chinese-heavy or vision-assisted engineering

hard algorithm/architecture/scientific reasoning
  -> Gemini 3.1 Pro High
  -> GPT-5.6 Sol High/XHigh when repo execution matters

normal repo coding, migration, tests, tool workflow
  -> GPT-5.6 Terra Medium in Codex
  -> Gemini 3.6 Flash Medium or Claude Sonnet 4.6 as specialists
  -> Kimi K2.7 Coding for routine quota-efficient coding

small scoped latency-sensitive work
  -> GPT-5.6 Luna Low/Medium
  -> Gemini 3.6 Flash Low for multimodal or Antigravity work
  -> Kimi K2.7 Highspeed only when generation dominates tool time

dense Chinese documents or Chinese long-form synthesis
  -> Kimi K3-256K High
  -> Max for difficult cross-document reasoning

independent text-only second opinion
  -> GPT-OSS 120B Medium
```

## Scoring rubric

Score each available exact route:

- dominant capability fit: 0 to 6
- code/tool/harness fit: 0 to 3
- required modality: 0 to 3; disqualify an incompatible model
- requested quality/speed/quota preference: -2 to 4
- quota health: normal 2, unknown 1, low -3, critical disqualify
- privacy and data minimization: 0 to 2; disqualify if unsafe
- switching/context overhead: 0 to -2

Break a true tie in favor of:

1. the current Codex session for local repo work;
2. the lower reasoning level that is adequate;
3. the more quota-efficient sibling model;
4. the newer non-preview model.

Do not let benchmark deltas overrule a clear modality, tool, privacy, or
availability mismatch.

## Quality, speed, and quota modes

| Priority | Route behavior |
|---|---|
| `balanced` | Choose the lowest-cost model/effort that is reliably strong for the dominant requirement |
| `quality` | Upgrade hard work to Sol, Opus, K3 Max, Gemini Pro High, or the high effort in the winning family |
| `speed` | Prefer Luna, Gemini Flash Low/Medium, K2.7 Highspeed, or Grok Low while preserving required modalities |
| `quota` | Prefer Terra/Luna, K3-256K, K2.7 standard, or Gemini Flash; avoid Highspeed K2.7 and depth models unless necessary |

## Same-family escalation

- GPT-5.6: Luna → Terra → Sol; increase effort before jumping two tiers.
- Grok 4.5: Low → Medium → High.
- Kimi: K2.7 → K3-256K; K3 Low → High → Max. Use full K3 as the
  higher-quality video route; locally detected K2.7 also supports video as a
  speed/quota fallback. The bundled wrapper itself transports text only.
- Gemini: Flash Low → Medium → High; use 3.1 Pro High when the problem
  requires abstraction, algorithms, or creative planning rather than just more
  tool iterations.
- Claude: Sonnet → Opus only for sustained depth, critical correctness, or
  unusually difficult codebase work. Antigravity manages their internal
  Thinking effort; do not invent a numeric level.

## Quota-aware fallbacks

| Primary route | Capability-preserving fallback |
|---|---|
| GPT-5.6 Sol | Terra at a higher effort; then Grok 4.5 or Claude Opus for independent analysis |
| Grok 4.5 live research | Retrieve with browser/web tools, then Gemini 3.6 or current Codex for synthesis |
| Kimi K3-256K | K2.7 for routine code; Codex/Gemini for general work; do not use K3-256K for video |
| Gemini 3.6 | Corresponding Gemini 3.5 effort for quota/compatibility; then Kimi K3 for supported multimodal work |
| Gemini 3.1 Pro | Gemini 3.6 High for agentic coding; Sol/Opus for deep codebase reasoning |
| Claude Sonnet | Gemini 3.6 Medium for general coding or Kimi K3 for screenshot-driven frontend |
| Claude Opus | Sonnet for balanced work; Sol for local code execution; Gemini Pro for algorithms/creative planning |

For Antigravity, use the `Gemini ...` windows only for Gemini routes and the
`Claude/GPT ...` windows for Claude and GPT-OSS. A depleted family must not
incorrectly exclude the other family.

## Known anti-patterns

- “Grok is fast” is not enough to select it for autocomplete: reasoning is
  always on, so fast decode does not guarantee low time-to-first-token.
- Do not route Kimi K3 as 1M on this Mac while the installed client reports
  262,144 tokens.
- Do not treat K2.7 Highspeed as an end-to-end 6× speedup when shell, tests, or
  MCP calls dominate elapsed time.
- Do not assume `Claude ... Thinking` equals a documented High or Max setting;
  Antigravity does not expose the exact internal effort.
- Do not assume GPT-OSS is local/private because its weights are open.
- Do not use Gemini 3.5 as the default merely because it may be fast; 3.6 is
  the newer workhorse and generally needs fewer tokens/tool loops.
- Do not call any provider “best at Chinese” or “best at frontend” without
  qualifying the evidence. Use task-fit language and verify the actual output.
