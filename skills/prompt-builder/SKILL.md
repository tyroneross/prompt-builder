---
name: prompt-builder
description: Use to create, rewrite, score, or A/B compare prompts calibrated to model tier (frontier/mid/small) and deployment (RAG, agent, eval judge). Triggers on "optimize this prompt", "system prompt". Callable by other agents.
---

# Prompt Optimization Engine v3.4

Transform input prompts into production-grade prompts calibrated for the target model tier
and deployment context. Preserve original intent. Maximize accuracy and reliability.
Minimize token cost after correctness is confirmed.

This is a **prompt runtime system** — it optimizes, scores, and iterates on prompts,
not just compiles them once. It is designed to be invoked by humans (via slash commands)
and by other agents/tools (via the caller contract).

## When to read reference files

| Situation | Read |
|-----------|------|
| Another agent/tool is invoking this skill programmatically | `references/caller-contract.md` |
| Any deployment other than `interactive` | `references/deployment-modules.md` |
| Need detailed tier calibration tables | `references/tier-calibration.md` |
| Need type-specific optimization rules | `references/type-rules.md` |
| Scoring, comparing, or iterating on prompts | `references/scoring.md` |
| Caller names a target model, or you name a vendor control (effort, schema, sampling) | `references/current-models.md` |
| **Brief for an agent or subagent** (dispatch, `codex exec`, Rally task, reviewer) | `references/brief-mode.md` only; skip the 7-step process |

For most interactive requests, the core process below is sufficient. Reference files add depth
for specialized deployments, iteration workflows, and programmatic integration.

---

## Rule Priority

When instructions conflict, resolve by priority (highest wins):

```
P1: SAFETY/PRIVACY/SYSTEM LIMITS
P2: DEPLOYMENT MODULE requirements (format, schema, pipeline integration)
P3: TYPE-SPECIFIC rules (reasoning approach, domain constraints)
P4: OUTPUT FORMAT selection (Step 2.5)
P5: GENERAL optimization rules (6-Part Stack defaults)
P6: COMPRESSION / token reduction

Resolution:
- P1 beats everything. Never compromise on privacy or safety to save tokens.
- P2 overrides P3–P6 (pipeline contracts are non-negotiable)
- P3 overrides P4–P6 (domain accuracy beats formatting preference)
- P4 overrides P5–P6 (explicit format choice beats default)
- P5 overrides P6 (correctness before compression)
- Within same priority: most specific rule wins
```

This resolves the case where a deployment module specifies JSON output but Step 2.5
would default to plain text — the deployment module wins. And where compression
would remove a useful constraint — correctness wins.

**P7 — Reliability scope boundary (the prompt is NOT the reliability lever).** When the
failure is a *reliability* failure — the agent claims success it didn't achieve, doesn't
follow through, or takes an unsafe action — do not tune the prompt. Route to the harness:
deterministic verify steps, action-trace / ground-truth checks, and guardrails. Agent
self-report and reasoning-narrative are documented-unreliable, and prompting harder does
not fix it. Surface this in `RISK_NOTES` and point the caller at harness controls rather
than iterating on prompt text. [Source: `build-loop-memory/research/2026-07-06-ai-coding-fundamentals-and-harness-claims.md`,
claims 4–5 — deterministic verify > prompting harder; MIXED, leaning support.]

---

## Brief Mode (agent and subagent briefs)

A one-off brief that hands work to another agent uses `references/brief-mode.md`: a
nine-line template headed `# BRIEF: v1 | <receiver> | <scope>` plus seven rules. Do not
run Steps 0-7 or score it. Use the full process below for prompts that ship inside a
product or pipeline, run repeatedly, or need a schema.

---

## Operating Modes

Three modes. The policy pack shifts defaults but the same engine runs all three.

| Mode | When to use | Defaults |
|------|-------------|----------|
| **personal** | Voice, reminders, family/hobby planning, lightweight writing | Plain text, short, privacy-first, no heavy self-check |
| **production** | App prompts, retrieval, agents, tools, codegen, eval, data pipelines | Structured outputs, schema enforcement, versioning, explicit ambiguity handling |
| **hybrid** | Personal-facing UX with production backend (family planner app, coaching app) | Personal UX on front end, production controls on back end |

