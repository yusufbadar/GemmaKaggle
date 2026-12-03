# How 31B single agents fail and where the time goes (from real run records)

All numbers recomputed from downloaded data with `python -I`; nothing downloaded was executed.

## 0. Sources and what each one is worth

| Source | What it is | Use |
|---|---|---|
| `research/runs/ds_runs/runs.jsonl` (1,514 rows, 29 runs) | Per-task records from the official harness on Kaggle 4xL4, 31B model. Fields: resolved, tool_calls, seconds, steps (LLM calls), first_edit_s, first_edit_step, calls_by_kind, output_tokens, compactions, empty_patch | Primary evidence |
| -> `kaggle_v20_base_all46` (46 rows) | **Budget-Fit V5 itself**: `agents/v20_base/prompts/system.md` is byte-identical to `candidates/budget_fit_v5_c9829b6a/prompts/system.md`; T 0.2, 28 calls, 8 min, 9 tools, one task at a time | Best proxy for our bundle |
| -> `kaggle_v19_dev2` + `kaggle_v19_solv23` (46 rows) | The v24 / "LB 0.24" prompt (v19 prompt == v24 prompt == `candidates/gemmaruns_v24_lb024_single_draw`) at T 0.2, 28 calls, 8 min, 6 tools, sequential | Second proxy |
| **CORE = the 92 rows above** | 31B, single agent, 28 calls / 8 min / T 0.2 / thinking 4096 / sequential, no adapter | Used for every "CORE" number below |
| v24_heldout66, v25_* rows | 4 tasks at a time, 12-minute cap, no steps/tokens/kinds recorded | Durations NOT comparable to the scorer; outcome mix only |
| `research/runs/txt/alexust.txt` embedded CSV (202 rows) | 101 tasks x 2 bundles of the exact LB-0.24 bundle (28/8, T 1.0), RTX PRO 6000, 3 tasks at a time; has `last_edit_s` | Cap what-ifs, last-edit timing |
| `research/evgen/p7/*evidence*/traces` (2 ATIF traces, httpx_3672) | Custom-skill "patchsmith" agent, not Budget-Fit | Per-step timing, anecdote |
| `research/runs/txt/evgen33.txt` | Narrated trace findings from 33 experiments | Pathology anecdotes with counts |

Caveat: CORE tasks are the 46 public tasks whose gold patch passes in the participant sandbox (fastapi, rich). They resolve at 40%, the hidden set at ~17%. Hidden tasks will look more like the UNRESOLVED rows here, so the unresolved distributions are the ones to plan with.

Harness facts confirmed in source (`swegemma/harness/agent_runner.py`, `tools/base.py`, `tools/execution.py`):
- The time cap is a hard `asyncio.timeout(max_time_minutes*60)`; the working tree is then diffed anyway. Observed durations at the cap: 482.1-491.6 s (cap + 2 to 12 s teardown).
- Tool calls after the 28th counted call return a budget error; `submit_patch` and `get_status` are free and still work.
- After `submit_patch` the session ends only when the model emits a text-only turn. A model that keeps calling `submit_patch` runs until `max_turns`.
- `budget_warning` is attached to every tool response once 10 or fewer calls remain (from call 18 of 28).
- `run_command` timeout = min(`timeout_seconds`, remaining session time). Two hung commands at 240 s consume a whole 8-minute session.

## 1. Outcome mix (CORE, n=92)

| Outcome | CORE | Budget-Fit V5 (v20_base, n=46) | v24 prompt T0.2 (v19, n=46) |
|---|---|---|---|
| Resolved | 37 (40.2%) | 18 (39.1%) | 19 (41.3%) |
| Non-empty but wrong patch | 44 (47.8%) | 25 (54.3%) | 19 (41.3%) |
| Empty patch | 11 (12.0%) | 3 (6.5%) | 8 (17.4%) |
| Time cap hit (>= 480 s) | 15 (16.3%) | 6 (13.0%) | 9 (19.6%) |
| Within 20 s of the time cap (>= 460 s) | 18 (19.6%), 3 resolved, 7 empty | 7 (15.2%) | 11 (23.9%) |
| Tool-call cap hit (28) | 27 (29.3%), 4 resolved | 15 (32.6%), 2 resolved | 12 (26.1%), 2 resolved |
| Both caps | 5 | 3 | 2 |

