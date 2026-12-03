# Gemma 4 Developer Agent: a one-shot submission, tested on the real model

A late entry to Kaggle's [Gemma 4 Developer Agent competition](https://www.kaggle.com/competitions/gemma-4-developer-agent), built and submitted in about three hours on the final day (2 December 2026) with exactly one submission available.

**Status:** submitted 2026-12-02 21:50 UTC (ref `59272330`). The score was still pending when this was written.

**Result:** _fill in once scored._

## The task

A submission is a zip holding a declarative Google ADK agent: a system prompt, a tool list and a few budgets. It drives a 4-bit Gemma 4 31B model to fix one GitHub-style issue per session in about 120 hidden tasks from private Python repositories. The score is the fraction of tasks whose hidden tests pass.

Two constraints shape everything:

- **The whole run must finish in 12 hours**, with tasks run one after another. Overrun and the submission gets no score at all.
- **Scores are very noisy.** Every public config averages about 10 of 58 public tasks (0.17), and resubmitting identical files moves the score by about ±3 tasks. The 0.24 scores on the leaderboard are best-of-many draws.

## What was submitted

[`final/bw3_bundle`](final/bw3_bundle) is the public "Budget-Fit V5" bundle with three changes:

| Change | Why |
|---|---|
| Per-task time cap 8 min → 6 min | An 8-minute cap projects to 11.6–12.3 h on the hidden set, at the edge of the no-score limit. Runs that take longer than 6 minutes almost never resolve. |
| Turn limit 80 → 48 | Cuts short loops of identical failing tool calls. No normal run used more than 39 turns. |
| One added prompt rule (below) | Fixes a failure seen in real traces: the model works out the fix, then attempts its first edit one call after the 28-call budget is spent. |

The added rule, in full:

> Tool results count down your calls: `Only N tool call(s) remaining`. A call made after the count reaches 0 is rejected, and then no edit is possible and the task scores zero. So when a result says `Only 3 tool call(s) remaining` and you have not edited a source file yet, stop investigating: your very next call must be `edit_file` with your best fix, even if you are not fully sure.

The model, tool list and sampling settings are unchanged from the original bundle.

## How it was chosen

Reasoning about prompt wording turned out to predict almost nothing, so every candidate was run on the real model: the official harness and Gemma 4 31B on Kaggle's L4x4 GPUs, on the public training tasks.

### Head-to-head against the plain baseline

"Baseline" is Budget-Fit V5 with the same 6-minute cap and 48-turn limit but without the added rule. Four tasks ran concurrently, with the time cap scaled by 1.6 to compensate.

| Task set | Arm | Solved | Empty patches | Mean seconds |
|---|---|---|---|---|
| 19 easy and intermediate tasks | Baseline | 16 | 1 | 256 |
| | **Submitted** | 16 | 1 | 264 |
| 16 hard tasks | Baseline | 2 | 4 | 394 |
| | **Submitted** | 4 | 2 | 393 |
| **All 35** | Baseline | 18 | 5 | |
| | **Submitted** | 20 | 3 | |

A two-task difference on 35 tasks is inside run-to-run noise. What the data does show is that the added rule costs nothing and works as intended: both sessions inspected in the trace check edited with calls to spare.

### Things that looked good and were rejected

| Idea | What happened on the real model |
|---|---|
| A full prompt rewrite (shorter, "keep context small", state the cause before editing) | Empty patches on 2 of its first 3 tasks. Stopped early. |
| Pinning the issue text in the system prompt so context compaction cannot erase it | 14 of 19 solved against the baseline's 16, and 29% slower (329 s vs 256 s), with two timeouts and one loop. |
| A "final" bundle that passed the real compiler, three mock dry runs, a three-judge panel and a four-reviewer audit | Same solves as the baseline on 7 tasks, but about 60 s slower per task (275 s vs 214 s). Over 120 tasks that is two extra hours against a 12-hour limit. |

Per-task rows for every run are in [`results/real_model_runs.csv`](results/real_model_runs.csv).

## Findings that may be useful to others

These came from reading the harness source and the real traces. Details are in [`research/wf`](research/wf).