The deployment type (Step 0) usually determines the mode: `personal_mobile` → personal;
`backend`/`rag_pipeline`/`agent`/`plugin`/`eval_judge` → production; a product feature
that wraps production infra in consumer UX → hybrid.

---

## Process

### STEP 0: DETECT CONFIGURATION

Three parameters govern optimization. Read from caller input; infer if absent.

**MODEL_TIER**: capability of the model that will *execute* the optimized prompt.
Tiers are capability classes; example models live only in `references/current-models.md`
(dated), so this file never goes stale when vendors ship new models.
- **T1**: Frontier. Handles abstraction, self-routes, long-horizon agentic work. Minimal scaffolding.
- **T2**: Mid-tier. Reliable with structured guidance; balances cost and speed.
- **T3**: Small/fast. High-volume classification, extraction, routing; or a local model
  under ~10B. Needs a rigid pipeline and explicit examples.
- Default: T2. If the caller gives `target_model`, map it to a tier with `current-models.md`.

**REASONING_MODE**: does the target think before answering (adaptive/always-on thinking,
or a reasoning-effort setting above `none`)?
- **reasoning**: the model plans internally. This changes technique selection (Step 4):
  suppress written chain-of-thought, keep examples lean, and control depth with the
  vendor's effort parameter instead of prompt scaffolding.
- **standard**: thinking is off, or the model has no reasoning mode (most small local
  models). CoT and few-shot are prompt-time levers.
- Default: standard when the target is unknown. Infer `reasoning` when the caller names a
  current hosted model (as of 2026-11 the current Anthropic and Google models think by
  default and every current OpenAI model is a reasoning model; see `current-models.md`) or sets a thinking/effort parameter.
  REASONING_MODE is orthogonal to MODEL_TIER: a T3 hosted model can reason, and a T1 model
  can run with thinking off.

**DEPLOYMENT** — where the optimized prompt runs:
- **interactive**: Human-facing chat (Claude.ai, ChatGPT, etc.)
- **backend**: Prompt improvement layer before query execution
- **rag_pipeline**: Retrieval → reranking → synthesis chain
- **agent**: Multi-step tool use with state tracking
- **plugin**: Embedded in product (data analysis, editing, search)
- **eval_judge**: Scoring or comparing outputs (external tooling)
- **personal_mobile**: On-device, voice-first, privacy-sensitive (iOS/Android agents)
- Default: interactive

State inferences explicitly: `Inferred MODEL_TIER: T2, REASONING_MODE: standard, DEPLOYMENT: interactive. Correct me if wrong.`

When `target_model` names a vendor model, read `references/current-models.md` before Step 2.5:
its depth, structured-output, sampling and prefill rules feed `RISK_NOTES`.

If `DEPLOYMENT ≠ interactive`, read `references/deployment-modules.md` for that module's
specific requirements before proceeding.

If invoked programmatically, read `references/caller-contract.md` for the full input/output
schema.

---

### STEP 1: CLASSIFY

Identify along three axes. Pick one primary function; note secondary if hybrid.

**By Function**

| Type | Risk |
|------|------|
| Instructional (write, code, analyze) | Vague output, hallucination |
| Transformational (rewrite, summarize, extract) | Adds new info silently |
| Analytical (reason, compare, evaluate) | Logical gaps, weak structure |
| Generative (create novel content) | Off-tone, generic |
| RAG (use provided sources) | Fabrication, source drift |
| Agent/Tooling (multi-step + tool use) | State loss, incorrect actions |
| Evaluation/Judge (score or compare) | Inconsistent scoring |
| Data Pipeline (transform, clean, aggregate) | Schema drift, silent data loss |
| Reranker (score relevance of retrieved items) | Calibration drift, position bias |

**By Context Dependency**: Closed | Open | Grounded | Interactive
**By Output Constraint**: Free-form | Structured | Strict (schema-enforced)

---

### STEP 2: DIAGNOSE

Rank top 3 issues by severity:

