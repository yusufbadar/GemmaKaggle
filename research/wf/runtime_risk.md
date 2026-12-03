# Task profile and 12-hour runtime risk

Scripts (scratch, not part of any bundle):
`/private/tmp/claude-501/-Users-yusufbadar-Kaggle-Gemma/3edb665c-6ed7-454a-8a81-55196203e309/scratchpad/rt/`
`profile.py` (task profile), `describe_runs.py`, `levers.py`, `simulate_runtime_risk.py` (simulation), `sim_out.txt` (raw output).
Nothing under research/ or candidates/ was executed; it was only parsed as data.

## Bottom line

- The 12 h limit is a limit on the MEAN agent time per task: with 7.5 min vLLM start, 52 s setup per task and N=120, the run fits only if the mean is <= 304 s/task (316 s for N=116, 293 s for N=124). No cap in the 5.5-8 min range is safe unconditionally (all tasks at cap: 8 min -> 18.0 h, 6 min -> 14.0 h, 5.5 min -> 13.0 h; an unconditional guarantee needs a cap of about 4.9 min).
- Estimated P(no score) at 28 calls: 8.0 min 1-7% (V5 prompt unchanged -> new prompt), up to 14-33% under pessimistic assumptions; 7.0 min 0.1-2% (pessimistic 4-10%); 6.5 min <= 0.4% (pessimistic 1-2%); 6.0 min ~0%.
- Cost of a lower cap is small: locally resolved runs are fast (mean 202 s vs 342 s for unresolved). Solves lost relative to 8 min: 7.0 min about 0-3%, 6.5 min about 0.5-4.5%, 6.0 min about 2-6.5%, 5.5 min about 4-7.5%.
- Recommendation: `max_time_minutes: 6.5` for any bundle whose prompt differs from a leaderboard-proven one (time appetite unknown, one shot); `7` only if the prompt is Budget-Fit V5 unchanged. Do not ship 8. Keep `max_tool_calls: 28` and `thinking_budget: 4096`; the time cap is the better lever (it trims the tail of mostly-unsolved tasks; the other two touch solvable tasks).

---

## (a) Task profile (129 public tasks, comp/tasks.jsonl)

Fields present: `instance_id, repo, base_commit, patch, test_patch, problem_statement, hints_text, created_at`. There is NO `FAIL_TO_PASS` / `PASS_TO_PASS` field; test counts below are a proxy (new `def test_*` in `test_patch`).
Repos: fastapi 67, rich 48, requests 13, httpx 1.

### Problem statement length

| stat | chars | approx tokens (chars/4) |
|---|---|---|
| min | 42 | 11 |
| p10 | 75 | 19 |
| p25 | 146 | 36 |
| p50 | 418 | 104 |
| p75 | 1,000 | 250 |
| p90 | 1,801 | 450 |
| p95 | 2,665 | 666 |
| p99 | 5,041 | 1,260 |
| max | 10,095 (fastapi_14463) | 2,524 |
| mean | 804 | 201 |

Share longer than 2,000 chars 8.5%; 4,000 chars 2.3%; 8,000 chars 0.8%; none above 16,000.
Statements are PR titles/descriptions, not issue threads: 24/129 carry a PR template (`## Description`, `## Checklist`), 18/129 (14%) contain a code block, 1/129 a traceback, 2/129 name a test file path. A quarter are a bare title (<= 146 chars).

### Hints
`hints_text` is empty in 129/129 tasks (0% with hints). Expect none in the hidden set.

### Gold patch size

| metric | p25 | p50 | p75 | p90 | p95 | max | mean |
|---|---|---|---|---|---|---|---|
| files touched | 1 | 1 | 2 | 4 | 9 | 26 | 2 |
| lines added | 3 | 8 | 31 | 92 | 208 | 12,170 | 139 |
| lines deleted | 1 | 2 | 8 | 24 | 65 | 1,855 | 29 |
| changed lines (add+del) | 4 | 12 | 44 | 127 | 325 | 12,714 | 168 |
| hunks | 1 | 2 | 5 | 13 | 21 | 92 | 5 |

- Single-file fixes: 91/129 = 70.5%. More than one file: 29.5% (2 files 19, 3 files 5, 4+ files 14).
- Creates at least one new file: 11/129 = 8.5% (only-new-files: 1 task).
- Every touched file is `.py` (278 file entries, 0 non-Python).
- Changed lines <= 5: 33%; <= 10: 47%; <= 20: 63%; <= 50: 78%; <= 100: 88%.

