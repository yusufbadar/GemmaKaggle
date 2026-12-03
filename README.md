# Gemma 4 Developer Agent: empirically validated agent configuration

Submission and evaluation tooling for Kaggle's [Gemma 4 Developer Agent competition](https://www.kaggle.com/competitions/gemma-4-developer-agent).

| | |
|---|---|
| Submission | `59272330`, 2 December 2026 |
| Leaderboard result | Pending at the time of writing |
| Model | `gemma-4-31b-it-qat-w4a16-ct` |
| Base configuration | Budget-Fit Single Agent V5 (public) |

## Overview

A submission is a declarative Google ADK agent (system prompt, tool list, sampling settings and per-task budgets) that drives a 4-bit Gemma 4 31B model to resolve software issues. It is scored on the fraction of roughly 120 hidden tasks, drawn from private Python repositories, whose hidden tests pass.

Two properties of the competition determine the approach:

- **A hard runtime limit.** All tasks run sequentially and the full run must complete within 12 hours. A run that exceeds the limit receives no score.
- **High score variance.** Public configurations average about 10 of 58 public tasks (0.17), and resubmitting identical files changes the score by roughly ±3 tasks.

Given that variance, changes to the agent cannot be assessed by reasoning or by a single leaderboard result. This repository therefore evaluates every candidate configuration on the actual model before selection.

## Submitted configuration

[`final/bw3_bundle`](final/bw3_bundle) is the public Budget-Fit V5 configuration with three modifications. The model, tool list and sampling parameters are unchanged.

| Modification | Rationale |
|---|---|
| Per-task time limit reduced from 8 to 6 minutes | An 8-minute limit projects to 11.6–12.3 hours for the hidden set. In recorded runs, sessions longer than 6 minutes rarely resolve the task. |
| Turn limit reduced from 80 to 48 | Bounds loops of repeated failing tool calls. No normal session exceeded 39 turns. |
| One additional prompt instruction | Addresses sessions in which the first edit is attempted after the 28-call budget is exhausted (see Findings). |

The added instruction:

> Tool results count down your calls: `Only N tool call(s) remaining`. A call made after the count reaches 0 is rejected, and then no edit is possible and the task scores zero. So when a result says `Only 3 tool call(s) remaining` and you have not edited a source file yet, stop investigating: your very next call must be `edit_file` with your best fix, even if you are not fully sure.

## Evaluation method

Candidates were run through the official harness with Gemma 4 31B on Kaggle L4x4 GPUs, using the public training tasks.

- **Sequential runs** reproduce scorer timing: one task at a time under the configured limits.
- **Paired runs** compare configurations on identical tasks. Four tasks run concurrently against one model server, with the time limit scaled by 1.6 to compensate for reduced per-stream throughput.
- **Task sets.** A standard set of 19 tasks that 31B agents solve always or sometimes, and a hard set of 16 tasks that are rarely solved and exhaust the tool budget.

Before any model run, each bundle is checked with the harness's own compiler and executed end to end through the real agent loop against a scripted mock model.

## Results

### Submitted configuration against its control

The control is Budget-Fit V5 with the same 6-minute and 48-turn limits, without the added instruction.

| Task set | Configuration | Resolved | Empty patches | Mean time (s) |
|---|---|---|---|---|
| Standard (19) | Control | 16 | 1 | 256 |
| | Submitted | 16 | 1 | 264 |
| Hard (16) | Control | 2 | 4 | 394 |
| | Submitted | 4 | 2 | 393 |
| Combined (35) | Control | 18 | 5 | |
| | Submitted | 20 | 3 | |

The difference in resolved tasks is within run-to-run variance. The results show no regression in resolution rate or runtime, and fewer sessions ending without a patch.

### Rejected candidates

| Candidate | Outcome |
|---|---|
| Rewritten system prompt | 2 of the first 3 sequential tasks ended with an empty patch. Evaluation stopped. |
| Issue text repeated in the system prompt, to survive context compaction | 14 of 19 resolved against the control's 16; mean time 329 s against 256 s; two timeouts. |
| Combined variant (repeated issue text, revised submission instructions, additional rules) | Equal resolution to the unmodified base on 7 sequential tasks; mean time 275 s against 214 s. Over 120 tasks this adds roughly two hours. |

The combined variant had passed compiler validation, mock execution and independent review. Its runtime regression was visible only in model runs.

Per-task results for all 117 runs are in [`results/real_model_runs.csv`](results/real_model_runs.csv).

## Findings

