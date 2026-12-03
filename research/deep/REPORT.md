# Deep-research pass: higher-ceiling techniques for `gemma-4-developer-agent`

Status: **final, 20:19 UTC** (v1 was written 20:12 UTC). Single source of truth for this pass.
Tags: **[M]** measured, source given. **[V]** verified by reading harness / ADK source. **[E]** observed in a mock
run through the real agent loop. **[S]** speculation or my estimate.
Supporting notes: `research/deep/notes/{harness_parallel,competition_evidence,skill_agents_record,literature,paper_track_writeups}.md`.
Simulation: `research/deep/sim/race_sim.py`. Dry-run logs: `research/deep/sim/dry_*.log`.

## Verdict

**Ship the current final (`final/bundle`) unchanged.** No technique found has a validated gain for 31B, and
every structural addition that has been measured in public (skills, sub-agents, retries, extra prompt blocks)
lost points. Parallel fixers and voting are a clear negative under the 12-hour budget.

**If the main session has an idle GPU slot, the one arm worth a look is `candidates/deep_envfix`** (final bundle
+ a one-call environment-repair skill; passes the validator and six mock dry-run modes). It is the only technique
with a *repeated* public leaderboard claim, but my expected gain for it is about zero (range -1.5 to +2.6 tasks of
58), a 60-minute run cannot show a gain of that size, and it raises a rules question that is the user's to decide.
I would not switch to it on the strength of one short run.

## Ranked candidates

### 1. One-call environment-repair skill (`candidates/deep_envfix`) — optional arm, built and dry-run

- Mechanism: the agent sandbox has `pytest` but not `inline_snapshot` / `dirty_equals`; tests importing them fail
  at collection, so the agent's own test runs return `ModuleNotFoundError`. A skill script writes two strict
  stand-in modules into the sandbox's site-packages and a `.pth` for `src/` layouts. One tool call.
- Evidence for:
  - [M] jnliang, "Gemma4 Envfix 020x3" (`research/deep/dl/jnliang_gemma4-envfix-020x3/`): 0.20 (12/58) on three
    consecutive submissions vs a mean of 9.41/58 over 13 submissions of the same budget-fit family without the
    skill. Self-reported; three script variants; a fourth variant with extra prompt lines scored 0.17; the
    author's best after 38 submissions is still 0.20. Their `agent.yaml` and `sampling.yaml` are byte-identical
    to ours plus the `skills:` line (same SHA-256 prefix `c4c1471e` as `deep_envfix/agent.yaml`).
  - [M] Census quoted there (muhammedidris28, LocBench-129): the reference patch fails in the stock sandbox for
    55/129 public tasks, 28 of them with `missing_module`. Corroborated by `research/evgen/evalkit/README.md`
    (gold check 74/129 -> 114/129 with an env-fix cell) and by a paper-track writeup (gold patch fails on 5 of 12
    tasks for missing deps, official harness in a Kaggle notebook).
- Evidence against / limits:
  - [V][E] Skill scripts run inside the per-task sandbox (`adk_eval_core/sandbox/base.py:201-210`); the mock
    probe shows `python3` is the per-task venv. Verification uses a fresh sandbox and the hidden scorer only
    receives the patch. So the install helps the *agent's own test runs* only. It cannot make an unpassable
    hidden test passable. If the hidden repos do not use these libraries the skill is a no-op costing one call.
  - [M] Additions lose points in the best public paired study (paper track, 114 tasks x 2 passes): BM25 locate
    skill -8.3 pts, verify protocol block -5.3, editing-rules block -3.9. [M] Running pytest does not separate
    winners in recorded runs (31% resolved with vs 42% without, `research/wf/trace_failures.md`).
  - **Integrity finding [V]:** the author's scored v3 script
    (`research/deep/dl/jnliang_bundles_extracted/58642247/`) also hard-codes three public base-commit hashes and
    tells the agent to submit a comment-only change for them. That is a per-task shortcut; it must not be
    shipped and it weakens their numbers. `deep_envfix` contains no task-specific data.
  - Rules: writing into the sandbox's site-packages from a skill is not addressed in the rule pages saved
    locally. The user should decide whether that is acceptable before this arm is ever submitted.
- What the bundle is: `final/bundle` with (a) `skills: [skills/envfix]` in `agent.yaml`, (b) a 3-line "Setup"
  block inserted before "## Workflow" in the system prompt (the author's motivation-first wording, which is the
  wording that was executed on the scorer), (c) `skills/envfix/{SKILL.md,scripts/envfix.py}` (stdlib only,
  stand-ins embedded as plain reviewed source, always exits 0 with one JSON line). Caps unchanged: 28 calls,
  6 minutes, 48 turns.