How the session ended x outcome (CORE):

| Ending | Resolved | Wrong | Empty | Resolve rate |
|---|---|---|---|---|
| Voluntary stop (neither cap) | 31 | 21 | 0 | 60% |
| Call cap only | 3 | 15 | 4 | 14% |
| Time cap only (>= 460 s) | 2 | 5 | 6 | 15% |
| Both caps | 1 | 3 | 1 | 20% |

84% of all resolves (31/37) come from runs that stop on their own. A run that reaches either cap resolves about 15% of the time.

Other 31B 28-call records (not sequential, for outcome mix only): v24 heldout66 (T 1.0): 23/66 resolved, 32 wrong, 11 empty, 35/66 at the call cap (6 resolved). alexust `public_8min` (n=101): 33 resolved, 54 at the call cap (11 resolved), 4 never edited.

Wall-time share by outcome (CORE): resolved 40% of tasks / 28% of time; wrong non-empty 48% / 55%; empty 12% / 16%. The 20% of tasks within 20 s of the time cap consume 33% of all wall time and yield 3 of 37 resolves.

## 2. Tool calls and wall-clock per task (CORE)

| | n | mean | median | p75 | p90 | max |
|---|---|---|---|---|---|---|
| Tool calls, all | 92 | 21.1 | 23.5 | 28 | 28 | 28 |
| Tool calls, resolved | 37 | 19.3 | 18 | 25 | 27.4 | 28 |
| Tool calls, unresolved | 55 | 22.4 | 26 | 28 | 28 | 28 |
| Seconds, all | 92 | 285.9 | 268.9 | 397.5 | 483.0 | 491.6 |
| Seconds, resolved | 37 | 202.4 | 165.1 | 253.8 | 340.7 | 485.1 |
| Seconds, unresolved | 55 | 342.0 | 356.8 | 471.4 | 485.0 | 491.6 |
| Seconds, wrong non-empty | 44 | 329.5 | 347.2 | 418.9 | 487.2 | 491.6 |
| Seconds, empty | 11 | 391.9 | 482.8 | 482.9 | 483.0 | 483.0 |
| LLM steps, all | 92 | 26.1 | 27 | 31 | 32.9 | 80 |
| Output tokens, resolved | 37 | 6,098 | 4,849 | 7,249 | 10,499 | 14,455 |
| Output tokens, unresolved | 55 | 9,543 | 9,745 | 13,063 | 14,306 | 15,316 |

Seconds per LLM call:
- Overall 11.0 s per step (26,300 s / 2,397 steps). Per-run median 9.9 s; resolved runs 7.5 s, unresolved 12.5 s, empty-patch runs 24.1 s.
- Least squares over the 92 runs: seconds ~= 0.45 x steps + 0.0332 x output_tokens, i.e. about **30 output tokens/s** and under half a second of fixed cost per step.
- **94% of all wall time is token generation.** Median non-generation time per task is 6 s (p90 36 s).
- Consequence: the 8-minute cap is an output-token budget of about 14,400 tokens. Every run at the time cap except the two hung-command runs generated 10.5k-15.3k tokens; resolved runs have a median of 4.8k.
- Mean 313 output tokens per step. Resolved runs: 197 median per step. Empty-patch runs: 633 median per step.
- Patchsmith traces (other hardware): 9.9 s mean and 5 s median per step, 25-27 tok/s, compaction resets the prompt from about 15k to about 6k tokens twice per run.

Resolve rate by duration (CORE): 0-120 s 10/11 (91%); 120-180 s 10/14 (71%); 180-240 s 7/18; 240-300 s 4/9; 300-360 s 3/11; **360-460 s 0/11**; >= 460 s 3/18.
Resolve rate by output tokens: < 4k 11/14 (79%); 4-7k 16/31 (52%); 7-10k 5/16 (31%); 10-13k 2/14 (14%); > 13k 3/17 (18%).
Resolve rate by tool calls: 13-18 calls 14/20 (70%); 19-27 calls 14/31 (45%); 28 calls 4/27 (15%).

## 3. What separates resolved from unresolved (CORE)