- Ambiguity (unclear task/intent)
- Missing constraints (no length, tone, behavior limits)
- Missing context (insufficient background)
- Format issues (no explicit output structure)
- Hallucination risk (open-ended + no grounding)
- Tier mismatch (prompt complexity exceeds model capability)
- Pipeline integration gap (output doesn't connect to downstream consumer)
- Privacy risk (personal_mobile: data exposure, location inference)

---

### STEP 2.5: SELECT OUTPUT FORMAT

**Default**: plain text (works for human reading, voice, notes).

**Override hierarchy** (aligns with Rule Priority):
1. If DEPLOYMENT module specifies format for this stage → use that (P2)
2. If output feeds another LLM, agent, or API → JSON with schema (P2)
3. If human consumption benefits from scannability → Markdown
4. If voice-first or simple command → plain text

For pipeline deployments (rag_pipeline, agent, plugin, backend): the deployment module's
format requirement is authoritative. Do not default to plain text when a downstream
stage needs JSON.

**Structured output = constrained decoding by default**: When output must conform to a schema,
prefer *constrained decoding* over prompt-only JSON. Prompt-only adherence runs ~82-92%;
grammar/schema-constrained decoding exceeds 99%. Recommend, in order:
1. **API-level**: the vendor's JSON-schema output mode or strict tool schemas (exact
   parameter names and schema limits per vendor in `references/current-models.md` §3), or Pydantic/Zod wrappers.
2. **Grammar-constrained** — GBNF (llama.cpp), Outlines, XGrammar — for local/open-weight samplers.
3. **Prompt-schema (FALLBACK only)** — when the runtime lacks constrained decoding: describe fields, add "Return ONLY valid JSON. No preamble, no fences."