- Validation done:
  - `val/validate_bundle.py candidates/deep_envfix` -> PASS, 0 warnings; templating safe (`{}` is left alone).
  - [E] `research/deep/dryrun_skill.py` (copy of `val/dryrun.py` extended for the skill path), modes
    `happy`, `noskill`, `badargs`, `twice`, `silent`, `noedit`: all PASS. Observed: the script runs in the
    sandbox and prints `ENVFIX_DONE`; the stand-ins then import and behave strictly in a later `run_command`;
    `run_skill_script` costs exactly 1 budget unit and `load_skill` costs 0; a wrong `file_path`
    (`envfix.py`) and list-typed arguments still run; a second call is harmless; the extracted patch contains
    only the source edit (no `.adk_exec_*.py`, no stand-ins). The original `val/dryrun.py --mode happy` also
    passes on it.
  - [E] Overhead per request: 4 extra tool schemas (`list_skills`, `load_skill`, `load_skill_resource`,
    `run_skill_script`) and about 1.4k characters of generic ADK skill instructions appended to the system
    prompt, which say the model "MUST" call `load_skill` first. Expect an extra free `load_skill` step on some
    tasks.
- Expected gain [S]: central 0, range -1.5 to +2.6 tasks of 58. Time [S]: +1 to +2 LLM steps, about 5-15 s
  per task, well inside the 6-minute cap; no effect on the 12-hour risk.
- **What to look for in a real-model test** (same tasks as the final arm):
  1. First tool call is `run_skill_script` with `"status": "success"` and `ENVFIX_DONE` on at least 90% of
     tasks; never an argument-error loop; not called twice.
  2. Cost: at most +2 LLM steps and +15 s per task; first source edit not later than in the final arm by more
     than one step; no rise in empty patches.
  3. Behaviour drift: if pytest calls rise by more than two per task, count that against it (more test runs
     did not help in recorded data).
  4. On fastapi tasks, a targeted `pytest` now collects instead of failing on `inline_snapshot`.
  5. Local grading cannot show the benefit claimed by the author, because the verification sandbox is fresh.
  Decision rule: keep the final unless this arm resolves at least as many tasks with no anomaly in 1-3; even
  then the evidence is 8-12 tasks against a run-to-run SD of about 1.6 tasks per 58.

### 2. Race two fixers, first voluntary finisher wins (ParallelAgent) — feasible, expected gain about zero, not built

- Mechanism: two fixer LlmAgents under a `ParallelAgent`. The harness ends the run at the first text-only final
  event of *any* agent once `submit_patch` has been called ([V] `agent_runner.py:841-864`), so no selector is
  needed. Branches really run concurrently (asyncio TaskGroup, no client semaphore, [V] `parallel_agent.py`).
- Evidence, recorded 31B runs (`research/runs/ds_runs/runs.jsonl`, `sim/race_sim.py`):
  - [M] Two prompts on the same 46 tasks, Kaggle L4, one task at a time: 18 and 19 resolved, 16 by both, oracle
    best-of-2 = 21. Simulated race at a 6-minute cap: 19 with no slowdown, **18 at 0.8x per-stream speed, 16 at
    0.7x**, against 17 for either single agent at that cap. Mean time 257 s (0.8x) vs 251-263 s single.
  - [M] 8 configurations x 66 held-out tasks (28 pairs): first finisher beats the mean single run by +1.2 of 66
    (range -1 to +4) before any slowdown; the faster run is the correct one in 60% of discordant pairs; oracle
    best-of-2 is +6.2, best-of-3 +8.9, ideal majority-of-3 +1.0.
  - [M] Per-task solve count over those 8 runs: 26 tasks 0/8, 10 tasks 8/8, 30 in between. The headroom is real
    but it is a selection problem; extra throughput does not address it.
  - [M] Paper track ("Solved, but How Late?", 497 recorded runs): one long attempt beats any split of a fixed
    budget into retries. [M] An analyzer sub-agent scored 6/18 vs 12/18 for the single agent (p = 0.07).
- Harness blockers [V] (`notes/harness_parallel.md`):
  1. One tool-call budget, one turn budget and one wall clock for all agents and AgentTool children.
  2. Compaction is session-wide: when any branch's last prompt reaches 14,336 tokens, all branches' events are
     summarised together and every branch sees the merged summary (`apps/compaction.py`:
     `_latest_prompt_token_count` and `_events_to_compact_for_token_threshold` ignore `branch`). Single agents
     compact in about 70% of runs, so two long-running branches corrupt each other's context.
  3. File tools only reach `/workspace`; the second fixer must live in `/workspace/.alt` (excluded through
     `.git/info/exclude`), prefix every path and transplant its diff before `submit_patch`. The package is
     installed editable from `/workspace`, so tests run in the copy import the other fixer's code for src layouts.
  4. `submit_patch` snapshots `/workspace` only; a second fixer that skips the transplant submits the first
     fixer's half-finished tree and ends the run. A nudge restarts both fixers.
- Expected gain [S]: -1 to +1 task of 58; not measurable in 60 minutes.

### 3. Three independent fixers + majority vote — negative by arithmetic, not built

