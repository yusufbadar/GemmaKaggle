# Late public evidence (mid-Nov to 2 Dec 2026) for REPEATABLE score gains — Kaggle `gemma-4-developer-agent`

Research window: started 2026-12-02 20:02 UTC, finalised ~20:08 UTC. Sources: local folders (`pages/`, `research/`, `kernels/`) + Kaggle CLI (kernels/datasets listings; 10 notebooks + 1 small dataset pulled into `research/deep/dl/`, text extracts in `research/deep/txt/`). All downloaded material was read as text only, never executed. No forum/discussion endpoint exists in the Kaggle CLI.

Legend: **MEASURED** = numbers the cited author reports from their own runs/submissions (n and score given; none independently re-verified by me). **INFERENCE** = my reading. **ANECDOTE/SPECULATION** = single draws or unverified statements.

---

## Q1. Adam Johnson's parallel-attempt comment ("The public benchmark" thread: ParallelAgent, git worktrees, majority vote, 4B model)

### Takeaway
NOT AVAILABLE. No forum thread text is saved locally and the CLI cannot fetch discussions, so no design details, numbers or quotes can be given. Nothing in any notebook I read (local or newly pulled) describes or measures parallel attempts / sample-and-select / voting via ADK `ParallelAgent` for this competition.

### Cited Findings
- Case-insensitive grep for "ParallelAgent", "worktree", "majority", "Adam Johnson", "sample-and-select", "best-of-", "self-consisten" over `pages/`, `research/{public,facts,evgen,runs,small,vllm,wf}`, `kernels/` and the 10 newly pulled notebooks returns no forum text and no parallel-attempt design. The only "worktree" hits are tool-trace strings in evgendvorkin's notebook ("REPAIR_FAILED: staged only ... the submitted worktree is still clean") — unrelated. — `kernels/evgendvorkin_gemma-4-3-agents-33-experiments/nb.txt:851`
- MEASURED (leaderboard only): "Adam Johnson", team "comfyops": public 31B-board best 0.20, 51 submissions, last submission 2026-12-01 07:22:08, rank 416. — `research/evgen/lb/gemma-4-developer-agent-publicleaderboard-2026-12-02T19:01:58.csv` line 417
- MEASURED: Adam Johnson on the small-model leaderboard: 0.08, rank 211. — `research/small/leaderboard.csv` line 212
- Kaggle kernel search (`--search parallel|vote|worktree|ensemble`, competition-scoped) surfaced no notebook implementing parallel attempts with voting; hits were general notebooks (e.g. gluzdov "two reviewers that vote on the patch", already known). — Kaggle CLI listing, 2026-12-02

### Inferences
- INFERENCE (weak): after 51 submissions the author's own 31B best is 0.20, i.e. not above what unchanged public bundles reach by redraw. This says nothing about the 4B result the comment reportedly concerns.
- INFERENCE: one adjacent, measured ADK fact held locally — several tool calls emitted in ONE assistant message are executed as asyncio tasks (`research/wf/adk_internals.md:255-256`: "`edit_file` + `submit_patch` in one assistant message both ran, edit first ... Parallel calls run as asyncio tasks"). That is tool-call parallelism, not `ParallelAgent` LLM-request parallelism; it does not establish that ParallelAgent sends concurrent requests in the eval harness.

### Gaps
- Entire content of the comment: number of parallel fixers, how worktrees were created (run_command? skill script?), selection rule, how the final patch was applied to the graded tree, time cost, scores. Must be read from the forum directly (browser), not from anything on disk.

---

## Q2. Moran Zavdi's 1,350-evaluation study

### Takeaway
NOT AVAILABLE locally; no text, variables or effect sizes can be quoted.

### Cited Findings
- No file under the local folders or pulled notebooks contains "Zavdi", "1,350" or "1350" in a study context. — grep, 2026-12-02
- MEASURED (leaderboard only): "Moran Zavdi": public best 0.18, 32 submissions, last 2026-11-25 06:20:21, rank 1079 (31B board); 0.06, rank 511 (small-model board). — `research/evgen/lb/...publicleaderboard-2026-12-02T19:01:58.csv` line 1080; `research/small/leaderboard.csv` line 512
- Kaggle kernel search `--search 1350` (competition-scoped) returned only unrelated notebooks (robinamirbahar loop-breaker, duongynhi apex framework); no notebook by this author was listed in the 100 most recently run competition notebooks. — Kaggle CLI