Observations from the harness source and model traces. Supporting detail is in [`research/wf`](research/wf).

1. **Late first edit.** In roughly 5–15% of sessions the agent uses all 28 tool calls for inspection and attempts its first edit on call 29, which the harness rejects. Traces show the agent had already identified the change it intended to make.
2. **Context compaction discards the task statement.** When the prompt exceeds about 14,300 tokens, the harness replaces all but the last three tool exchanges with a summary. The summary is generated from the first message and the model's reasoning text only; tool output is not included. Each compaction requires an additional model call.
3. **`submit_patch` captures a snapshot.** Edits made after a submission are not graded unless it is called again, and the working-tree fallback is disabled once any submission has been made.
4. **Budget exhaustion does not end the session.** Counted tools return an error while the model continues to be invoked, until it replies with text or reaches the turn limit.
5. **Reasoning length is heavily skewed.** In control traces, fewer than 3% of steps accounted for 29% of generated text.
6. **Tool-call parser defect.** The vLLM 0.19.1 Gemma 4 parser does not terminate on an array argument containing an unmatched `]`. This was reported by other participants and is consistent with the parser source.
7. **Input mount paths vary between Kaggle sessions.** Test notebooks locate inputs by search, not by fixed path.

## Repository structure

| Path | Contents |
|---|---|
| `final/bw3_bundle/` | Submitted configuration |
| `final/submit/submission.zip` | Uploaded archive (SHA-256 `4fb39d5a…`) |
| `final/fallback_bundle/` | Control configuration |
| `final/v3_bundle/`, `final/bundle/`, `final/pinbw_bundle/`, `final/pinbw3_bundle/`, `final/bw_bundle/` | Rejected variants |
| `candidates/design_*/` | Alternative prompt designs |
| `val/validate_bundle.py` | Bundle validation with the harness compiler, including instruction templating |
| `val/dryrun.py` | End-to-end execution through the agent loop against a mock model |
| `val/finalize.sh` | Validation, deterministic packaging, archive round-trip check and dry runs |
| `val/make_smoke_nb.py`, `val/make_ab_nb.py` | Generators for sequential and paired model-run notebooks |
| `val/trace_stats.py`, `val/ab_table.py` | Trace and result summaries |
| `results/real_model_runs.csv` | Per-task results |
| `research/wf/` | Harness internals, failure analysis, runtime model, prompt inventory |

Competition data, harness packages, third-party notebooks and raw traces are not included.

## Reproduction

Requirements: the [Kaggle CLI](https://github.com/Kaggle/kaggle-cli), Python 3.12, and accepted competition rules.

1. Create `val/.venv` and install `adk_submission`, `adk_eval_core`, `swegemma`, `google_adk` and `google_genai` from the `metric/gemma-4-developer-agent-wheelhouse` dataset.
2. Download `tasks.jsonl` from the competition data into `comp/`.
3. Pull the official starter notebook, whose setup cells the generators reuse:

```bash
kaggle kernels pull ryanholbrook/getting-started-gemma-4-developer-agent -p kernels/ryanholbrook_getting-started-gemma-4-developer-agent
```

4. Validate and package a configuration:

```bash
val/finalize.sh final/bw3_bundle final/out
```

5. Generate a paired model-run notebook and push it with the Kaggle CLI. Arguments: output directory, notebook slug, time guard in minutes, concurrency, time-limit scale, task IDs, then `name=bundle` pairs.

```bash
KAGGLE_USERNAME=<your-username> val/.venv/bin/python val/make_ab_nb.py smoke/ab my-ab-test 60 4 1.6 "rich_3894,fastapi_9753" a=final/bw3_bundle b=final/fallback_bundle
```

## Limitations

- **Single submission.** The expected score is about 0.17, in line with public configurations. No evidence here establishes an improvement over that average.
- **Sample size.** 35 paired tasks do not separate a difference of one or two tasks from variance. The evaluation was designed to detect regressions.
- **Task distribution.** Evaluation used public tasks; the hidden tasks come from different repositories, where resolution rates are substantially lower.
- **Concurrency.** Paired runs used four parallel streams and a scaled time limit, which differs from sequential scoring.

## Acknowledgements

- Budget-Fit Single Agent V5 by Wilmer E. Henao, from the public Kaggle notebook `verracodeguacas/gemma-4-agent-budget-fit-single-agent`. Its licence terms apply to the base prompt.
- The official starter notebook by Ryan Holbrook.
- Public analyses by other participants, cited in `research/wf`.
- Claude Code was used for research and test orchestration.
