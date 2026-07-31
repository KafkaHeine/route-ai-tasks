# Exact-model routing matrix

Use this reference to turn task requirements into an exact model route. Read
`model-catalog.md` for evidence, limitations, and current local model IDs.

## Contents

- [Decision tree](#decision-tree)
- [Work-pattern selection](#work-pattern-selection)
- [Long-context routing](#long-context-routing)
- [Scoring rubric](#scoring-rubric)
- [Quality, speed, and quota modes](#quality-speed-and-quota-modes)
- [Same-family escalation](#same-family-escalation)
- [Quota-aware fallbacks](#quota-aware-fallbacks)
- [Known anti-patterns](#known-anti-patterns)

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
  -> Claude Sonnet 4.6 (no separate effort)
  -> Kimi K3-256K High for screenshot-in-the-loop frontend work
  -> Gemini 3.1 Pro High for 3D, animation, novel interaction, research-to-UI

hardest refactor/root-cause debug/critical code review/multi-agent plan
  -> GPT-5.6 Sol High/XHigh/Max when working locally in Codex
  -> Claude Opus 4.6 (`claude-opus-4-6-thinking`; no separate effort)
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

## Work-pattern selection

Choose the execution pattern separately from the model:

| User intent | Pattern | Guardrails |
|---|---|---|
| “Which model?”, comparison, or quota check | `status` and/or `recommend`; report only | Do not consume model quota merely because the skill triggered |
| Explicit provider/model/effort | Exact single route | Verify availability; never silently substitute; reject a requested Claude effort and offer the exact Claude model without one |
| Focused second opinion | One bounded `ask` | Give minimum context and independently verify the answer; Kimi and Antigravity automatic ask are disabled |
| Consequential architecture, security, or difficult review | At most two bounded `ask` calls or current-session collaboration | Hide one answer from the other; `plan --panel` may preview exact member routes but never executes them |
| Independent bulk work | Bounded `ask` calls or current-session collaboration | Prefer quota-efficient routes; preserve input/output association and isolate failures |
| Implementation | Current Codex session | Keep edits, commands, and validation in the current task |
| Current facts or X/Web discourse | Retrieval plus synthesis | Enable retrieval explicitly and cite original sources, not model output |

For a panel, optimize for complementary failure modes rather than two nearly
identical routes. Synthesize consensus, disagreement, evidence quality, and a
final recommendation. For batch work, split only genuinely independent items,
cap concurrency, and retry failed items individually rather than rerunning the
whole batch. Use `plan` only to inspect routes; apply the exact boundaries in
`model-catalog.md` before any external consultation.

## Long-context routing

Treat the context window reported by `doctor` as the usable upper bound; a
provider's advertised API limit is not proof that the local CLI exposes it.
Estimate instructions, selected files, tool history, and expected output
together.

- Keep local repo work in Codex when file access, commands, and tests dominate.
- Prefer Kimi K3-256K for dense Chinese material or long Chinese synthesis that
  fits its discovered window.
- Consider Grok 4.5 for long technical investigation, especially when current
  Web/X retrieval is required.
- Consider Gemini for long multimodal input when audio, video, PDF, or images
  are part of the task.
- Retrieve, chunk, or summarize when the input does not fit. Do not dump an
  entire repository or document collection into a delegate merely because its
  advertised window is large.
- Preserve enough source location metadata to verify citations and findings.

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

Treat `usageKnown=false`, missing windows, stale telemetry, and parse failures
as **unknown**, never as zero usage or full availability. Evaluate every
reported quota window, including tertiary windows, and use the most
constraining applicable window. Keep Antigravity's Gemini and Claude/GPT quota
families separate.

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
  unusually difficult codebase work. Antigravity manages Thinking internally;
  omit `--effort` and do not invent a numeric level.

## Quota-aware fallbacks

| Primary route | Capability-preserving fallback |
|---|---|
| GPT-5.6 Sol | Terra at a higher effort; then Grok 4.5 or Claude Opus for independent analysis |
| Grok 4.5 live research | On Windows use direct `ask`; otherwise retrieve with browser/web tools, then use Gemini 3.6 or current Codex for synthesis |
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
- Do not route Kimi K3 as 1M while the installed client reports 262,144 tokens.
- Do not treat K2.7 Highspeed as an end-to-end 6× speedup when shell, tests, or
  MCP calls dominate elapsed time.
- Do not assume `Claude ... Thinking` equals a documented High or Max setting;
  Antigravity does not expose the exact internal effort.
- Do not assume GPT-OSS is local/private because its weights are open.
- Do not turn a route plan into an external invocation without user
  authorization and the provider-specific safety boundary.
- Do not use Gemini 3.5 as the default merely because it may be fast; 3.6 is
  the newer workhorse and generally needs fewer tokens/tool loops.
- Do not call any provider “best at Chinese” or “best at frontend” without
  qualifying the evidence. Use task-fit language and verify the actual output.