| Signal | Resolved (37) | Unresolved (55) |
|---|---|---|
| First source edit, model step (median / p75) | 10 / 16 | 17 / 21 (6 never edited) |
| First source edit, seconds (median / p90) | 79 / 209 | 176 / 305 |
| Time after first edit (median / p90) | 64 / 188 s | 120 / 383 s (wrong non-empty) |
| read + search calls (mean) | 12.2 | 16.4 |
| Compactions (mean) | 0.5 | 1.1 |
| Called submit_patch | 36/37 (97%) | 44/55 (80%) |
| Ran pytest | 14% | 20% |
| Ran a `python -c` style script | 57% | 38% |

Resolve rate by step of first edit: steps 1-10 **20/35 (57%)**; steps 11-20 11/31 (35%); steps 21+ 6/20 (30%); never edited 0/6.
Resolve rate by time of first edit: under 120 s **27/44 (61%)**; 120-240 s 8/25 (32%); after 240 s 2/17 (12%).
Resolve rate by read+search count: 9-12 calls 9/11 (82%); 13 or more 14/53 (26%); 20 or more 6/28 (21%).
Resolve rate by number of edits: 0 edits 0/6; 1-2 edits 14/36 (39%); 3-4 edits 16/32 (50%); 8 or more 3/12 (25%).
Compactions: none 19/28 (68%); one 16/48 (33%); two 2/16 (12%).
Tests: pytest run 5/16 (31%) vs no pytest 32/76 (42%). Script run 21/42 (50%) vs none 16/50 (32%). Running a test does not separate winners; a short script check correlates mildly, running pytest does not.
submit_patch: no submit 1/12 resolved (8%), and 6 of those 12 are empty patches. An unsubmitted non-empty tree is still graded (5 wrong, 1 resolved), so the missing submit is a symptom of hitting the time cap, not the cause.

Stability: v19 and v20_base agree on 41 of 46 tasks (16 both resolved, 25 both failed). Task difficulty dominates prompt choice.

## 4. Recurring pathologies with counts

| Pathology | Count | Evidence |
|---|---|---|
| Over-thinking until the time cap | 12/92 runs emit > 600 output tokens per step: 1 resolved, 9 at the time cap, mean 441 s | CORE |
| Never attempted an edit | 6/92 (all 6 at the time cap; 5 with 13.5k-15.3k tokens over 12-20 steps, all `rich` tasks with 4-7 script calls) | CORE; alexust 4/101 and 7/101 |
| Explored to the call cap, then the edit was rejected | 5/92 (first edit attempted at step 29-31 after 28 reads/searches) -> empty patch | CORE; evgen P15 "all 28 paid calls spent before the source edit", rich_4075 "edit rejected by the tool budget; empty patch" |
| Call cap reached | 27/92, 4 resolved; read+search >= 20 in 28 runs, 6 resolved | CORE; alexust 54/101 (11 resolved), v24 heldout 35/66 (6 resolved) |
| Hung or slow commands | 3/92 lose > 120 s outside generation; 2 of them hit the time cap having generated only 3.3k-3.8k tokens (about 360-380 s spent inside commands) | CORE |
| Repeated submit_patch loop | 3/92 runs with 42, 43, 57 submit calls, running to 76-80 LLM steps; all 3 with the v24 prompt, 0/46 with the Budget-Fit V5 prompt. One of them resolved but took 460 s although its first edit was at 165 s | CORE; evgen: 52 submit calls (rich_3953) and 29 (fastapi_13920); v21 adapter: 5/46 runs with 52-63 |
| Two or more submit calls | 13/92 | CORE |
| Edit thrash | 12/92 runs with 8+ edits, 3 resolved | CORE |
| Scratch file writes | 33/92 runs (17 resolved); location not recorded | CORE; evgen: 3 of 14 episodes produced a patch containing only `repro.py` |
| Editing tests instead of source | Not recorded; the harness strips test and config hunks, so such edits become an empty patch | Harness README 8.1 |
| Whole test suite | Not recorded; pytest used in only 16/92 runs | CORE |
| Malformed / rejected calls | Native tools: not recorded per call. 321 classified calls beyond the counted ones in 80/92 runs (free submit/get_status plus post-cap rejections; 142 of them from the 3 loops). Custom skill interface: 44 consecutive INVALID_ARGUMENTS in 48 LLM calls (evgen P11) | CORE; evgen |