### Tests (proxy for FAIL_TO_PASS)
New test functions added by `test_patch`: p50 1, p75 3, p90 7, p95 15, max 84. Distribution: 0 new functions (existing tests edited/parametrized) 22 tasks (17%), exactly 1: 49 (38%), 2: 20, 3-9: 27, 10+: 11 (8.5%). Test-patch files: p50 1, p90 3, max 29.

### Kind of change (title heuristics; approximate)
bug fix 81 (63%: 71 by title, 10 by body), feature 20 (15.5%), refactor/chore/perf 8 (6%), docs-titled 3 (2%, still `.py` edits), unclear 17 (13%). The data page says the pipeline excluded docs-only changes and mechanical refactors.

### Implications for the hidden private Python repos
- Same curation pipeline (commits that change `.py` logic plus `test_*.py`; statement = linked PR/issue text). Expect: terse statement, no hints, no reproduction script, a fix of about a dozen lines in one file, checked by 1-3 new tests.
- About 30% need more than one file and about 9% need a new module; a prompt that forbids creating files or assumes a single edit loses those.
- Because the statement rarely names files or tests, localisation by grep on identifiers from the title is the critical step; nothing repo-specific (fastapi/rich idioms) can be assumed.
- Pinning the full statement in the system prompt is safe for the 32,768-token window: p50 104 / p90 450 / max 2,524 tokens = 0.3% / 1.4% / 7.7% of the window. Even a statement 4x the public maximum (about 10k tokens) fits, but it would eat most of the harness compaction trigger (`token_threshold = 14,336`, HARNESS_README.md:570-574), so the p99+ tail is the only concern. Time cost is negligible: about 90% of agent time is output generation (see below) and the static prefix is covered by prefix caching. Note compaction fires about 0.87 times per task in the 28/8 runs, which is the real argument for keeping the statement somewhere compaction cannot summarise away.

---

## (b) Runtime model

### Data
`research/runs/ds_runs/runs.jsonl`: field `seconds` = agent-loop duration (max 491.6 s under a 480 s cap, so setup is excluded, consistent with HARNESS_README.md:566). Also `tool_calls, steps, first_edit_s, first_edit_step, output_tokens, resolved, compactions`.

Profile A (primary): Kaggle 4xL4, one task at a time, 31B, single agent, 28 calls / 8 min, temp 0.2: `kaggle_v19_dev2` (23), `kaggle_v19_solv23` (23), `kaggle_v20_base_all46` (46); n = 92, 37 resolved.
Profile B (cross-check): 101 local runs of the LB-0.24 bundle (v24 prompt, temp 1.0) embedded in the "One Bundle, Three Outcomes" notebook (RTX PRO 6000, three tasks at a time), with `agent_s` and `last_edit_s`; 33 resolved.
Not used for timing: `kaggle_v24_heldout66` and all other heldout66/practice runs (four at a time, 12-minute cap, mean 407-508 s; not comparable).

| Profile A, seconds | value |
|---|---|
| mean / sd | 286 / 133 |
| p10 / p25 / p50 / p75 / p90 / max | 113 / 173 / 269 / 398 / 483 / 492 |
| hit the 28-call cap | 29% |
| hit the 8-min cap | 16% (mean overshoot 5.5 s) |
| mean seconds, resolved vs unresolved | 202 vs 342 |
| share above 330 s, resolved vs unresolved | 13.5% vs 54.5% |
| output tokens per task (mean) | 8,158 (resolved 6,098; unresolved 9,543) |
| OLS seconds ~ output_tokens + steps | 0.0315 s/token (about 30 tok/s), R2 0.82; generation explains about 90% of time |
| within-task SD (v19 vs v20_base, same 46 tasks) | 99 s; between-task SD 114 s |
| per-run mean (same caps) | v19 dev2 262 s, v19 dev 331 s, v20_base 275 s |

The per-run means matter: at slowdown 1.0 and N=120 they project to 10.6 h, 12.9 h and 11.0 h. The same 28/8 bundle is inside or outside the limit depending only on which 23 tasks it gets. That is why 28/8 sits on the edge.

Profile B, agent_s: mean 240, p50 221, p90 404, max 478; resolved last edit p50 124 s, p90 245 s, max 396 s (last edit happens at about 77% of the agent time).

### Scorer accounting
T = 7.5 min + N x (52 s + mean task time). Check: mean 300 s, N=120 -> 11.86 h (N=119 -> 11.75 h, matching the observed 11.75 h run). Budget: mean <= 304.2 s (N=120), 316.5 s (N=116), 292.8 s (N=124).

Break-even multiplier x* (expected total = 12 h, N=120), where x = scorer seconds per local second:

