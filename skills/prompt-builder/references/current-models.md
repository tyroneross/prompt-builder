# Current Models and API Controls (as of 2026-11-23)

This is the ONLY file in the skill that names specific models or vendor API parameters.
Everything else describes tiers by capability. When models or APIs change, refresh this
file, update the date in the heading, and leave the rest of the skill alone.

Read this file when the caller names a target model (`target_model`), when you emit a
`RISK_NOTE` that names a vendor control (effort, structured outputs, sampling parameters),
or when you need an example model for a tier.

---

## 1. Tier examples

Tiers are defined by capability in `tier-calibration.md`. These are examples only.

| Tier | Capability (summary) | Anthropic | OpenAI | Google |
|------|----------------------|-----------|--------|--------|
| T1 | Frontier: abstraction, self-routing, long-horizon agentic work | Claude Fable 5.2 (`claude-fable-5-2`), Claude Opus 5.5 (`claude-opus-5-5`) | GPT-6.2 Astra (`gpt-6.2-astra`), GPT-6.2 Sol (`gpt-6.2-sol`) | Gemini 4 Carbon (`gemini-4-carbon`), Gemini 3.1 Pro (`gemini-3.1-pro-preview`) |
| T2 | Mid: reliable with structured guidance, cost/speed balance | Claude Sonnet 5.5 (`claude-sonnet-5-5`) | GPT-6.1 Terra (`gpt-6.1-terra`) | Gemini 3.8 Flash (`gemini-3.8-flash`) [UNVERIFIED tier placement] |
| T3 | Small/fast: high-volume classification, extraction, routing; or local/on-device | Claude Haiku 5.5 (`claude-haiku-5-5`) | GPT-6 Luna (`gpt-6-luna`) | Gemini 3.5 Flash-Lite (`gemini-3.5-flash-lite`) |
| T3 (local) | Open-weight models under ~10B parameters, no native reasoning mode | n/a | n/a | n/a |

Notes:
- Every current hosted model in this table is a reasoning model, so treat them as
  `REASONING_MODE = reasoning` unless the caller says thinking/reasoning is off. Terra and
  Luna also accept effort `none`; their API default is [UNVERIFIED].
  Sources: Anthropic models overview (thinking column: "Adaptive" for all four current
  models), https://platform.claude.com/docs/en/about-claude/models/overview ; OpenAI models
  page (all listed models are reasoning models), https://developers.openai.com/api/docs/models ;
  Gemini thinking page (current models default to thinking on),
  https://aistudio.google.com/docs/thinking .
- Gemini 4 Neon, Argon and Hydrogen are not tiered here: the Gemini models page does not
  assign them a Pro/Flash tier. [UNVERIFIED]
- OpenAI's models page does not use these tier names. It calls Astra the flagship, Sol
  the lower-cost option for complex work, Terra fast and efficient, and Luna built for
  focused, high-volume tasks (https://developers.openai.com/api/docs/models ,
  https://developers.openai.com/api/docs/guides/prompt-guidance). The OpenAI placements
  above follow the owner's routing lanes (Sol beside Opus, Terra beside Sonnet, Luna beside
  Haiku). [INFERRED tier placement]
- A small hosted reasoning model (T3 row) is not the same as a small local model. The T3
  chain-of-thought guard in `tier-calibration.md` targets the local row; hosted T3 models
  take depth from their effort control instead.

### Owner routing index (optional)

If the build-loop plugin is installed, its `references/model-taxonomy.json` is the routing
source of truth for which model fills which role. Resolve with
`python3 <build-loop>/scripts/model_index.py resolve --tier <T0..T5>`. Do not copy its rows
here. Its 7-rung ladder maps onto this skill's three tiers as follows [INFERRED mapping,
2026-11-23]: ladder T0-T1 -> prompt-builder T1; ladder T2-T3 -> T2; ladder T4-T5 -> T3.
Hosts without build-loop use the table above.

---

## 2. Depth control (thinking / reasoning effort)