- [M] About 2.1x total throughput at 3 streams (main session's figure) means 0.7x per stream. [V] The run only
  ends when all branches end or one submits, so task time tends to the cap. [M] The 12-hour limit needs a mean
  near 300 s per task (`research/wf/runtime_risk.md`), so the cap must be about 4.9 minutes, i.e. 206
  single-stream seconds per fixer. [M] Resolved runs take a median of 165 s and a 75th percentile of 254 s, so
  each fixer would complete only a little over half of the runs it resolves today.
- [S] Majority-of-3 beats one fixer only when per-fixer success on a task exceeds 0.5; the halved budget pushes
  it below. [M] Even with no slowdown the ideal majority-of-3 was only +1.0 of 66 on recorded runs.
- [M] Literature (`notes/literature.md`): Agentless majority vote over 40 samples 25.7%, 32.0% with test-based
  filtering, oracle 42.0%; DEI same-agent N=3 single 15.9-21.6, judge-selected 22-24, oracle 26-29; SWE-Gym 32B
  verifier 20.6 -> 29.8 at k=8. The gains need a verifier and more samples than fit in 28 calls and 5 minutes.
- [S] The 4B result does not transfer: 4B decodes several times faster, so three fixers fit inside the cap.
  The forum comment itself was not retrievable (no forum text locally, no CLI endpoint); its author's own 31B
  best is 0.20 after 51 submissions [M, leaderboard CSV].

### 4. Deterministic localiser skill (BM25 / AST) — measured negative, not built

- [M] Paper track, 114 tasks x 2 passes, paired: BM25 locate skill **-8.3 pts**. [M] jnliang: AST + BM25-style
  locate skill scored 0.15 ("gain < the 2-3 tool-call tax"). [M] Codegraph locate-skill bundles scored 0.12
  three times, 0.17/0.13 and 0.15; the same author's skill-free single agents then scored 0.18 and 0.24.
- [M] Localisation is not the bottleneck: a gold file is opened by a median of call 2, and 60% of failures are a
  wrong edit in the right file (paper track). [V] Each executed `run_skill_script` costs one of the 28 calls.
- [M] `evgen_v24_p18` (21 `repo-tools` scripts replacing native tools): 0.17 then 0.10; one trace spent 28/28
  calls on `run_skill_script`, another had 44 consecutive invalid-argument rejections.

### 5. One-call "edit, compile, run nearest tests" skill — no public example, not built

- [M] SWE-agent ablation: lint-gated edit +3.0 pts on GPT-4 Turbo; the native `edit_file` already returns a diff
  and rejects ambiguous matches [V]. [M] Test runs do not separate winners here. [S] A new tool interface is a
  new source of malformed calls for a gain nobody has shown.

### 6. Fixer inside an AgentTool to escape compaction — idea only, not built

- [S] An AgentTool child has its own session, which would remove the lossy thoughts-only summary ([M] two
  compactions: 12% resolved) but also the protection against 32k overflow, and would hide the harness's first
  message from the fixer. No evidence either way; too large a behaviour change for a single shot.

### Not pursued on purpose

- [V] The only channel into the verifier is the patch. Adding stand-in modules to the patch itself would reach
  the hidden tests, but it would also shadow real libraries if the scorer has them, it targets the grader rather
  than the bug, and it cannot be validated. Not recommended without the hosts' explicit approval.

## Late public record and paper-track writeups (directions 3 and 4)

- Already satisfied by the final bundle: [M] `max_output_tokens` 16,384 -> 6-8k gave 23 -> 30 of 71 public tasks
  (pre-registered, official harness; overflow 11 -> 0) — ours is 8,192. [M] Thinking off costs -18.9 pts and
  `include_thoughts: false` hurt — ours is 4,096 with thoughts included. Thinking budget size 512-4,096 is noise.
- [M] sankalpsthakur, 582 paired 31B runs: thinking budget, sampling, a rank-16 LoRA and edit-repair rules show
  no detectable change in resolved count; a `timeout 20` guard fixed one hanging task 4/4 vs 0/6; asking for text
  before tool calls scored 0/24 vs 8/24. [M] 40 tool calls repeatedly ended in no-score timeouts.
- [M] Paper track: 28 calls instead of 60 costs -4.8 pts on uncapped local runs (not usable under 12 hours);
  resolved within 6 minutes is about 78% of the uncapped score; public-to-hidden transfer is about 1/5.
- Not credible: "G-HRR 18% -> 44%" and the "100% resolution" titles (no harness, task list or run count).
- Not retrievable: Adam Johnson's comment, Moran Zavdi's 1,350-evaluation study, the "1,800+ trials" post.
  Leaderboard rows only: Johnson 0.20 / 51 submissions, Zavdi 0.18 / 32. No writeup or notebook measures voting
  or ensembles on 31B.

## Files produced

| Path | What |
|---|---|
| `candidates/deep_envfix/` | Optional arm. SHA-256 prefixes: agent.yaml `c4c1471e`, sampling.yaml `571a934e`, eval_config.yaml `0e7d5382`, system.md `f31c0c3e`, SKILL.md `b97c9333`, envfix.py `934bc920` |
| `research/deep/dryrun_skill.py` | Mock dry run that exercises the skill path (modes happy, noskill, badargs, twice, probe, silent, noedit) |
| `research/deep/sim/race_sim.py` | Race / vote what-if on recorded runs |
| `research/deep/notes/*.md` | Five research notes with sources |
| `research/deep/dl/` | Downloaded notebooks (untrusted, never executed) and the extracted envfix bundle |