| cap (min) | 8.0 | 7.5 | 7.0 | 6.5 | 6.0 | 5.5 |
|---|---|---|---|---|---|---|
| profile A (Kaggle L4 sequential) | 1.10 | 1.14 | 1.19 | 1.28 | 1.44 | 1.72 |
| profile B (workstation, 3 concurrent) | 1.28 | 1.32 | 1.37 | 1.46 | 1.58 | 1.84 |
| total if every task hits the cap | 18.0 h | 17.0 h | 16.0 h | 15.0 h | 14.0 h | 13.0 h |

### Slowdown factor (calibrated on leaderboard outcomes)
Method: importance sampling. Prior f ~ LogN(0, 0.20); bundle appetite b_j ~ LogN(0, 0.08) per prompt (observed spread: call-saving prompt 0.90x, v19 vs v20_base 1.08x); run noise LogN(0, 0.04); tasks bootstrapped (N draws with replacement). Likelihood: Budget-Fit V5 14 finishes, Caveman V3 6, flexo v2 8, SuperAgent V8 4 (all 28/8), LB-0.24 bundle 2 finishes + 1 timeout at 28/8 and 1 finish at 28/7.

| quantity (5% / 50% / 95%) | N=120 | N=116 | N=124 |
|---|---|---|---|
| f: scorer + hidden set vs Kaggle-L4 on public dev tasks | 0.83 / 0.92 / 1.00 | 0.88 / 0.97 / 1.06 | 0.79 / 0.87 / 0.95 |
| x for a V5-like bundle | 0.77 / 0.89 / 0.98 | 0.82 / 0.95 / 1.04 | 0.73 / 0.84 / 0.93 |
| x for a new prompt | 0.78 / 0.92 / 1.07 | 0.82 / 0.97 / 1.14 | 0.74 / 0.87 / 1.02 |
| x for the LB-0.24 (v24) bundle | 0.92 / 1.01 / 1.09 | 0.99 / 1.07 / 1.16 | 0.87 / 0.95 / 1.03 |
| k for profile B (LB-0.24 bundle, direct) | 1.13 / 1.23 / 1.33 | | |

