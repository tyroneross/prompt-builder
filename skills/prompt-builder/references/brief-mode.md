# Brief Mode: briefs for agents and subagents

Use this instead of the full 7-step process when the prompt is a one-off brief that hands
work to another agent: a subagent dispatch, a `codex exec` or Rally task, a reviewer, a
search or research pass. The full process stays for prompts that ship inside a product or
pipeline, run many times, or need a schema and scoring.

Why a separate mode: a brief is read once by a capable model that has tools. What decides
its result is whether the receiver knows the goal, what is already known, where to look,
what it may change and when it is done. Tier tables, temperature hints and self-scores add
length without changing that. A heavy process also gets skipped.

## The brief (fill every line; write "none" rather than drop one)

```
# BRIEF: v1 | <receiver: model or agent type> | <read-only | may edit: paths>
Goal: <one sentence: the outcome and who it is for>
Why: <the decision or next step this result feeds>
Known: <facts already established, with sources; what was ruled out>
Not yet known: <the open questions the receiver must answer>
Look at: <exact paths, commands, URLs; the canonical source of truth first>
May change: <owned files or "nothing"; what must not be touched>
Done when: <checkable acceptance: tests pass, numbers cross-checked, file written>
Verify by: <how the receiver proves it: command, second method, citation>
Return: <shape and length cap; what to mark [UNVERIFIED] or [INFERRED]>
```

## Rules

1. **Goal before method.** State the outcome; let a capable receiver choose the steps.
   Add steps only where order matters or a known trap exists.
2. **Give the source of truth by name.** Point at the record, system field or file that is
   authoritative (for example "count boards from the hub's `app` field"), not a folder to
   explore. Most wrong answers come from measuring the wrong set.
3. **Hand over what you know, not your conclusion.** For a review or second opinion, give
   the evidence and the claims to test, ask it to verify each, and ask what you missed.
   A receiver handed a conclusion tends to confirm it.
4. **Numbers need a second method.** Any count or total in the result must be computed by a
   script and cross-checked another way, and the brief says so.
5. **Bound the work.** Name what it may edit, that it must not push, merge or install unless
   told, and the length of the reply. The receiver gets one turn: ask everything at once.
6. **Give each constraint its reason** in a few words; it lets the receiver handle cases
   the rule did not foresee.
7. **No vendor knobs in a brief.** Model choice and effort belong to the dispatch call or
   the routing index, not the prompt text. Do not ask a reasoning model to show its
   reasoning or to "think step by step".

## Quick check before sending

- Could a new agent with no context act on this alone?
- Is every claim it must rely on sourced, and every claim it must test marked as a claim?
- Is "done" checkable without asking you?

If a line cannot be filled, the task is not understood well enough to hand off: find out
first, or say in `Not yet known` what the receiver must find.