Control reasoning depth with the API parameter, not with prompt scaffolding. Name the knob
in `RISK_NOTES` with a starting value; you cannot set it from the prompt.

| Vendor | Parameter | Values | Starting point | Source |
|--------|-----------|--------|----------------|--------|
| Anthropic | `output_config.effort` (with `thinking: {type: "adaptive"}`, the default on current models) | `low`, `medium`, `high`, `xhigh`, `max` (per-model) | Defaults: `high` on Fable 5.2 and Sonnet 5.5, `medium` on Opus 5.5 and Haiku 5.5. Run an effort sweep on your evals. | https://platform.claude.com/docs/en/build-with-claude/effort |
| OpenAI | `reasoning.effort` (Responses API) or `reasoning_effort` (Chat Completions) | model-dependent subset of `none`, `minimal`, `low`, `medium`, `high`, `xhigh`, `max` | `medium` for new integrations; effort is "a tuning knob, not the primary way to recover quality" | https://developers.openai.com/api/docs/guides/reasoning , https://developers.openai.com/api/docs/guides/prompt-guidance |
| Google | `thinking_level` in `generation_config` | model-dependent subset of `minimal`, `low`, `medium`, `high`, `xhigh` | Model default (medium or high); lower for retrieval/classification | https://aistudio.google.com/docs/thinking |

Removed or deprecated controls (do not recommend):
- Anthropic `thinking: {type: "enabled", budget_tokens: N}`: deprecated on Opus 4.6 /
  Sonnet 4.6 and returns a 400 error on Claude 4.7 and later. Use effort instead; use
  `max_tokens` as the hard ceiling. https://platform.claude.com/docs/en/build-with-claude/prompt-engineering/claude-prompting-best-practices
- Prompt text telling the model to "answer directly without thinking" does not reliably
  stop thinking at `medium` effort and above on Claude Fable 5.2 and Haiku 5.5; lower the
  effort level instead. Same source, plus
  https://platform.claude.com/docs/en/build-with-claude/prompt-engineering/prompting-claude-haiku-5-5
- Asking a current Claude model to write its reasoning in the visible response (for example
  in `<thinking>` tags) can be refused with the `reasoning_extraction` category. Keep
  reasoning in thinking blocks. https://platform.claude.com/docs/en/build-with-claude/prompt-engineering/prompting-claude-haiku-5-5

---

## 3. Structured output mechanisms

| Vendor | Mechanism | Notes | Source |
|--------|-----------|-------|--------|
| Anthropic | `output_config.format` with `type: "json_schema"`; or tools with `strict: true` | Unsupported schema features return 400: recursive schemas, `oneOf`, `not`, external `$ref`, numeric and string-length constraints; objects need `additionalProperties: false`. Forced `tool_choice` (`any` / named tool) returns 400 on Opus 5.5, Sonnet 5.5 and Fable 5.2: use `tool_choice: auto` with strict tools or structured outputs. | https://platform.claude.com/docs/en/build-with-claude/structured-outputs , https://platform.claude.com/docs/en/build-with-claude/thinking |
| OpenAI | Responses API `text.format` with `type: "json_schema"`, `strict: true`; Chat Completions `response_format` | | https://developers.openai.com/api/docs/guides/structured-outputs |
| Google | Gemini API structured output (response schema) | Google recommends it for complex JSON schemas; simple formats can be described in the prompt. | https://aistudio.google.com/docs/prompting-strategies |
| Local | GBNF (llama.cpp), Outlines, XGrammar | Grammar-constrained sampling | (unchanged from v3.2) |

Anthropic-specific: with thinking off and JSON output requested, Claude Haiku 5.5 can skip a
tool call it needs; keep adaptive thinking on for those requests, or add "The JSON output
format applies to your final answer only." https://platform.claude.com/docs/en/build-with-claude/prompt-engineering/prompting-claude-haiku-5-5

---

## 4. Sampling parameters and prefill

These affect `TEMPERATURE_HINT` and any advice that relies on a prefilled assistant turn.