## 5. Per-task durations for the runtime model

Sequential, one task at a time, Kaggle 4xL4 (comparable to the scorer):

| Config | n | mean | median | p90 | > 360 s | > 420 s | > 450 s | resolved |
|---|---|---|---|---|---|---|---|---|
| v20_base = Budget-Fit V5 (28/8, T 0.2, 9 tools) | 46 | 275.3 | 243.2 | 483.9 | 26.1% | 19.6% | 19.6% | 18 |
| v19 = v24 prompt at T 0.2 (28/8, 6 tools) | 46 | 296.4 | 285.6 | 482.9 | 37.0% | 26.1% | 23.9% | 19 |
| CORE (both) | 92 | 285.9 | 268.9 | 483.0 | 31.5% | 22.8% | 21.7% | 37 |
| CORE resolved only | 37 | 202.4 | 165.1 | 340.7 | 8.1% | 8.1% | 8.1% | - |
| CORE unresolved only | 55 | 342.0 | 356.8 | 485.0 | 47.3% | 32.7% | 30.9% | - |
| v20 (28/8 + LoRA adapter) | 46 | 221.7 | 181.6 | 451.0 | 15.2% | 15.2% | 10.9% | 13 |
| v20_half (variant of v20, dev2 only; bundle not in the dataset) | 23 | 183.8 | 178.1 | 273.8 | 8.7% | 4.3% | 0% | 10 |
| v22b (12B model, 28/8) | 46 | 289.6 | 234.9 | 484.8 | 34.8% | 21.7% | 19.6% | 9 |

Not comparable to the scorer (several tasks at once, different caps or hardware):

| Config | n | mean | median | p90 | > 360 s | > 420 s | > 450 s |
|---|---|---|---|---|---|---|---|
| v24 heldout66 (28 calls, T 1.0, 4 at a time, 12 min cap) | 66 | 407.5 | 372.9 | 625.5 | 60.6% | 39.4% | 33.3% |
| v25 dev46c4 (40 calls, 4 at a time) | 46 | 507.3 | 472.2 | 726.2 | 78.3% | 65.2% | 56.5% |
| v25 practice (40 calls, 4 at a time, 12 min cap) | 366 | 430.2 | 399.1 | 722.8 | 58.5% | 46.7% | 41.0% |
| alexust public_8min = LB-0.24 bundle (RTX PRO 6000, 3 at a time) | 101 | 277 | 242 | 484 | 24.8% | 18.8% | 18.8% |
| alexust callsaver_8min | 101 | 252 | 212 | 476 | 16.8% | 14.9% | 10.9% |

Projection for 120 tasks, mixing the CORE resolved and unresolved distributions at a hidden-set resolve rate p (per-task overhead 52 s; value in brackets uses 30 s):

| Time cap | CORE p=0.40 | CORE p=0.25 | CORE p=0.17 | Budget-Fit V5 only, p=0.17 |
|---|---|---|---|---|
| 480 s | 11.26 h (10.53) | 11.95 h (11.22) | **12.32 h (11.59)** | 11.94 h (11.20) |
| 450 s | 11.08 h | 11.75 h | 12.10 h (11.37) | 11.76 h (11.03) |
| 420 s | 10.86 h | 11.49 h | 11.83 h (11.09) | 11.52 h (10.78) |
| 390 s | 10.62 h | 11.21 h | 11.53 h (10.79) | 11.27 h (10.53) |
| 360 s | 10.35 h | 10.89 h | 11.17 h (10.44) | 10.98 h (10.24) |

At the hidden-set resolve rate the 8-minute cap projects to 11.6-12.3 h, which matches the observation that 28/8 usually finishes but has also timed out. Each 30 s removed from the cap buys about 15-20 minutes.

Cost of a lower time cap in resolves (CORE, 37 resolved): 3 resolved runs took longer than 420 s in total (485, 468, 460 s), the same 3 are the only ones above 360 s, 5 are above 330 s. Only 1 of 37 made its first edit after 360 s (rich_3506 at 425 s); one of the three is a submit loop whose edit was done by 165 s. alexust data with last-edit times, scaled by 1.4: a 420 s cap loses 3/33 resolves, 360 s loses 3/33 (public bundle) and 1/36, 5/36 (call-saver bundle).