Reading: relative to Kaggle 4xL4 sequential runs on public dev tasks the scorer is about 0.85-1.05x (it is the same hardware; the hidden tasks are, if anything, slightly quicker). Relative to the workstation rig it is about 1.15-1.35x under the 52 s setup + 7.5 min start accounting (that notebook's own 1.6-1.7x assumed 10 s setup and no start-up). Both sit inside the reported 1.0-1.7x band. Implied scorer mean at cap 8: V5-like about 263 s, new prompt about 268 s, LB-0.24 bundle 287-297 s, against the 304 s budget.

Headroom: how much more time-hungry than V5 a bundle may be before the expected total reaches 12 h (x* / 0.89, and against the 95th percentile 0.98):

| cap (min) | 8.0 | 7.5 | 7.0 | 6.5 | 6.0 | 5.5 |
|---|---|---|---|---|---|---|
| vs median | +24% | +28% | +34% | +44% | +62% | +93% |
| vs 95th percentile | +12% | +16% | +21% | +31% | +47% | +76% |

### P(total > 12 h) by cap, 28 tool calls

Base scenario (N=120, run noise 4%, bundle SD 8%):

| bundle | 8.0 | 7.5 | 7.0 | 6.5 | 6.0 | 5.5 |
|---|---|---|---|---|---|---|
| V5 prompt unchanged | 1.3% | 0.5% | 0.1% | 0.0% | 0.0% | 0.0% |
| new / edited prompt (appetite unknown) | 6.8% | 3.8% | 1.6% | 0.4% | 0.0% | 0.0% |
| heavy prompt (LB-0.24-like), profile A | 16.4% | 8.5% | 3.0% | 0.5% | 0.0% | 0.0% |
| LB-0.24 bundle, profile B direct | 33.2% | 20.8% | 9.6% | 2.0% | 0.1% | 0.0% |
| profile B, 0.95x appetite | 14.6% | 7.3% | 2.6% | 0.4% | 0.0% | 0.0% |
| profile B, 0.90x appetite | 4.4% | 1.7% | 0.4% | 0.1% | 0.0% | 0.0% |

Total hours, base scenario:

| cap | V5-like median / p90 / p99 | new prompt median / p90 / p99 |
|---|---|---|
| 8.0 | 10.61 / 11.41 / 12.01 | 10.83 / 11.87 / 12.77 |
| 7.5 | 10.45 / 11.23 / 11.81 | 10.65 / 11.66 / 12.50 |
| 7.0 | 10.28 / 11.01 / 11.55 | 10.47 / 11.42 / 12.19 |
| 6.5 | 10.10 / 10.77 / 11.27 | 10.27 / 11.14 / 11.84 |
| 6.0 | 9.88 / 10.50 / 10.96 | 10.03 / 10.82 / 11.43 |
| 5.5 | 9.62 / 10.17 / 10.57 | 9.76 / 10.44 / 10.96 |

Sensitivity, new / edited prompt:

| scenario | 8.0 | 7.5 | 7.0 | 6.5 | 6.0 | 5.5 |
|---|---|---|---|---|---|---|
| base | 6.8% | 3.8% | 1.6% | 0.4% | 0.0% | 0.0% |
| N = 116 | 6.5% | 3.3% | 1.1% | 0.1% | 0.0% | 0.0% |
| N = 124 | 7.6% | 4.6% | 2.1% | 0.6% | 0.1% | 0.0% |
| run noise 2% | 7.5% | 4.1% | 1.7% | 0.4% | 0.0% | 0.0% |
| run noise 7% | 6.2% | 3.7% | 1.7% | 0.5% | 0.0% | 0.0% |
| survivorship: finishes weighted 0.5 | 10.1% | 5.9% | 2.6% | 0.6% | 0.0% | 0.0% |
| survivorship: finishes weighted 0.25 | 14.2% | 8.8% | 4.3% | 1.2% | 0.1% | 0.0% |
| bundle SD 12% | 10.1% | 6.8% | 3.7% | 1.3% | 0.2% | 0.0% |
| prior on f twice as wide | 6.4% | 3.5% | 1.4% | 0.3% | 0.0% | 0.0% |
| fixed hidden set (within-task noise only) | 7.8% | 4.3% | 1.9% | 0.4% | 0.0% | 0.0% |

Sensitivity, V5 prompt unchanged: 8.0 min 0.9-5.6%; 7.5 min 0.3-2.5%; 7.0 min 0.0-0.7%; 6.5 min <= 0.1%.

Why the survivorship rows matter: the public draw census lists only scored versions, so "V5 finished 14 times" cannot see V5 timeouts. The one documented timeout exists only because its author wrote a notebook about it.

Consistency with observations: 28/7 finished once (model: 90-97% finish); 28/8 LB-0.24 bundle 1 of 3 timed out (model 16-33%); 40/8 and 50/15 timed out (40 calls lets the 29% of tasks that stop at the 28-call cap run on toward the time cap; the local 40-call runs were four-at-a-time, so their absolute means are not comparable and were not used).

### Cost of each cap in lost solves

Share of locally resolved runs that would be cut, scaled to scorer speed (posterior x). "Upper" counts every resolved run still running at the cap as lost. That overstates it: the harness grades the working tree through the fallback diff, so only runs whose decisive edit comes after the cap are lost.

| cap (min) | A upper (x*seconds > cap) | A lower (x*first_edit_s > cap) | B upper (k*agent_s > cap) | B best (k*last_edit_s > cap) | B best, relative to 8 min |
|---|---|---|---|---|---|
| 8.0 | 1.1% | 0.0% | 1.9% | 1.9% | 0 |
| 7.5 | 2.7% | 0.2% | 3.5% | 3.1% | -1.2% |
| 7.0 | 5.0% | 0.6% | 7.2% | 4.7% | -2.8% |
| 6.5 | 6.9% | 1.3% | 13.5% | 6.3% | -4.4% |
| 6.0 | 8.3% | 2.1% | 17.5% | 8.3% | -6.4% |
| 5.5 | 10.1% | 2.6% | 18.7% | 9.2% | -7.3% |

Raw (unscaled) profile A: 3 of 37 resolved runs exceeded 360 s (8.1%), the same 3 exceeded 450 s, 1 exceeded 470 s; 5 of 37 exceeded 330 s. On a 10/58 baseline, 4.4% is 0.44 of a task.

### Expected relative score = (1 - P_timeout) x (1 - loss), finished 8-min run = 1.00

Conservative loss (profile B best column, relative to 8 min):

| cap | V5 unchanged | new prompt, base | new prompt, survivorship 0.5 | new prompt, survivorship 0.25 | heavy prompt (B direct) |
|---|---|---|---|---|---|
| 8.0 | 0.987 | 0.932 | 0.899 | 0.858 | 0.668 |
| 7.5 | 0.983 | 0.950 | 0.930 | 0.901 | 0.782 |
| 7.0 | 0.971 | 0.956 | 0.947 | 0.930 | 0.879 |
| 6.5 | 0.956 | 0.952 | 0.950 | 0.945 | 0.936 |
| 6.0 | 0.936 | 0.936 | 0.936 | 0.935 | 0.935 |
| 5.5 | 0.927 | 0.927 | 0.927 | 0.927 | 0.927 |

With the optimistic loss (profile A, last-edit proxy: 0 / 0 / 0.1 / 0.4 / 1.7 / 4.3%) the same table peaks at 6.5 min for a new prompt (0.992) and at 7.0 min for V5 unchanged (0.998).

Reading: for a new prompt 6.5 and 7.0 are within 1% of each other in expectation in every scenario, and 8.0 is worse than both in every scenario. 6.5 has the smaller downside (worst row 0.936 vs 0.879 at 7.0 and 0.668 at 8.0). With one submission and an unmeasured prompt, the low-variance choice is 6.5. Mean score differences of this size (< 0.5 task) are far below the run-to-run SD of 1.56 tasks, whereas a timeout costs all 10.

### Other levers

Simulated on profile A, base posterior, new prompt:

| lever | time change | P(timeout) with an 8.0 / 7.0 / 6.5 min cap | exposure of solves |
|---|---|---|---|
| none (28 calls, thinking 4096) | 0 | 6.8% / 1.6% / 0.4% | see loss table |
| time cap 8 -> 7.0 alone | -4.1% | 1.6% | 0.6-5% of resolved runs |
| time cap 8 -> 6.5 alone | -6.6% | 0.4% | 1.3-7% of resolved runs |
| max_tool_calls 28 -> 24 | -6.4% | 1.8% / 0.1% / 0.0% | 30% of resolved runs used more than 24 calls (5.4% first edited after step 24) |
| max_tool_calls 28 -> 20 | -15% | 0.2% / 0.0% / 0.0% | 43% of resolved runs used more than 20 calls |
| thinking_budget 4096 -> 2048 (max_output 4096) | about -7% (v31 vs v30, 433 vs 464 s, both 33/66 resolved; one draw, 40 calls, 4 concurrent, temp 1.0) | 1.8% / 0.2% / 0.0% | unknown on the scorer; the only scored bundles with a reduced budget (1024, 40 calls / 6 min) drew 0.12 and 0.10 |

- Time is generation: about 30 output tokens/s, 8.2k output tokens per task, 313 per model step. Unresolved runs generate 56% more tokens than resolved ones. So thinking budget is the physically strongest lever, but every scored bundle near 0.17 uses 4096 and it changes behaviour on every task, including the solvable ones.
- Lowering `max_tool_calls` buys the same time as the cap at four to five times the exposure of solved runs. Keep 28.
- The time cap only truncates the slow tail, which is 4:1 unresolved, and edits already made still count. It is the cheapest lever and the only one with direct scorer evidence (the LB-0.24 bundle at 28/7 finished and scored 0.15, one draw; a 6-minute public bundle exists but its score was not verified here).
- Free time savings that do not touch solvable tasks: a prompt that stops after the edit is verified instead of continuing to the call cap (the call-saving prompt was 10% faster and resolved 36 vs 33 locally, though it drew 0.12 once on the LB).

### Recommendation
1. `max_time_minutes: 6.5` if the shipped prompt is new or meaningfully edited (floats are accepted: `swegemma/config.py:107` `max_time_minutes: int | float | None`). P(no score) about 0.4% (range 0.1-2%), cost about 0.5-4.5% of solves.
2. `max_time_minutes: 7` only if the prompt is Budget-Fit V5 unchanged. P(no score) about 0.1% (range 0-0.7%).
3. Never 8 (1-7% base, up to 14-33% pessimistic, for no measurable gain) and never more than 28 calls.
4. Keep `max_tool_calls: 28`, `thinking_budget: 4096`, `max_output_tokens: 8192`, `timeout_seconds: 240`.
5. If the prompt states the budget in words, make it match the cap (the harness appends the real budget; a mismatch was flagged in the timeout notebook).

### Caveats
- No run of the real model was possible; every number is a projection from 92 + 101 local runs on public fastapi/rich/requests tasks. Hidden-set differences are absorbed into f only through leaderboard outcomes.
- The calibration evidence contains exactly one documented timeout at 28/8; the posterior is driven by the prior on bundle spread and by how much the finishes are discounted for survivorship (shown above).
- Profile A censors 16% of runs at the local 8-min cap; they were assigned a latent 600 s. This only matters for x < 1 and makes lower caps look slightly less effective, i.e. it is conservative.
- A lower cap also changes the budget text the model sees; behavioural effects of that are not modelled.
- Loss estimates use `first_edit_s` (lower bound) and `last_edit_s` from a different bundle (best); neither is the shipped prompt.