- **Anthropic:** on Fable 5.2, Opus 5.5, Sonnet 5.5, Haiku 5.5 (and Opus 4.7 and later),
  non-default `temperature`, `top_p` or `top_k` return a 400 error; from API version
  `2026-10-21`, any value returns an error. Do not send them.
  https://platform.claude.com/docs/en/build-with-claude/thinking
- **Anthropic:** a prefilled final assistant turn returns a 400 error on Claude 4.6 and
  later. Replace prefill with: structured outputs for format, a "respond directly without
  preamble" instruction for preambles, or a user-turn "continue from ..." message for
  continuations. https://platform.claude.com/docs/en/build-with-claude/prompt-engineering/claude-prompting-best-practices
- **Google:** Gemini 4 and Gemini 3.6+ ignore custom `temperature`, `top_p`, `top_k`;
  earlier Gemini 3 models should keep defaults. https://aistudio.google.com/docs/prompting-strategies
- **OpenAI:** the current reasoning guides do not document `temperature` for reasoning
  models. [UNVERIFIED whether it is accepted]

When the target is one of these, still emit `TEMPERATURE_HINT` (the contract requires a
number; it applies to runtimes that accept sampling parameters), and add a `RISK_NOTE`:
"Target ignores or rejects sampling parameters; omit temperature and use the effort control."

---

## 5. Prompt layout and caching

- Static content first, dynamic content last. Anthropic caches prefixes in the order
  `tools`, `system`, `messages`; changing a level invalidates it and everything after.
  Timestamps or per-request values placed before the cache breakpoint prevent cache hits.
  Changing effort, thinking settings or `output_config.format` invalidates message-level
  cache. Minimum cacheable prefix is 512 tokens on the current Claude models.
  https://platform.claude.com/docs/en/build-with-claude/prompt-caching
- OpenAI (GPT-6.2 and later): top-level `instructions` are appended after `input`; put
  reusable instructions in a `developer` message at the start of `input` so they cache, and
  keep earlier input unchanged. https://developers.openai.com/api/docs/guides/prompt-guidance
- Long documents (20k+ tokens): put the documents first and the question or instructions
  last. Anthropic reports up to 30% better quality with the query at the end; Gemini 3
  guidance says to place specific instructions at the very end, after the context.
  https://platform.claude.com/docs/en/build-with-claude/prompt-engineering/claude-prompting-best-practices ,
  https://aistudio.google.com/docs/prompting-strategies
- Multi-turn Claude conversations: keep history append-only and pass thinking blocks back
  unchanged; editing earlier turns or rebuilding `system`/`tools` between requests
  invalidates earlier thinking blocks. Put changed instructions in the newest turn.
  https://platform.claude.com/docs/en/build-with-claude/prompt-engineering/claude-prompting-best-practices

---

## 6. Examples (few-shot) by vendor

Vendors disagree, so the default is per vendor rather than a blanket rule:

| Vendor | Guidance | Source |
|--------|----------|--------|
| Anthropic | Examples are "one of the most reliable ways to steer" format and tone; 3-5 relevant, diverse examples in `<example>` tags. Multishot examples work with thinking: present each as problem, method, expected answer. | https://platform.claude.com/docs/en/build-with-claude/prompt-engineering/claude-prompting-best-practices |
| OpenAI | Reasoning models "often don't need few-shot examples"; try zero-shot first, and keep examples closely aligned with the instructions. Newer guidance: keep examples only when they encode a requirement or fix a measured gap. | https://developers.openai.com/api/docs/guides/reasoning-best-practices , https://developers.openai.com/api/docs/guides/prompt-guidance |
| Google | "We recommend to always include few-shot examples"; too many can cause overfitting. | https://aistudio.google.com/docs/prompting-strategies |

---

## 7. Refresh checklist

When refreshing this file:
1. Re-read the vendor model lists and the prompting guides linked above.
2. Update the tables and the date in the heading.
3. Grep the rest of the skill for model names (`grep -rniE "opus|sonnet|haiku|fable|gpt-|gemini" skills/`)
   and move any hit here.
4. Run `python3 scripts/test_current_models.py` and the eval dry run.