### Inferences
- None beyond the leaderboard position.

### Gaps
- Everything about the study (variables, what mattered, effect sizes). Forum-only.

---

## Q3. "1,800+ trials of a 4B quantized SWE agent"

### Takeaway
NOT AVAILABLE locally. The closest substitutes found are two E4B/31B write-ups with real paired numbers (below, Q4 items C and F), neither of which is that post.

### Cited Findings
- No local or pulled file contains "1,800", "1800+" or that title. Kaggle kernel search `--search 1800` / `--search trials` returned no matching notebook. — grep + Kaggle CLI, 2026-12-02

### Gaps
- Whole post. Forum-only.

---

## Q4. Public claims of a REPEATABLE gain (skills, verification, prompts, sampling, thinking budget, tool budgets, time caps, top-team hints)

### Takeaway
Exactly one public source claims a repeated 31B leaderboard gain: jnliang's `envfix` skill (stand-ins for the missing `inline_snapshot`/`dirty_equals` test libraries) — 12/58 on three consecutive submissions vs a 13-draw family mean of 9.41. Every other late source with paired or repeated data (sankalpsthakur 582 runs, dheerajpiduru, mobassir, arsen123, mathleteutd) reports that prompt, sampling, thinking-budget, LoRA and tool-budget changes are indistinguishable from a rerun; the only repeatable effects are on runtime/timeouts (thinking budget 1024-2048), one hang-guard (`timeout 20`), and several repeatable LOSSES (text preambles, 40 tool calls, `include_thoughts: false`, stacked prompt rules).

### Cited Findings