Cost of a lower call cap (CORE): resolved runs using more than 26 calls 7/37, more than 24 calls 11/37, more than 22 calls 14/37. Do not lower the call cap.

Steps: no non-loop run in CORE exceeds 39 LLM steps (Budget-Fit V5: 36). Only the 3 submit loops reach 76-80.

## 6. Prioritized failure modes and the rule that addresses each

1. **Token burn to the time cap (largest time sink, near-zero yield).** 20% of tasks end within 20 s of the cap, use 33% of wall time, give 3/37 resolves; 360-460 s gives 0/11. Time is 94% generation at about 30 tok/s.
   - Prompt: "Before each tool call write at most two short sentences. Never restate the issue or re-derive earlier conclusions. If unsure, read code instead of reasoning."
   - Config: `max_time_minutes: 7` loses at most 1-3 of 37 resolves and saves about 30 minutes over 120 tasks. Keep thinking_budget 4096 unless margin is needed. 2048 was never scored on the LB. The only record is v31 (40 calls, thinking 2048, max output 4096, no adapter): 33/66 on the 4-at-a-time held-out set, against 23/66 for v24 (28 calls, thinking 4096) and 23-27/66 for the adapter variants v27/v29. That comparison is confounded by call cap and adapters and is a single draw (SD about 4 tasks).
2. **Late or missing first edit (drives 11/11 empty patches).** First edit by step 10: 57% resolved; after step 20: 30%; edit attempted after the 28th call: always rejected (5 runs); never edited: 6 runs.
   - Prompt: "Make your first source edit by tool call 10, and no later than call 14, even as a best guess. An empty diff scores zero. When a tool result contains `budget_warning` and you have not edited yet, your next call must be `edit_file`."
3. **Exploration spiral to the call cap.** 27/92 at 28 calls with 15% resolved; read+search >= 20: 21% resolved; 9-12 read+search: 82%.
   - Prompt: "At most 8 search/read calls before the first edit. One `grep -rn` to locate, one `read_file` on the exact range, then edit. Never re-read a file you already read." Keep `max_tool_calls: 28`.
4. **Hung commands.** 3/92 lose more than 2 minutes; 2 lose the whole session to commands.
   - Prompt: "Prefix every python or pytest command with `timeout 60`. Never run bare `pytest`, servers, or anything that waits for input." Keep `timeout_seconds: 240` (the harness can fall back to it for the grading run; the README says the scorer uses a fixed 300 s, public notebooks disagree, so do not shorten it).
5. **Post-edit thrash.** Wrong patches spend a median 120 s (p90 383 s) after the first edit against 64 s for resolved; 8+ edits: 25% resolved.
   - Prompt: "After the edit: one focused check, at most one repair, then `submit_patch`. Never more than 6 edits."
6. **submit_patch loop.** 3/46 with the v24 prompt, 0/46 with Budget-Fit V5, 2 more in evgen traces; each wastes roughly 150-300 s but does not lose the patch.
   - Prompt: "After `submit_patch` returns ok, reply with one line of text and call no further tools." Optional config: `max_turns: 48` (no normal run exceeds 39 steps) halves the cost of a loop.
7. **Scratch files and test edits.** 36% of runs write a scratch file; test and config hunks are stripped by the harness.
   - Prompt: "Scratch scripts only in `/tmp`. Never create or edit tests, `conftest.py`, `pytest.ini`, `pyproject.toml`. Before submitting, `git status --short` must list only the source files you meant to change."
8. **Malformed tool arguments.** Severe only with custom skill interfaces (44 consecutive invalid calls in one evgen run). Keep the native tools only, no skills.
9. **Context compaction.** Two compactions: 12% resolved. Not configurable from the bundle; the mitigation is the early edit in rule 2 (compaction interval is 15 events).

What not to change, on this evidence: the call cap (28); test-running requirements (tests do not separate winners); anything that adds calls. Temperature is not resolved by these records: the same prompt gave 19/46 at T 0.2 (v19) and 23/66 at T 1.0 (v24), but on different task sets.