1. **The first edit often arrives one call too late.** In about 5–15% of sessions the model spends all 28 calls reading, then attempts the edit on call 29, which is rejected. In its own words in one trace: "I am confident that the fix is in `get_flat_dependant`... I didn't actually apply the fix yet... I have no more tool calls."
2. **Context compaction erases the task statement.** Once the prompt passes about 14,300 tokens, the harness replaces everything except the last three tool calls with a summary. The summary is built only from the first message and the model's own thoughts, never from tool output. Each compaction also costs an extra model call.
3. **`submit_patch` freezes the patch.** Edits made after a submit are lost unless it is called again, and the automatic working-tree fallback is skipped once any submit has happened.
4. **After the call budget is spent the session does not end.** The model keeps being called and every counted tool returns an error until it replies with text or the turn limit is reached.
5. **A handful of runaway "thinking" steps take a large share of the time.** In the baseline traces, under 3% of steps produced 29% of all generated text.
6. **The scorer's vLLM 0.19.1 tool-call parser can loop forever** on an array argument containing a stray `]`, which stalls the server for every remaining task. This was reported on the competition forum and confirmed here by reading the parser source.
7. **Kaggle mounts inputs at different paths in different sessions** (`/kaggle/input/datasets/<owner>/<name>` in some, `/kaggle/input/<name>` in others). Test notebooks should locate inputs with a glob.

## Repository layout

| Path | Contents |
|---|---|
| `final/bw3_bundle/` | The submitted agent bundle. |
| `final/submit/submission.zip` | The exact file uploaded (sha256 `4fb39d5a…`). |
| `final/fallback_bundle/` | The plain baseline used as the control arm. |
| `final/v3_bundle/`, `final/bundle/`, `final/pinbw*_bundle/`, `final/bw_bundle/` | Rejected variants, kept for reference. |
| `candidates/design_*/` | The three workflow-designed prompts and my own rewrite. |
| `val/validate_bundle.py` | Validates a bundle with the real harness compiler, including the instruction templating that crashes every task on an unknown `{name}`. |
| `val/dryrun.py` | Runs a bundle through the real agent loop against a scripted mock model. |
| `val/finalize.sh` | Validate, build a deterministic zip, re-validate the extracted zip, run three dry-run modes. |
| `val/make_smoke_nb.py`, `val/make_ab_nb.py` | Generate private Kaggle notebooks that run bundles on the real model, sequentially or head to head. |
| `val/trace_stats.py`, `val/ab_table.py` | Summarise traces and tabulate head-to-head rows. |
| `results/real_model_runs.csv` | One row per real-model task run (117 rows). |
| `research/wf/` | Source-level notes on the harness, failure analysis, the runtime-risk model and the prompt inventory. |
| `research/deep/` | A literature and competition-record survey, which found no technique with a validated gain for the 31B model. |

Not included: competition data, the harness wheels, downloaded public notebooks and datasets, raw traces, and the Python environments. See `.gitignore`.

## Reproducing

The scripts assume this folder lives at `/Users/yusufbadar/Kaggle Gemma` and that the Kaggle username is `yusufbadar`; change the `ROOT` constants and the notebook `id` fields to use them elsewhere.

1. Install the [Kaggle CLI](https://github.com/Kaggle/kaggle-cli) and authenticate.
2. Download `adk_submission`, `adk_eval_core`, `swegemma`, `google_adk` and `google_genai` wheels from the `metric/gemma-4-developer-agent-wheelhouse` dataset and install them into a Python 3.12 environment at `val/.venv`.
3. Download `tasks.jsonl` from the competition into `comp/`, and pull the starter notebook into `kernels/` (the notebook generators reuse its install and server cells):

```bash
kaggle kernels pull ryanholbrook/getting-started-gemma-4-developer-agent -p kernels/ryanholbrook_getting-started-gemma-4-developer-agent
```

4. Validate and package a bundle:

```bash
val/finalize.sh final/bw3_bundle final/out
```

5. Generate and push a real-model test notebook (needs GPU quota; L4x4 sessions are limited to two at a time):

```bash
val/.venv/bin/python val/make_ab_nb.py smoke/ab my-ab-test 60 4 1.6 "rich_3894,fastapi_9753" a=final/bw3_bundle b=final/fallback_bundle
```

## Limitations

- **One draw.** The expected score is about 0.17, the same as every public config. Nothing here was shown to beat that average.
- **Small samples.** 35 paired tasks cannot separate a one- or two-task effect from noise. The tests were for catching regressions, and they caught three.
- **Public tasks only.** The hidden tasks come from different, private repositories, and public solve rates overstate hidden ones several-fold.
- **Concurrent test runs are not the scorer.** The head-to-head runs used four parallel streams and a scaled time cap; only the early smoke tests ran sequentially.
- **Whether a submission still pending at the deadline is scored** was never answered by the organisers.

## Credits

- The base prompt and config are "Budget-Fit Single Agent V5" by Wilmer E. Henao, from the public Kaggle notebook `verracodeguacas/gemma-4-agent-budget-fit-single-agent`. Check that notebook's licence before reusing the prompt text.
- The test notebooks reuse cells from Ryan Holbrook's official starter notebook.
- Public analyses by other competitors informed the budget choices and are cited in `research/`.
- Research, review and test orchestration were done with Claude Code.