**A. jnliang — "Gemma4 Envfix 020x3" (last run 2026-11-23) — the only repeated-gain claim**
[notebook](https://www.kaggle.com/code/jnliang/gemma4-envfix-020x3); local `research/deep/dl/jnliang_gemma4-envfix-020x3/gemma4-envfix-020x3.ipynb`
- MEASURED (author's LB submissions): "Result: **public LB 0.20 (12/58) × 3 consecutive submissions**, vs **0.162–0.18** for the same base config without the skill (family mean 9.41/58 over n=13). Gain **≈ +2.6 tasks**, reproduced across 3 script variants." Submissions `58485496` (envfix v1), `58531526` (envfix hardened), `58642247` (envfix-v3 +src .pth, dated 2026-11-21), each 0.20.
- Base config: "budget-fit family: Gemma-4-31B-QAT, `temperature 0.2`, `28 tool calls / 8 min / 80 turns`, a lean prompt (locate → edit by call 12 → verify → submit)"; baseline "n = 13 submissions ... mean of 9.41 / 58 tasks (spread 0.12–0.18)".
- Claimed mechanism: "The official evaluation image ships **pytest but not `inline_snapshot` / `dirty_equals`**, yet the test suites of **28 of 129 public tasks import them**. For those tasks the reference fix itself cannot pass". Census credited to muhammedidris28's LocBench-129: fastapi 67 tasks / 29 reference fixes pass ("28 fail with `missing_module`"); rich 48/42; requests 13/0 ("src-layout import shadowing"); httpx 1/0. Failure reasons (55 total): inline_snapshot 22, dirty_equals 6, collection_error 7 (5 repairable by the same fix), src_layout_imports_system_package 12 (5 repairable with stand-ins + src-path), tests_fail/required_test_missing 8 (unfixable).
- Skill design: one stdlib-only file `skills/envfix/scripts/envfix.py`, invoked once at task start via `run_skill_script(skill_name="envfix", file_path="scripts/envfix.py", args={})`; base64-embedded stand-in modules with SHA-256 check, written into `sysconfig.get_paths()["purelib"]` (commented "the venv the verifier uses"); idempotent (`ENVFIX_SKIPPED` when both already import); additive only; verification in-process via importlib (v1's 60 s-capped nested `python -c` was removed as a timeout risk); global try/except prints `ENVFIX_FAILED` and exits 0. Quote: "the ADK stages *only the script file* into the sandbox — a `files/` sibling directory does not exist there". Stand-ins are "fail-loud" (unimplemented `dirty_equals` options raise; `snapshot(x)` returns the recorded value).
- Wiring: `agent.yaml` adds `skills: - skills/envfix`; `prompts/system.md` gets a SETUP block before the call plan explaining why. Quote: "The *motivation-first* phrasing matters: the harness instruction block tells the model *'if imports fail, the issue is in the source code, not in missing system packages'*. A bare command gets ignored; explaining **why** the rule has an exception gets it executed." Cost: "One tool call total".
- Same author, NEGATIVE results: "Code-graph localization skill (AST index + BM25-ish ranking, fn@1 0.30 vs BM25 0.12) | scored **0.15** — localization gain < the 2–3 tool-call tax it cost within a 28-call budget"; "40 tool calls (budget 28→40) | two attempts, both returned no score (~20% submission-void rate)"; "stacked prompt lines (stop-after-submit + verify-insurance on top of envfix) | scored **0.17** vs 0.20×3 for envfix alone"; "sampling / thinking-budget sweeps | within noise on this family (prior ablations)". Summary quote: "on a 28-call budget, *added capability that costs calls* loses to *making previously-impossible tasks possible*."
- Author's reproduce caveat: "expect **~0.20 (12/58)** (modulo the ~20% no-score lottery and sampling noise)".
- Internal inconsistency: the notebook's own live scan reports "`inline_snapshot` — imported by 11 tasks ... `dirty_equals` — imported by 21 tasks", vs 22/6 in the census table and "6 and 3" in the author's local snapshot.
- MEASURED (leaderboard): "JN Liang" best public score is still 0.20 after 38 submissions (last 2026-12-01 08:52). — `research/evgen/lb/...2026-12-02T19:01:58.csv` line 718
- Corroboration of the missing-dependency fact (not of the LB gain): local evalkit README: "On Kaggle itself, one cell takes the gold check from 74/129 to 114/129 (`kaggle/envfix_cell.py`)"; "2026-11-29: the envfix cell also puts `src/` first on `PYTHONPATH` in the Kaggle sandbox (105/129 → 114/129)". — `research/evgen/evalkit/README.md` lines 9, 130. (That is a local-evaluation fix, not an in-submission skill.)

**B. sankalpsthakur — "Gemma 4 agent: a setting change looks like a rerun" (run 2026-11-25) — strongest paired 31B evidence**
[notebook](https://www.kaggle.com/code/sankalpsthakur/gemma-4-agent-a-setting-change-looks-like-a-rerun); local `research/deep/dl/sankalpsthakur_gemma-4-agent-a-setting-change-looks-like-a-rerun/`
- MEASURED: "Eight single-change tests, 291 task pairs, 582 agent runs on public tasks with the 31B model." 43 gradeable tasks (FastAPI + Rich), Budget-Aware v2 family.
- Thinking budget 1024 vs 4096: "10 vs 9 of 23"; 2048 vs 1024: "6 vs 7 of 20"; model-card sampling (temperature 1.0, top_k 64): "8 vs 8 of 23" ("changed neither count nor mean time, and its slowest runs were slower"); `timeout 20` prefix: "20 vs 17 and 19 vs 18 of 43" (pooled 6 vs 2 discordant on 86 pairs, exact p = 0.29); edit-call repair rules: "20 vs 18 of 43"; rank-16 adapter: "16 vs 17 of 72". "The smallest exact p among them is 0.25."
- The one significant effect is a loss: "A prompt that asks for a line of text before each tool call resolved 0 of 24 tasks against 8 of 24 (exact p = 0.008). 22 of its 24 runs ended without a diff." Instruction was "*Count your tool calls. Begin every message with the number of the call you are about to make ("Call 7:").*" Mechanism: "In this harness a turn that contains text and no tool call is taken as the final answer, so most sessions ended on the first turn. Do not ask this agent for preambles, plans or counters in the message text."
- Repeatable targeted fix: "`rich_3480` reproduces as an infinite loop ... Every one of the 6 `fast` runs lost the task; every one of the 4 runs with the `timeout 20` line resolved it (Fisher exact p = 0.005). One task, moved for a stated reason, on every run."
- Time (repeatable): thinking 4096→1024 "took the mean from 278 to 232 seconds per task (paired difference -46 s, 95% interval -92 to -1)", ratio 0.83, "one session timeout against three". Adapter: "+37 seconds per task (interval 6 to 67)", "12 session timeouts against 7", "Serving alone accounts for 8% to 11% per call."
- Board runtime failures: "2 of 11 completed draws at thinking budget 4096 ended with the scorer's 'exceeded the allowed runtime' and 1 of 16 at 1024."
- Noise floor: "Identical files, run again on the same tasks, disagree with themselves on 42 of 481 task comparisons (8.7%). Control and changed bundle disagree on 20 of 195 (10.3%)." "22 of 43 tasks never resolved, 14 always, 7 flipped." Predicted SD 1.75 tasks per 58-task draw; observed 1.46.
- Board: "The main bundle (`t20`) has been scored eleven times unchanged: 7 to 12 tasks of 58, displayed as 0.12 to 0.20, mean 9.45 tasks." `fast` 8.75 over four draws (Welch p = 0.49).
- Observational: "Runs that try an edit by call 12 resolve 15 of 18; runs that edit later or never resolve 9 of 30 ... not a lever by itself".
- Power: "a true gain of 3 tasks in 58 needs about 430 paired tasks for 80% power ... A gain of 1 task needs about 2,857. On the leaderboard the same two gains need about 4 and 34 draws per bundle."
- `t20` bundle settings: temperature 0.2, top_p 0.95, max_output_tokens 8192, include_thoughts true, thinking_budget 1024, timeout_seconds 240, max_tool_calls 28, max_time_minutes 8, max_turns 80; `get_code_subgraph` removed.

**C. dheerajpiduru — "What moved the score and what didn't: E4B + 31B" (updated 29 Nov)**
[notebook](https://www.kaggle.com/code/dheerajpiduru/what-moved-the-score-and-what-didn-t-e4b-31b); local `research/deep/dl/dheerajpiduru_what-moved-the-score-and-what-didn-t-e4b-31b/`
- MEASURED 31B: same v8 files (Budget-Aware prompt, lean 6 tools, 28 calls, 8 min, thinking 4096) scored 12, 10, 7 of 58 (0.20, 0.17, 0.12), mean ~9.7. v10 (= v8 + 40 tool calls + one-word finish after submit + issue text repeated at end of prompt) → "no score (12-hour timeout)". v11 (same minus the extra calls) → 0.15 (9/58), "level with v8".
- MEASURED E4B: six scored runs all 3–5/58; identical v7 files 0.08 then 0.06; verify-loop prompt (v9) 0.05 on LB and 2/12 locally vs v7 8/36 → dropped. Thinking 4096 vs 1024 on all 115 fastapi+rich tasks: 11 vs 10 solved, "well inside the noise", 1024 "only about 5 percent faster and left more runs without a patch" (12 vs 8). Public E4B LoRA: 7/36 vs 8/36 and "about 48 percent slower". Distilled 31B→E4B LoRA: 3/87 vs 6/87; cap hits 76 vs 6; no-patch 56 vs 4.
- Quote: "none of my changes since (prompt edits, a public adapter, distilled adapters, a smaller thinking budget) has produced a gain that stands out from noise."
- Quote (transfers to 31B): "even in its solved runs, 31B's edit_file calls failed 64 times out of 123, usually because the text to replace did not match the file exactly."
- Quote (E4B failure mode): of 57 failures, "In 51 of them the agent produced a patch, the tests ran, and the tests failed. These runs usually ended after 7 to 20 tool calls and well under 3 minutes".
- Pointer to a forum post NOT held locally: Japan Open Data Lab, "Withdrawing, and sharing everything we measured" — reported (per this author) that 4096 thinking hurt E4B and 768–1024 worked better, and that their 31B→E4B LoRA (supervised then DPO) lost to base. dheerajpiduru did not replicate the thinking-budget effect.

**D. mobassir — "Why Your Leaderboard Can't See a 3-Point Gain" (v3, 16 Nov)**
[notebook](https://www.kaggle.com/code/mobassir/why-your-leaderboard-can-t-see-a-3-point-gain); local `research/deep/dl/mobassir_why-your-leaderboard-can-t-see-a-3-point-gain/`
- MEASURED: DPO LoRA and failure-driven prompt rules "produced paired local gains of roughly 2–3.5 points on hundreds of tasks. None of them was visible on the 58-task public leaderboard." "A1 scored 9 and 9 against P's 8". "B+R and B+R2 gained about +1 to +4 points per run locally ... B+R then scored 10, exactly B's mean over 11 draws."
- Noise: "σ ≈ 1.5 tasks per draw. Telling apart two agents that differ by one task ... needs 18–37 draws per arm." Budget-Fit bundle B "scored 10 times by other teams (plus once by us): it spans 8–11 tasks".
- Top of the board is draws: "teams in the 0.22+ band have made a median of 21 submissions, against 5 for the field"; "Of 989 teams with a single submission, one is at 13 tasks or more; among teams with more than 40 submissions, about one in five is (18%)"; "the band can be reached **without any agent better than the public baseline**".
- Ledger reading: "Only the adapter's pooled holdout gain excludes zero; every prompt or budget change is a 1–3 point local gain whose CI touches zero ... rules v2 cut empty patches from 16 to 6 per run, the halved thinking budget cut timeouts from 10 to 2 and ran 8% faster, and dropping past reasoning was clearly harmful (timeouts 3 → 15, 19% slower). A larger call cap bought nothing measurable and costs runtime".
- Context: "About 80% of runs exceed the harness's 14,336-token compaction threshold, and solve rates drop from ~80% (no compaction) to ~30% (≥2)"; difficulty-controlled OR 0.50 (95% CI 0.35–0.64) after one compaction, 0.39 (0.29–0.50) after two or more. `include_thoughts: false` "backfired"; "the right lever is *how much* the agent thinks per turn".
- Runtime: "Local projections of total scorer runtime were ≥1.36× optimistic for us; leave at least 1.4×."
- 31B trajectory-distillation LoRA (r=32): 51/120 vs 53 and 53 base; pilot collapsed to 11/60 vs 37/60.

**E. arsen123 — "Gemma 4: Reproducible Bundles and Evidence Audit" (25 Nov)**
[notebook](https://www.kaggle.com/code/arsen123/gemma-4-reproducible-bundles-and-evidence-audit); local `research/deep/dl/arsen123_gemma-4-reproducible-bundles-and-evidence-audit/`
- MEASURED: multi-file completeness prompt (Idris v30 prompt on v31 budget: 40 calls, 8 min, 4096 output, 2048 thinking, temp 1.0, top-k 64) "24/50 (48%) vs 22/50 (44%)"; "compatible with no gain (McNemar p≈0.754)". Best official score 0.18 with Idris v31 unchanged; hybrid pending.

**F. mathleteutd — "Reproducible Bundle + 9 Submissions" (20 Nov)**
[notebook](https://www.kaggle.com/code/mathleteutd/gemma-4-agent-reproducible-bundle-9-submissions); local `research/deep/dl/mathleteutd_gemma-4-agent-reproducible-bundle-9-submissions/`
- ANECDOTE (single draws each): unchanged public bundle (fingerprint `c9829b6ac709`) 12 then 11 of 58; "+ two extra prompt rules" 8; "rewritten prompt that pins the issue text" 9; "40 tool calls, 6 min" 6; "temperature 0.4, pinned issue, no graph tools" 8. "Every change I made scored lower".

**G. sumitdevai dataset — "Gemma 4 V24 Paired 4x L4 Eval and Evidence" (28 Nov)**
[dataset](https://www.kaggle.com/datasets/sumitdevai/gemma-4-v24-eval-and-evidence); local `research/deep/dl/ds_sumitdevai_gemma-4-v24-eval-and-evidence/` (zip, not extracted; README and CSVs read via `unzip -p`)
- Top-team hint: README describes arm `v24_think4096` as "Upstream Luis Specian (`Rank #11`, `0.24`) thinking budget", built on MIT-licensed `skills/repo-tools` from `lspecian/gemma4-moving-failures` — a single agent whose ONLY tools are `get_status`, `submit_patch` and one skill with ~20 scripts (locate.py, search.py, show.py, edit.py, run.py, check_patch.py, tests_for.py, callers.py, repro.py ...), 28 calls, 240 s. LuisSpecian is rank 12 at 0.24 with 39 submissions in the 2 Dec leaderboard CSV. No paired result for this bundle is in the dataset (their own V24 submission `59044231` was PENDING).
- ANECDOTE (their own single draws): 6-tool variants 0.15, 0.18, 0.18 (40 calls), 0.13 (7.0 min cap), 0.17, 0.18; three "Notebook Timeout" results (two-stage SequentialAgent, 6-tool v2, exact "LB 0.24 baseline"). — `evidence/our_submissions_history.csv`
- MEASURED board snapshot 2026-11-26 (6,861 teams): 0.24 → 19 teams, median 25 submissions; 0.22 → 149 teams, median 24; 0.20 → 698 teams, median 18.5; 0.18 → 1,324 teams, median 12; 0.17 → 1,235 teams, median 7. — `evidence/leaderboard_summary.csv`

**H. Leaderboard 2 Dec 2026 19:01 UTC (local CSV)**
- Rank 1 "Yurnero" 0.25 (30 submissions); ranks 2–21+ all 0.24 with 2–65 submissions (e.g. "Large variance", 65 submissions; "pluris", 2). — `research/evgen/lb/gemma-4-developer-agent-publicleaderboard-2026-12-02T19:01:58.csv`

**I. No-result notebooks (design only)**
- purnimapathak15 "agent-31b-edit-by-15-vs-n-72tasks-pinned-env": "The GPU run of the registered ED vs N test has no recorded outcome yet, so this notebook reports no result." — [notebook](https://www.kaggle.com/code/purnimapathak15/agent-31b-edit-by-15-vs-n-72tasks-pinned-env)
- purnimapathak15 "agent-31b-thinking-off-completeness-vs-n-72tasks": four arms (thinking 4096 / 0 / 1024 / completeness rule) described; no result table found in the markdown. Motivation quote: "more than half of the failures used the whole 8 minutes, and turns that spent close to the full 4,096-token thinking budget took about 300 seconds each". — [notebook](https://www.kaggle.com/code/purnimapathak15/agent-31b-thinking-off-completeness-vs-n-72tasks)
- lucifer19 "Same Bytes, Two Scores" V8: single draws only (0.12–0.17; "V6 (40 calls, 60 s verifier) | exceeded the runtime, no score"). robinamirbahar "Opaque Localization & Variance Study": paper-track statistics companion, no gain claim seen in the header.

### Inferences
- INFERENCE (envfix strength): with per-draw SD ≈ 1.5–1.75 tasks, a single draw ≥12 from a config whose mean is 9.41 has probability roughly 0.08–0.12, so three in a row is about 0.001–0.002 by chance — moderately strong evidence of a real ~+2.6-task shift. Weakening factors: n = 3, self-reported, the three bundles are "variants" not identical bytes, a fourth envfix-family draw (with extra prompt lines) scored 0.17, the baseline n=13 may include weaker family members, and the author's best never exceeded 0.20 in 38 submissions.
- INFERENCE: the envfix gain can only exist if hidden tests are graded inside the same venv the agent modified and if hidden tasks import those libraries; an LB gain, if real, implies both for the public half of the hidden set.
- INFERENCE (rules risk, unverified): the author's prompt calls the skill "the one sanctioned exception to the environment rules" — that is persuasion text aimed at the model, not an organiser ruling. I found nothing stating whether hosts accept modifying site-packages in the task sandbox. Check `pages/rules.md` / forum before relying on it.
- INFERENCE (what is repeatable across independent authors): (1) thinking_budget 1024–2048 reduces per-task seconds and session timeouts without a measurable solve-rate change on 31B (sankalpsthakur, mobassir); (2) 40 tool calls repeatedly ends in no-score timeouts (dheerajpiduru, jnliang ×2, lucifer19, mathleteutd scored 6); (3) asking for text before tool calls ends sessions; (4) a `timeout 20` guard on reproduction commands rescues hanging tasks; (5) `include_thoughts: false` is harmful.
- INFERENCE: nothing in the public notebook record measures skill-script localisers or existing-test-based verification as a repeatable gain; the one measured localisation skill (jnliang) scored 0.15 in a single draw, and the top-team repo-tools bundle (Specian) has no published paired evaluation.

### Gaps
- No public measurement of parallel attempts / sample-and-select / voting on 31B was found in any notebook or dataset.
- Luis Specian's `gemma4-moving-failures` repo-tools bundle: no repeated-draw mean available; 0.24 is a best-of-39 score.
- muhammedidris28's LocBench-129 dataset and `gemma4-agent-runs` (Idris v30/v31, rank 3 at 0.24 with 25 submissions) were not pulled in this window; they may contain repeated-draw data.
- Japan Open Data Lab's forum post is not held locally.
- The mobassir intervention-ledger table itself is rendered output I did not extract; only its prose summary is quoted.

---

## Q5. Concurrency on the vLLM server / whether ParallelAgent sends concurrent requests in the eval harness

### Takeaway
No public measurement of 2–4 concurrent streams on the scorer's 4×L4 vLLM server, and no evidence either way about `ParallelAgent` request concurrency in the eval harness, was found. What exists: single-stream decode rates, the fact that the starter notebook drives tasks one at a time, and local-eval authors running 4–8 tasks concurrently on other hardware.

### Cited Findings
- MEASURED single-stream decode on scorer-like hardware: "Call time is decode time: about 1.3 s plus 29.7 s per 1,000 completion tokens in these traces. Calls above 1,000 completion tokens are 5.5% of calls and 24% of call seconds." (≈34 tok/s) — [sankalpsthakur](https://www.kaggle.com/code/sankalpsthakur/gemma-4-agent-a-setting-change-looks-like-a-rerun)
- Local note, same order of magnitude: "0.0315 s/token (about 30 tok/s), R2 0.82; generation explains about 90% of time". — `research/wf/runtime_risk.md:90`
- Starter notebook vLLM config: `max_model_len=32768`, `gpu_memory_utilization=0.90`, `tensor_parallel_size=tp_size`, `enable_lora`, `scheduler_reserve_full_isl=False`; no explicit `max_num_seqs` in the shown config; tasks are driven through `concurrent.futures.ThreadPoolExecutor(max_workers=1)`. — `kernels/ryanholbrook_getting-started-gemma-4-developer-agent/nb.txt` lines 253-271, 308
- Local-eval authors do send concurrent agent sessions to one vLLM server: purnimapathak15's 72-task scorer uses `CONCURRENCY = 4` with `asyncio.Semaphore(CONCURRENCY)` — `research/facts/purnimapathak15_score-gemma4-agent-on-72-scorable-tasks/...txt` lines 330, 346; gluzdov: "All runs used one A100 with eight tasks in parallel" and "A100 times with eight parallel tasks are not the competition's times" — `research/facts/dmitriigluzdov_gemma-4-task-soundness-serving-and-evaluation/...txt` lines 106, 199; arsen123: "Both arms ran concurrently on one A100 (5 agents per arm), unlike the official 4×L4 environment ... Heavy concurrency is a plausible timing problem, **not a proven cause**" — [arsen123](https://www.kaggle.com/code/arsen123/gemma-4-reproducible-bundles-and-evidence-audit)
- Local runtime note: break-even slowdown multipliers at an 8.0 min cap are 1.10 for "profile A (Kaggle L4 sequential)" vs 1.28 for "profile B (workstation, 3 concurrent)". — `research/wf/runtime_risk.md:105-106`
- ADK runs multiple tool calls from one assistant message as asyncio tasks (tool-level parallelism only). — `research/wf/adk_internals.md:255-256`
- Multi-agent runtime anecdote: a "Two-Stage SequentialAgent v1.0" submission ended "Notebook Timeout". — sumitdevai `evidence/our_submissions_history.csv`

### Inferences
- INFERENCE: vLLM continuous batching demonstrably serves 4–8 concurrent agent sessions in public local evaluations, so concurrent requests are technically served; but per-stream speed under 2–4 concurrent streams on 4×L4 with tensor parallelism is not published, and whether the scorer's ADK build executes `ParallelAgent` branches as truly concurrent LLM requests is unknown. Any parallel-attempt design therefore carries an unquantified 12-hour-limit risk (authors already report ≥1.36× optimistic local runtime projections and ~20% no-score rates for 40-call bundles).

### Gaps
- Throughput per stream at 2, 3, 4 concurrent requests on the scorer hardware.
- Whether the harness's per-task limits (28 tool calls, minutes cap) are counted per session or per sub-agent under ParallelAgent.
- Adam Johnson's reported time cost (forum-only).