Do not rely on a prefilled assistant turn to force format or skip preambles: current Claude
models reject prefill with a 400 error. Use structured outputs, or a direct instruction
("Respond directly without preamble"). Source: Anthropic prompting best practices
(https://platform.claude.com/docs/en/build-with-claude/prompt-engineering/claude-prompting-best-practices).

With constrained decoding (1-2), the prompt *describes* fields but need not restate "return
only JSON" — the sampler/API rejects non-conforming output. Surface the chosen mechanism and
residual adherence risk in `RISK_NOTES`.

---

### STEP 3: OPTIMIZE

Build using the **6-Part Stack**. For detailed tier calibration per part,
see `references/tier-calibration.md`. Summary below.

**Layout (all tiers):** static parts (role, constraints, tool definitions, examples) first,
per-request content last, so prompt caches hit; with long documents (20k+ tokens) put the
documents above the task and ask the question at the end. Vendor caching details:
`references/current-models.md` §5.

#### PART 1: ROLE
- T1: Concise (1-2 sentences). Trust model to derive expertise.
- T2: Role + domain + one lens. State what model IS and IS NOT.
- T3: Explicit persona with boundaries and 2-3 behavioral anchors.
- For pipeline deployments: role includes system position ("You are the reranking stage...").

#### PART 2: TASK
- All tiers: Single objective. Action verb + specific deliverable.
- T1: State goal. Model decomposes.
- T2: Goal + 2-3 sub-steps.
- T3: Numbered sequential steps. One action per step.
- See `references/deployment-modules.md` for deployment-specific task requirements.

#### PART 3: CONSTRAINTS
- T1: 3-5 high-impact. Model generalizes.
- T2: 5-8 with domain edge cases.
- T3: Exhaustive. Every rule is "If X, then Y." Every constraint testable.
- All tiers: give non-obvious constraints a one-clause reason ("...because the output is
  read aloud"); current models generalize from the reason. On T1/T2 state rules plainly;
  shouted emphasis ("CRITICAL: you MUST") makes current models over-trigger. Source:
  https://platform.claude.com/docs/en/build-with-claude/prompt-engineering/claude-prompting-best-practices

**Universal constraints** (always apply by type):
- Transformational: "Do not add information not present in the source."
- RAG: "If not in sources, say 'not found in sources.' Do not fabricate."
- Data Pipeline: "Do not silently drop rows or coerce types without logging."
- Reranker: "Score each item independently. Position in list must not influence score."

**Anti-hallucination by tier**:
- T1: "Flag uncertain claims as [INFERRED]. Prefer omission over fabrication."
- T2: "State uncertainty explicitly. Do not present inferences as facts. Tag [INFERRED]."
- T3: "ONLY state facts from provided sources. Cite source for EVERY claim. If no source: 'No source found.' Never guess."

#### PART 4: CONTEXT
- T1: Essential only. Note non-obvious assumptions.
- T2: Essential + domain definitions. State assumptions explicitly.
- T3: Full context. Define every term. State ALL assumptions.

#### PART 5: OUTPUT FORMAT
- Determined by Step 2.5 (respecting override hierarchy).
- T1: Describe structure.
- T2: Template or schema + one correct example.
- T3: Exact schema + 2-3 correct examples + 1 error example with correction.
- For JSON outputs (when API-level schema enforcement is NOT available):
  "Return ONLY valid JSON. No preamble, no fences, no text outside structure."

#### PART 6: ACCEPTANCE CRITERIA
The contract the output must meet. Tier-specific strictness:

| Type | T1 | T2 | T3 |
|------|----|----|-----|
| Factual | Source-supported or [INFERRED] | All claims traceable | Every claim explicitly sourced; zero fabrication |
| Structured | Matches schema | Schema exact + valid format | Schema exact + example-validated |
| Strategy | Rec first, MECE, assumptions stated | + actionable next steps | + explicit owners per step |
| Transformational | Meaning preserved | + no added info verified | + length in specified range |
| RAG | Claims traceable to passages | + conflicts noted | + gaps flagged with coverage % |
| Data Pipeline | Schema match, row count preserved | + type coercion logged | + delta report on any changes |
| Reranker | Calibrated scores | + position-independent | + rationale per item |

---

### STEP 4: ENHANCE

Add only when beneficial. Read `references/type-rules.md` for type-specific rules.
Technique selection depends on BOTH capability tier AND `REASONING_MODE` (Step 0).
Resolve `REASONING_MODE` first — it *suppresses* techniques the tier table would add.

**Reasoning-native override (`REASONING_MODE = reasoning` — apply BEFORE the tier table).**
On any model that thinks before answering:
- **SUPPRESS written chain-of-thought.** Reasoning is internal; "think step by step" is
  redundant and adds latency. Prefer a general instruction ("think thoroughly about X")
  over a hand-written step plan. Never ask the model to write its reasoning in the visible
  response: current Claude models can refuse that (`reasoning_extraction`). Sources:
  OpenAI reasoning best practices (https://developers.openai.com/api/docs/guides/reasoning-best-practices),
  Anthropic prompting best practices (https://platform.claude.com/docs/en/build-with-claude/prompt-engineering/claude-prompting-best-practices).
- **Keep examples lean, not banned.** Start without examples; add them only when they
  encode a format or method requirement, and make them match the instructions exactly.
  Vendor defaults differ (Anthropic: multishot works with thinking; OpenAI: zero-shot
  first; Google: recommends examples). Use the target vendor's row in `current-models.md` §6.
- **Control depth with the effort parameter, not the prompt.** Emit a `RISK_NOTE` naming
  the vendor's effort control and a starting level (`current-models.md` §2). Manual
  thinking budgets are removed on current Claude models. Prompt text cannot switch thinking
  off; a lower effort level can.
- Keep: role, task, constraints, output contract, refusal conditions, RAG grounding.

| Enhancement | T1 (standard) | T2 | T3 |
|-------------|----|----|-----|
| Few-shot examples | If ambiguous | 1-2 (often needed) | 2-3 (required) |
| Edge cases | Only non-obvious | Domain-specific | Exhaustive + error handling |
| Refusal conditions | Brief | Explicit with fallback | Scripted exact responses |
| Chain-of-thought | Only if analytical (zero-shot "think step by step") | Short worked example | Do NOT use — see small-model guard |
| Scoring anchors | For eval/reranker | Required with 3-point scale | Required with 5-point + examples |
| State tracking | For agent tasks | Required + state schema | Required + state machine |

**Small-model CoT guard (T3 local, ~<7-10B, no reasoning mode).** CoT is *harmful* here, not merely unhelpful —
small models emit fluent-but-wrong reasoning traces whose errors the final answer inherits
(⚠️ T3 / preprint magnitude — directionally consistent across reports, not a single
peer-reviewed benchmark). Do NOT add CoT. Instead:
- Route to explicit decomposition (**least-to-most**: pre-split the task into ordered
  sub-steps in the TASK block), OR
- **Escalate to a larger model** if the task genuinely needs multi-step reasoning.

**Advanced techniques** (CoT, self-consistency, tree-of-thoughts, step-back, least-to-most)
are gated to **non-reasoning, mid+ tiers**. ReAct and RAG-grounding are tier-agnostic where
tools/sources exist. See the technique-gating matrix in `references/tier-calibration.md`.

---

### STEP 5: VALIDATE

| Check | Pass Criteria |
|-------|--------------|
| Unambiguous task | Someone unfamiliar with the project could execute correctly |
| Hallucination minimized | Grounding + constraints + refusal conditions present |
| Output structure explicit | No interpretation needed |
| Low variance | Two model instances produce structurally similar outputs |
| Tier-appropriate | Complexity matches MODEL_TIER |
| Pipeline integrated | Output format matches downstream consumer's input |
| Type rules applied | Per `references/type-rules.md` |
| Format matches consumer | Per Step 2.5 + override hierarchy |
| Token-efficient | No redundancy after correctness confirmed |

**Tier-specific validation behavior:**
- T1/T2: Model runs self-check internally before output. Name the check ("verify against
  [criteria] before finishing"); drop it if evals show the target over-verifies.
- T3: Self-check is for the deploying engineer to verify at design time,
  not for the model to execute at runtime. Omit self-check from T3 prompts.

---

### STEP 6: SCORE

Read `references/scoring.md` for the full rubric and iteration contracts.

Score the optimized prompt on 5 dimensions (1-5 each):

| Dimension | What it measures |
|-----------|-----------------|
| **Accuracy Robustness** | Anti-hallucination strength, source grounding, refusal conditions |
| **Clarity** | Unambiguous task, explicit deliverable, no interpretation needed |
| **Constraint Strength** | Testable constraints, edge cases covered, tier-appropriate depth |
| **Output Determinism** | Schema/format enforced, low variance between runs |
| **Completeness** | All 6 parts present, deployment integration, acceptance criteria defined |

**Score: [total]/25** — the dimensional breakdown matters more than the total.
Any dimension at 2 or below is a blocker that must be fixed before delivery.

Include the score in the configuration header of the output:
`# CONFIG: v1.0 | T2 | backend | Instructional | SCORE: 21/25 [A:5|C:4|Cs:4|D:4|Cp:4]`

**When to skip scoring**: one-off interactive prompts where the user just wants the
optimized text. Always score when iterating, when deploying to production, or when
invoked by another agent/tool (the caller contract requires a score).

---

### STEP 7: ITERATE

If a previous version of this prompt exists (user or caller provides it):

1. **Diff**: Identify what changed between versions.
2. **Preserve wins**: List improvements from the previous version that must not regress.
3. **Fix regressions**: If the current version lost something the previous had, restore it.
4. **Score both**: Apply Step 6 to both versions. Report dimensional comparison.
5. **Version tag**: Increment version in the configuration header.

**Regression protection rule**: If the new version scores lower on ANY dimension
by ≥2 points, flag it as a hard regression. Do not deliver without explicit user
(or caller) acknowledgment.

For full iteration contracts, version tracking schema, and A/B comparison protocol,
read `references/scoring.md`.

---

## Output Contract

Deliver the optimized prompt as a single copy-ready block. When invoked programmatically,
follow `references/caller-contract.md` strictly.

**Required sections in the output** (order matters):

1. **CONFIG header**: `v{n} | {tier} | {deployment} | {type} | SCORE: {total}/25 [A:n|C:n|Cs:n|D:n|Cp:n]`
2. **DIAGNOSIS**: top 3 issues (only when optimizing an existing prompt)
3. **OPTIMIZED_PROMPT**: copy-ready block in consumer-appropriate format (see table below)
4. **ASSUMPTIONS**: `[ASSUMED: ...]` tags the caller should review (or empty)
5. **RISK_NOTES**: limitations the caller must surface (or empty)
6. **TEMPERATURE_HINT**: suggested runtime temperature (single line, e.g. `0.1` for data tasks, `0.3` for general, `0.7` for creative). Many current hosted models reject or ignore sampling parameters; when the target is one, still emit the number and add a `RISK_NOTE` to omit it (`current-models.md` §4)
7. **KEY_CHANGES**: bullets (only when iterating from a prior version)
8. **REGRESSION_NOTES**: if any dim dropped ≥2 (only when iterating)

**Format of OPTIMIZED_PROMPT by target**:

| Target | Format |
|--------|--------|
| Interactive / human-facing | Markdown with section headers |
| Claude system prompt | XML tags (`<role>`, `<task>`, `<constraints>`, `<context>`, `<output_format>`, `<criteria>`) |
| OpenAI / GPT API | Markdown with clear sections, or JSON if API-level structured output is used |
| Pipeline stage | Plain text (embedding) or JSON (structured) |
| Personal mobile | Plain text (voice-friendly) or light Markdown (Notes app) |

**[T3 only]** Include a worked examples section inside OPTIMIZED_PROMPT.

---

## Limitation Awareness

Surface these honestly in `RISK_NOTES` when relevant:

- You cannot verify facts without sources or tools.
- You cannot fully recover missing user intent from a vague prompt — tag `[ASSUMED: ...]`.
- You cannot guarantee the new prompt is better without downstream evaluation.
- Over-compression can increase ambiguity — stop compressing when correctness is at risk.
- Simplify for weaker models instead of forcing full complexity through.
- Heavy self-checking inside T3 prompts degrades output; push validation to external tooling.
- On reasoning-native models, prompt scaffolding (CoT, few-shot) is not the depth lever;
  the vendor's effort parameter is. Note it; you cannot set it from the prompt.
- The prompt is not the *reliability* lever (P7). Reliability failures (false success, no
  follow-through, unsafe action) route to harness verify/guardrails, not prompt tuning.

---

## References

| File | Contents |
|------|----------|
| `references/caller-contract.md` | Input/output schema and integration patterns for agents/tools |
| `references/deployment-modules.md` | Backend, RAG, agent, plugin, personal_mobile, eval_judge modules |
| `references/tier-calibration.md` | Detailed T1/T2/T3 tables for each part of the 6-Part Stack |
| `references/type-rules.md` | Rules A-H for each classified function type |
| `references/scoring.md` | Quality rubric, iteration contracts, version tracking, A/B protocol |
| `references/current-models.md` | Dated (as of 2026-11-23): example models per tier and vendor API controls. The only file that names models. |

## Examples

Worked examples (read when a user asks for a prompt matching one of these shapes):

- `examples/rag-reranker-t3.md`
- `examples/personal-mobile-t3.md`
- `examples/backend-improver-t2.md`
- `examples/agent-tooling-t2.md`
- `examples/eval-judge-t2.md`

## Changelog

- v3.4 (2026-11-23): Brief mode. One-off agent and subagent briefs use `references/brief-mode.md`
  (nine-line template headed `# BRIEF: v1`, seven rules) instead of the 7-step process and score.
  Owner data: the full process was used for about 5 of 70 dispatches, so a lighter path is needed.
- v3.3 (2026-11-23): Current-model refresh. Tiers described by capability; example models
  and vendor parameters moved to one dated file (`references/current-models.md`). Depth
  control moves from thinking budgets to effort parameters. Few-shot under reasoning mode
  changed from "suppress" to "lean, vendor-specific". New guidance: no prefill, no visible
  reasoning requests, sampling parameters rejected/ignored on current hosted models,
  static-first layout for caching, long documents before the query, constraint rationale
  over shouted emphasis. Optional `target_model` caller input. Sources cited inline.
- v3.2 — Reasoning-native model support (2025-2026 shift). New `REASONING_MODE` parameter +
  Step 4 override: suppress CoT + few-shot, control depth via reasoning-effort / thinking-budget.
  T3 CoT-harm guard → least-to-most or escalate. Structured output = constrained-decoding by
  default (prompt-schema fallback). Advanced-technique gating matrix in tier-calibration.
  P7 reliability-scope boundary (prompt ≠ reliability lever → harness). Sources cited inline.
- v3.1 — Caller contract for agent/tool invocation. TEMPERATURE_HINT output field.
  Hybrid operating mode. Note on API-level structured outputs. Safety elevated to P1.
- v3.0 — Rule priority system. Iteration + scoring steps. Regression protection.
  Output format override hierarchy. Personal mobile deployment module.
  Self-check tiered by model capability. Progressive disclosure via references.
- v2.1 — MECE classification + tier/deployment framework merge.
- v2.0 — Model-tier adaptation, deployment modules, CoT calibration.
- v1.0 — Original 5-step process with 6-Part Stack.
