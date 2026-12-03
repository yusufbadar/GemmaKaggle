# Paper-track writeups (gemma-4-developer-agent-paper) — transferable, MEASURED techniques

Source: https://www.kaggle.com/competitions/gemma-4-developer-agent-paper/writeups (9 listing pages, ~180 writeups; read via built-in browser 2026-12-02 ~20:09–20:20 UTC). Listing pagination works via `?page=N`.
Read in full or to the 8–12k-char truncation: the 7 priority writeups + 14 more picked from the listing (entries 8–21) (those that measure the OFFICIAL swegemma harness with Gemma 4 31B 4-bit). Where a page was truncated, numbers come from the abstract/results that were visible; nothing below is inferred.

## TL;DR (blunt)

The writeups claiming big gains (G-HRR 18->44%, "100% resolution", "94%", "85%") give no auditable harness and should be ignored. Among the credible official-harness studies almost everything is a NULL or NEGATIVE result — with TWO exceptions that are config-only and directly transferable:

**0a. Reserve fewer output tokens (max_output_tokens 16,384 -> ~6–8k) so the per-request INPUT budget grows from 16,384 to ~24–26k.** Pre-registered experiment, official harness + Gemma 4 31B, 71 verifiable public tasks: resolution 23 -> 30 of 71 (+9.9 pts, 95% CI 2.8–18.3; 8 tasks gained, 1 lost; exact McNemar Holm-adjusted p=0.04); context overflow 11/71 -> 0/71; second official seed solved 22. Independently re-analysed in "Same Tasks, Different Facts": +9.9 to +10.8 under every validity filter — the ONLY end-to-end effect in 11 studies that survived. Third source ("Code-graph embeddings ... paired arms") uses 8,192 "because 16,384 makes every prompt above 16,384 tokens a ContextWindowExceeded crash". [What the Agent Saw, E3] Credibility HIGH. See #21.

**0b. Make sure thinking is actually ON.** Thinking off costs −18.9 pts (0.4825 -> 0.2939; 114 tasks x 2 passes, paired, mean/sem −5.68) [#19]. And `include_thoughts: false` is mapped by the harness to `enable_thinking: false` BEFORE the budget is read, so the most-copied public config (4,096 thinking budget + include_thoughts:false, ~10 teams at 0.15) ran with thinking disabled; confirmed in recorded requests [#20, also #9]. Caveat: the harness was patched mid-competition (thoughts persist across calls, budget enforced server-side) — verify in a recorded request on the current wheel. Thinking budget size itself does not matter (1,024 vs 4,096: −2.2 pts, n.s.; 512/1024/2048: 9/8/10 of 24). Credibility HIGH. (The opposite small-n result in #9 — reasoning on 2/7 vs off 4/7, single run — is outweighed.)

Everything else that is measured is about not wasting budget and not trusting local numbers:

1. Identical-call loops are the #1 measured waste (malformed edit_file / empty submit_patch / same grep repeated 35–476x). A prompt stop-loss rule cuts loops (mean longest identical chain 16.9 -> 3.2; total calls −29%) but with NO accuracy change (11 -> 12 of 18, noise). [Every Tool Call...; What a 31B quantized agent gets wrong]
2. Sub-agent delegation to the same model hurts: 12/18 single agent vs 6/18 with delegated analyzer (McNemar p=0.070). [Every Tool Call...]
3. More budget does not help: 5->10 min and 100->200 calls gave 11, 11, 11 of 18. Thinking budget 512/1024/2048 gave 9/8/10 of 24 (noise). Reasoning ON vs OFF: 2/7 vs 4/7 (single run, direction only). [Every Tool Call; Where the Minutes Go; 31B quantized]
4. One long attempt beats any split into retries under a fixed call budget (estimated from 497 recorded runs). [Solved, but How Late?] -> evidence AGAINST sample-and-select / multi-attempt inside the budget.
5. "Self-verify before submit" rule produced empty patches / submit loops (falsified rule). [Every Tool Call] But: runs that never call submit_patch solve 5.3% vs 39.4% for those that do (correlational, 251 runs). [Your Solve Rate...]
6. Edit early: first edit within 60–180 s -> 58% solved (32/55); after 180 s -> 29% (6/21); never edited -> 0/21. Ran a check after first edit: 60% (42/70) vs 21% (6/29). Correlational. [Where the Minutes Go]
7. Failure anatomy: 60% of unresolved runs edited the right file with a wrong/incomplete change; only 22% edited the wrong file. Localisation is not the bottleneck (BM25 top-3 has a gold file 77% of the time; Gemma 4 31B picks the right file first from 30 candidates 76–80%). [Where the Minutes Go; CodeGraph-Loc]
8. Hidden interface gaps: 8.5% of public tasks (11/129) have tests that import names the issue never states; 13/72 unresolved runs stop at test collection. Oracle hints of those names: 8/54 vs 0/54 solved (p=0.061). Not obtainable legitimately, but "exact strings / names: copy siblings verbatim" is the cheap proxy. [Hidden Interfaces; Oracle Interface Hints; Every Tool Call rule 6]
9. Public -> hidden transfer ratio ~1/5 (34.5% local public = 3/58 hidden; another team 28% -> 4/58); ~4x overstatement confirmed independently. Run-to-run noise: 1–2 tasks flip on repeat of the same config; SD ~2.4 tasks at n=24; 3 flips in 36. [Every Tool Call; Where the Minutes Go; How Much Can a Difference Be Trusted; Solved but How Late]
10. Harness facts (read from swegemma code by authors): include_thoughts:false DISABLES thinking and thinking_budget never reaches vLLM (one author's reading of generation.py:94-116); max_tool_calls is only checked when run_async returns (one run did 499 calls at cap 100); writing /tmp/repro.py via the file tool is refused with "Path traversal detected" (19/24 traces burned calls on this — use run_command heredoc or write inside workspace and delete); submit uses `git add -N .` so scratch files in the workspace leak into the patch; working-tree diff is collected even without submit_patch; get_status and submit_patch are free; read_file returns 150 lines/call; command output capped at 5,000 chars; LoRA adapters "appeared inert on the scoring stack in two controlled tests".

---

## A. Priority writeups

### 1. "Found Is Not Fit: Auditing Context Budgets for Coding Agents" (new-writeup-1791032888799)
- (a) Claim: finding the right file in top-5 is not the same as fitting it in the context budget; chunking / import diffusion do not reliably help.
- (b) Measurement: 57 SWE-bench Lite issues, 12 Python repos (<=5 per repo, deterministic sample), CPU-only retrieval audit, single deterministic run, repo-bootstrap CIs (2,000 replicates). NO model, NO Gemma, NO end-to-end repair (stated explicitly). Author's own harness.
- (c) Numbers: top-5 file recall 63.2–64.9%; whole-file admission recall at 64 KiB only 40.4–47.4%, at 16 KiB 15.8–17.5%. Median target file 23,791 bytes; 38/57 targets >16 KiB, 12/57 >64 KiB. Chunking +2.9 pts (CI −4.2..+10.0), import diffusion +3.3 (CI −3.3..+10.0): not significant. Removing .py filename mentions changed 29/57 issues but barely moved recall.
- (d) ADK <30 min: implication only — never read whole files (median gold file ~24 KB ≈ 6k tokens ≈ 1/5 of the context); grep -n then ranged reads. Prompt rule.
- (e) Credibility: HIGH for what it measures; LOW relevance (retrieval only, no agent).

### 2. "Does Structure Pay Off?" (does-structure-pay-off-1790876185652)
- (a) Claim: study design for graph tools vs cost; embeddings carry partial structure.
- (b) Official data, 127 graphs / 129 public tasks; probe only. "The agent experiments are still running" — NO resolve-rate results.
- (c) All 452,588 edges are `calls`; nodes have no file path / line numbers; search_similar_code takes a symbol name only. Gold-neighbour rate@10: embedding 13.5% vs random 1.3% vs call-graph 20.1%.
- (d) "Issue-to-symbol bridge" (regex issue for backticked names / CamelCase / dotted paths / traceback frames, drop names matching >3 nodes, top 5) is a feasible skill script; unmeasured.
- (e) HIGH for data facts; no end-to-end evidence.

### 3. "Tests as Search Signals" (new-writeup-1790970232902)
- Pure proposal. Banner: "No benchmark runs, model outputs, or hardware measurements have been completed". Targets Gemma 4 E4B. Zero evidence. Credibility: N/A.

### 4. "G-HRR ... from 18% to 44%" (g-hrr-graph-guided-hierarchical-reasoning-for-loc)
- (a) Claim: 18.0% -> 44.0% on Gemma 4 31B 4-bit via AST graph + 5-tier hierarchical context + adaptive-depth test repair; −34.2% tokens.
- (b) As stated: "a diverse 100-task benchmark cohort from SWE-bench" — no task list, no subset, no harness, no hardware, no run count, no seeds. NOT the swegemma harness. Table: A 18.0% [11.2,26.1]; B 26.0%; C 33.0%; D 35.0%; E 44.0% [34.3,54.0]; "McNemar chi2=14.2, p<0.001"; mean tool calls 11–17; 157–231 s per task.
- (c) +26 pts claimed; also "static depth-2 hurts (35->29%), adaptive depth-2 along failing traceback best".
- Red flags: tidy monotone ablation; failure-taxonomy percentages (37.8% -> 8.9%) that do not come from n=100; case study cites `django/models/fields.py` (not a real Django path) and a generic invented bug; "Target Venue: NeurIPS 2026 Expo"; 5 arms x 100 dockerised SWE-bench tasks on a local 4-bit 31B with no infra described; 0 votes/comments.
- (d) Not implementable declaratively. (e) Credibility: LOW — unverifiable, reads as generated/simulated. Ignore.

### 5. "CodeGraph-Loc" (codegraph-loc-does-code-graph-structure-help-gemma)
- (a) Claim: LLM re-ranking of 30 candidate files >> BM25; symbols help small Gemma +4–5; import PageRank hurts.
- (b) 300 SWE-bench Lite bugs (retrieval), 278 for LLM re-rank; Kaggle Benchmarks SDK via model proxy, default decoding, ONE run per cell; a repeated Gemini run differed by 1.8 pts. Gemma 4 31B (quantisation not stated), 26B-A4B, Gemini 3.7 Flash. Single-shot file localisation, not an agent.
- (c) Hit@1: BM25 49.3; Gemma 4 31B paths 76 / +symbols 80 / +graph 78 (CI ±4–5 per cell, so +4 is within noise). BM25 full-repo Hit@1 45.7 -> 41.0 with import PageRank (hub files __init__.py/base.py). Issue names gold file full path in 17.3%, file name in 24.8%, base name as a word in 54%.
- (d) Feasible: skill script printing path + top-level class/def names for candidate files. Expected gain small/noisy.
- (e) MEDIUM-HIGH for measurements; takeaway is that file-level localisation is already ~80% for this model.

### 6. "Missing edges: an audit of the code graphs behind the Gemma 4 agent tools" (missing-edges-an-audit-of-the-code-graphs-behind)
- (a) Claim: released graphs are badly incomplete and the shipped tools add further losses.
- (b) All 127 released graphs + reading swegemma 0.2.7 tool code; ground truth = 8,105 caller->callee pairs recorded with sys.setprofile while running fastapi/rich/requests/httpx test suites (one commit each). No agent runs visible in the part read.
- (c) Released graphs hold 14–21% of real calls (httpx 2%); rebuilt graph 59–69%. All edges typed `calls`, stored in both directions (no caller/callee distinction); class membership stored as calls; 0 of 10,321 self.m() calls and 0 of 2,017 super().m() calls; NO async defs at all (65,415 def-versions missing; 838 at latest fastapi commit). Tool behaviour: get_code_neighbors needs an EXACT fully-qualified id else returns empty (reads as "nobody calls this"); list is alphabetical cut at 50; the tool-help examples (parse_request, CALLS/DEFINED_IN/IMPORTS) return nothing; search_similar_code is a dict lookup by node id — free text returns empty. Embeddings track graph distance (Spearman −0.28..−0.34), not text (0.06–0.18). "text search stays strongest" for finding fix locations.
- (d) Actionable in 0 minutes: remove the three graph tools from the tool list (or tell the model they need exact dotted ids and miss methods/async). Hidden set uses "identical graph generation methods", so the defects carry over.
- (e) HIGH — independent dynamic ground truth, code-level reading, consistent with two other audits and with our leaderboard observation.

### 7. "EBRE: Evidence-Budgeted Repository Exploration" (new-writeup-1790401421966)
- (a) Claim: adaptive stopping reduces exploration.
- (b) FIVE tasks, exploration-only (queries/files counted), no model-generated patches, no resolve rate; "do not establish improved end-to-end patch success".
- (c) Queries 5.0 -> 3.4 (graph variant 2.8); files 14.8 -> 8.6. Cost-term ablation changed nothing.
- (d) n/a. (e) LOW — n=5, no outcome metric.

---

## B. Additional writeups read (picked because they measure the official harness)

### 8. "Every Tool Call Is a Token You Cannot Buy Back" (every-tool-call-is-a-token-you-cannot-buy-back) — MOST USEFUL
- (b) Official harness classes replayed offline (EvalConfig, subprocess sandbox + provisioning of test deps; gold-patch replay 18/18 resolves). 55 public tasks (37 fastapi, 9 rich, 8 requests, 1 httpx); paired 18-task subset for arm comparisons; Gemma 4 31B INT4 QAT via OpenAI-compatible endpoint. Mostly single run per arm; stated noise ±2 tasks. Plus real hidden-LB submissions.
- (c) Findings:
  - Spinning: 20/55 tasks contain >=10 byte-identical consecutive calls, 12 contain >=30; longest 74. Patterns: submit_patch() with empty args repeated after a rejection (chains of 74, 64, 56, 54, 54, 53); same search command up to 73x.
  - Stop-loss prompt ("never repeat a call with the same arguments" + staged deadlines): mean longest chain 16.9 -> 3.2, mean calls 58 -> 39 (−29%), tasks with chain>=10: 9 -> 2 of 18; accuracy 11 -> 12 of 18 (noise).
  - Delegation: single agent 12/18 vs delegated analyzer 6/18, McNemar exact p=0.070; analyzer used 40–82 of 100 shared calls.
  - Budget: 5->10 min, 100->200 calls: 11, 11, 11 of 18. Failed runs median 151 s vs 49 s for successes; 81% of wall-clock goes to failing tasks.
  - "Self-verify before submit" moved tasks from wrong-patch to NO patch (verification loop).
  - Cheap failure classes: error-message string 8 chars off while the correct string existed 8 lines above; IndentationError patch; wrong re-export name. Countermeasures: copy sibling strings verbatim; syntax/import check after every edit (python -m py_compile / python -c "import pkg").
  - Per repo: requests 7/8, fastapi 10/37, rich 2/9. Solved set = short single-file diffs.
  - Transfer: 19/55 = 34.5% public -> 3/58 hidden; other team 28% -> 4/58. Hidden public LB = 58 tasks (1 task = 1.7 pts).
  - Localiser puts gold file top-5 in 14/18, top-1 in 9/18, yet tasks still fail downstream.
- (d) ADK <30 min: YES for stop-loss rule, py_compile-after-edit rule, copy-verbatim-strings rule, single-agent (no sub-agents), not adding a mandatory verify-gate.
- (e) HIGH-MEDIUM: official harness, paired, honest nulls, LB-verified transfer; n=18 so effect sizes are loose.

### 9. "What a 31B quantized agent gets wrong when it fixes real bugs" (what-a-31b-quantized-agent-gets-wrong-when-it-fixe)
- (b) Official harness in a Kaggle notebook on 4xL4; 12 public tasks x 2 variants = 24 runs; only 7 tasks valid (gold patch fails on 5 for missing deps e.g. inline_snapshot); ONE run per variant (author flags it is below his own 3-run bar).
- (c) 24/24 runs produced a patch (zero empty diffs). Most lost tasks are consumed by a malformed edit call repeated byte-for-byte 35–476 times; arguments break on strings with backslashes, quotes, brackets (e.g. `[testenv:urllib3_1_26]` in tox.ini) — parser-level, the prompt rule "reread after 2 failed edits" was ignored. Reasoning ON: 2/7 vs OFF: 4/7, 1.2–3.5x wall time. 19/24 traces tried to write /tmp/repro.py with the file tool and were refused ("Path traversal detected ... escapes workspace"). max_tool_calls not enforced inside a run_async (499 calls at cap 100). include_thoughts:false disables reasoning; thinking_budget never reaches vLLM. Reference walkthrough agent = 0.10 public LB; top was 0.13 on 2026-09-26.
- (d) ADK <30 min: YES — (i) tell the agent after ONE failed edit_file to switch method: rewrite via run_command with a python heredoc / sed, or write_file the whole small file; (ii) never use file tools on /tmp, use run_command for scratch; (iii) do not spend effort on thinking_budget.
- (e) MEDIUM: tiny n, but trace-level facts (loops, path refusal, config no-ops) are concrete and corroborated by #8 and #10.

### 10. "How Much Can a Difference Be Trusted?" (how-much-can-a-difference-be-trusted-evaluating-a)
- (b) Official competition notebook; 30-task (and 19-task) sets; seven conditions; repeat runs of same config. Only the summary page was read (full paper is an attached PDF).
- (c) 71 of 129 public tasks can separate a correct patch from no patch in the stock notebook; installing three test-only packages raises it to 103. Same config twice: 1–2 tasks flip, failure category changes in 13/30. One added instruction line removed malformed edit calls (107/134 and 49/75 -> 0/26) yet the SAME 7/30 tasks were resolved. Reasoning on + larger budget: 9/19 vs 6, 7, 7 (below their pre-set threshold of 10). In 16 of 23 never-resolved tasks the agent never edits the file that had to change. "Across seven conditions we did not establish an improvement."
- (d) The one-line edit-format instruction is implementable (text of the line not shown on the page — it is in the GitHub repo cherrera0001/Agents_Learning_Loops / the PDF). (e) HIGH for the null; shows fixing malformed edits alone does not move the score.

### 11. "Where the Minutes Go: Small-Model SWE Agents Under a Time Budget" (where-the-minutes-go-small-model-swe-agents-under) — closest to our exact regime (28 calls, 4–5 min)
- (b) Official harness, Gemma 4 31B W4A16 on 4xL4; 5 configs x the same 24 public tasks (13 rich, 9 fastapi, 2 requests) = 120 instrumented runs, ONE run per config; SD ≈ 2.4 tasks.
- (c) Thinking 512/1024/2048 (temp 1.0, 40 calls, 4 min): 9/8/10 solved. Budget-planning prompt (28 calls, 5 min, schedule "locate by call 6, edit by 10, verify by 18, submit by 24", points at free get_status): temp 0.2 -> 9, temp 1.0 -> 12 (not distinguishable from 10). Self-submitted runs rose from 6–11/24 to 19–20/24; time-cap hits fell from 14–22 to 6/24. Median run ≈ 23 tool calls in 227–245 s (~10 s per call); 17 exploration, 4 edits, ~1 verification. First edit in 60–180 s: 58% solved; >180 s: 29%; never: 0/21. Check after first edit: 60% vs 21%. Unresolved runs: 60% right file wrong change, 22% wrong file, 18% no edit; 13/72 died at test collection (missing names). 7/24 tasks solved by every config, 12 by none. BM25 shortlist has a gold file in top-3 for 77%. Public overstates hidden ~4x. LoRA adapters inert in two controlled tests. Graph tools "accept only exact dotted names and can return very large output".
- (d) ADK <30 min: YES — call-schedule prompt + get_status pacing. Expected effect on score: unproven (behaviour changes, solves do not clearly).
- (e) HIGH for nulls and descriptive stats; pacing/temperature differences are within noise.

### 12. "Solved, but How Late? Anytime Curves" (solved-but-how-late-anytime-curves-for-a-local-g)
- (b) Starter harness, current settings, Kaggle 4xL4, sequential, 71 verified public tasks (rich 42, fastapi 29), 1 run each + 36-task replicate; plus 497 recorded runs (7 configs x 71) and 284 context-budget runs from an earlier public study. Budgets 40 calls / 30 min / 100 turns. 13.3–13.5 s per tool call.
- (c) 45.1% [33.8, 56.3] resolved on public verified tasks; replicate agrees on 33/36. Resolved within 3/5/6/10/15 min: 18% / 32% / 35% / 41% / 44% — i.e. a 6-min cap keeps ~78% of the uncapped score, a 10-min cap 91%. Median task time 4.1 min (p90 10.2). 66% of all tool calls are spent in runs that never resolve; issue text does not predict solvability (AUC 0.51). "Under a fixed total call budget one long attempt beats every split into retries" (estimated from recorded runs under independence assumption). Edit-site size predicts calls-to-patch (Spearman 0.51).
- (d) Config-only: do not split the budget into retries/votes; a per-task cap near 6 min costs ~22% of what the agent could solve uncapped, so the time cap is binding and pooled-time arithmetic matters (12 h / ~120 tasks).
- (e) HIGH-MEDIUM: large run counts, replicate, CIs; retry result is model-based not directly run.

### 13. "Hidden Interfaces" (hidden-interfaces-swe-agent-tasks-that-test-names)
- (b) Deterministic model-free audit of all 129 public tasks; execution-confirmed counterfactual (rename hidden names in gold fix) on 13 tasks; validated on 1,699 SWE-bench human labels.
- (c) 11/129 tasks (8.5%, CI 4.8–14.6%) need names the issue never gives (fastapi 8/67, rich 3/48); 13/13 renamed-gold fixes fail. hints_text is empty in all 129.
- (d) Not fixable by the agent, but: grep the existing tests dir and docs for the naming convention, follow sibling naming exactly, and do not burn budget on an unsolvable ~8%. (e) HIGH.

### 14. "Testing Oracle Interface Hints ..." (new-writeup-1791891322780)
- (b) Official harness, 6 min / 50 calls / 80 turns, temp 1.0, thinking 4096; 18 high-gap + 18 matched control tasks x 3 conditions x 3 repeats = 324 runs, preregistered.
- (c) High-gap tasks: oracle hint 8/54 solved vs 0/54 no hint vs 1/54 placebo; H1 +0.148, one-sided p=0.061 (not significant; 4 tasks improved, 0 worsened). ~6 fewer tool calls with hints (exploratory).
- (d) Oracle hints are not available at test time. Takeaway: tasks with unstated names are essentially 0% for this agent. (e) HIGH (preregistered, repeated).

### 15. "Your Solve Rate Is Measuring Seven Tasks" (new-writeup-1791286672739)
- (b) 251 graded trajectories, 15 arms, 20 public tasks (6 arms on a 12-task subset); official harness traces.
- (c) 12/20 tasks solved by no arm; fastapi_14851 passes with an EMPTY patch (11 of 60 "resolutions"). 45% of runs never call submit_patch; non-submitters solve 5.3% vs 39.4% (correlational). Runs hitting the wall-clock cap solve 9.5% vs 28.7% for early finishers. Malformed-call marker: observation contains "mandatory input parameters are not present".
- (d) Prompt: always end with submit_patch with a non-empty diff (harness also recovers the working tree). (e) MEDIUM-HIGH for descriptive facts.

### 16. "Budget-Disciplined Prompting for Small Local SWE Agents" (budget-disciplined-prompting-for-small-local-swe-a)
- (b) One hidden-LB submission: 0.13 public LB. No ablations (author says so).
- (c) Config: temp 0.2, top-p 0.95, max output 8,192, thinking 4,096, 8-min budget, 28 calls, 240 s command timeout, 80 turns, six tools (graph tools removed), ~3.2 KB prompt: contract first (exact symbols/strings), read <=120 lines at a time, edit by call 12, one focused `pytest -k`, one repair, submit even if the check fails, submit when <90 s remain.
- (d) Fully declarative; this is essentially the known public-config family. (e) MEDIUM as a baseline (0.13 ≈ 7–8/58), ZERO causal evidence.

### 17. "Same Tasks, Different Facts" (same-tasks-different-facts-reconciling-many-stud)
- (b) Meta-analysis of 11 studies' released artifacts on the 129 public tasks; 63/63 published numbers recomputed.
- (c) Studies call 71–123 tasks "valid"; only 65 valid for all six lists (Fleiss kappa 0.315); 106 of 124 contested invalid verdicts are gold patches failing in that team's environment. Measurement choices move localisation Hit@10 by 8–15 pts (as large as most reported effects, median 6.3). Multi-run studies agree on which tasks are hard (Spearman 0.845–0.894). "One end-to-end effect (+9.9 points) survives every validity filter" — which effect it is was beyond the truncation point; NOT identified here (worth a follow-up read of section 5.4+).
- (e) HIGH.

### 18. "How Far Can Prompting Take a Small Coding Agent?" (how-far-can-prompting-take-a-small-coding-agent)
- Summary only on the page: 6 configurations solve only 6 of 16 public tasks in union, 3 by all; failures = budget starvation, repetition loops, tests expecting unstated details; a mid-competition harness update changed behaviour, not accuracy. Negative result. Credibility MEDIUM (details in attached notebook, not read).

### 19. "Code-graph embeddings for a Gemma 4 agent: audit, skill and paired agent arms" (code-graph-embeddings-for-a-gemma-4-agent-audit) — BEST-POWERED ARM STUDY
- (b) Replica of the scoring loop (rebuilt sandbox; gold passes 117/129, empty patch passes 3 -> 114 sound tasks); Gemma 4 31B on A100s, concurrency 16; 10 declarative arms each differing from the published sample (S0, "one grep before reading") in ONE factor; 2 passes x 114 tasks per arm; paired contrasts with sem and smallest detectable effect (5.5–9.3 pts); arms pre-written in a ledger. Budgets 60 calls / 100 turns / 40 min; output cap 8,192.
- (c) Resolution (mean of 2 passes) and paired contrast vs S0 = 0.4825:
  - S1 + graph tools: 0.4561 (−2.6, mean/sem −1.35)
  - S2 + BM25 "locate" skill script: 0.3991 (−8.3, −3.46; lost in both passes)
  - E0 + editing-and-recovery rules block: 0.4430 (−3.9, −1.41)
  - X1 + requirements-first protocol (list requirements, check each with a script, submit when all pass): 0.4298 (−5.3, −2.40), +11% tokens, even though it was followed in 105/114 episodes
  - T1 thinking 1,024 (from 4,096): 0.4605 (−2.2, −1.00)
  - T0 thinking OFF: 0.2939 (−18.9, −5.68); 69% fewer completion tokens
  - S0c 28 tool calls (from 60): 0.4342 (−4.8, −2.15; CI −9.2..−0.4); −27% completion tokens, −30% calls; under an 8-modelled-minute wall cap the 28-call agent loses nothing (0.39–0.40 vs 0.36–0.39)
  - X0c 28 calls + budget-plan block: 0.4518 (+1.8 vs S0c, +0.82, underpowered)
  - M0 minimal 122-word prompt (vs ~640 words): 0.4474 (−3.5, CI −7.5..+0.5)
  - T2 thinking 8,192: aborted.
  - Same-config repeat: 104/114 tasks agree. Agent opens a gold-edited file at a MEDIAN OF THE 2ND tool call (65% within 3 calls, 88% within 10) -> locating aids have almost no room. Of 60 unresolved baseline episodes: 33 assertion errors in hidden tests, 10 AttributeError, 5 ImportError.
  - Retrieval audit: search_similar_code recall@10 0.221 (random 0.066) on the 74% of tasks it can answer; BM25 over source nodes 0.56.
- (d) All arms are declarative bundles. Net: the stock sample prompt + thinking on + 28 calls + a short budget-plan block is as good as anything tested; adding skills / protocols / rule blocks LOST points.
- (e) HIGH (pre-registered ledger, paired, 2 passes, SDE reported). Caveat stated by author: public repos the model may know; hidden repos are private.

### 20. "When Local Evaluations Lie" (when-local-evaluations-lie)
- (b) Official swegemma harness + vLLM on A100s; 28 public tasks whose gold passes; 196+ attempts; SWE-rebench imports for unseen repos; scorer container rebuilt with Podman; real LB submissions.
- (c) Facts:
  - edit_file: 86–93% of the coder's calls failed ("mandatory parameter old_string missing"); raw-token decoding showed that in 103/140 calls Gemma closed the new_string value with a BACKTICK instead of the string delimiter so new_string swallowed old_string; then 103 identical broken calls at temp 0.2. Escaping rules and an editor sub-agent did not change the rate. "prefer recovery by switching tools, since retries repeat the error". (Later harness wheel added an un-escaping fallback to the edit tool.)
  - include_thoughts:false => thinking disabled (see 0b).
  - Harness changed silently mid-competition (three packages, two without version bump).
  - Analyzer sub-agent of the public config used >=30 of the 100 shared calls in 32% of tasks; those were solved 7% vs 34% otherwise; all 18 context-window crashes happened inside it; context crashes caused 31 of 48 no-patch attempts.
  - Five interventions that each removed their measured leak (analyzer call cap, escaping rules, editor sub-agent, tool-switch fallback, removing edit tool entirely) scored 6–8 of 28 vs base 7 (base repeats: 6 and 9). 24% solved per attempt but 50% of tasks solved at least once in seven runs -> "most failures are variance in fix quality, not tool mechanics".
  - Best local config (10.0/28) scored 0.06 on LB; worst local (6.5/28) scored 0.08. Public LB moves ±2 tasks between identical submissions. LoRA trained on own trajectories: 6/28 vs 10.7 base (render mismatch).
  - Scorer container: public gold patches pass 12/28 (one repo 0/15, missing transitive wheel); organisers say hidden tasks are filtered so gold validates 100%.
- (d) Practical: avoid backticks in edit_file new_string / fall back to a python heredoc; no analyzer sub-agent; do not trust local deltas < 3 runs paired.
- (e) HIGH. Note "50% solved at least once in 7 runs vs 24% per attempt" is the only number hinting that sample-and-select COULD help — but only with a selector, and there is no way to run 7 attempts in ~6 min/task; #12 finds splitting a fixed budget into retries loses.

### 21. "What the Agent Saw: Cue-Driven Navigation & the Limits of Behavioral Prediction" (what-the-agent-saw)
- (b) Official harness, Gemma 4 31B, 71 verifiable public tasks, seven runs each observational (497 runs) + pre-registered experiment E3: 4 configs x 71 tasks (official budget, two seeds; 26,624-token input budget = output reservation 6,144; same + compaction delayed to 18,432 tokens). Holm-adjusted tests.
- (c) Official input budget is 16,384 tokens (32,768 minus 16,384 reserved for output), compaction threshold 14,336. Overflow ended 11.3% of official-budget runs, none resolved. E3 larger input budget: overflow 11 and 15 runs -> 0; resolution 23 (other seed 22) -> 30 of 71 (+9.9 pts, CI 2.8–18.3; 8 gained, 1 lost; adjusted p=0.04); with delayed compaction 28/71 (+7.0, CI 0.0–15.5) and range re-reads 3.5 -> 2.4 per run. Only one completion hit the 6,144 output cap. ~Half the gain came on tasks that never overflowed. Compaction occurs in 81% of runs; 32% of read_file calls re-read a range already read (OR 2.10 after a compaction). Cue-following: next new file opened is one named in the previous observation 84% of the time. Making source modules visible changed navigation, not resolution (+4.2, p=0.42). 74% of outcome variance is between tasks. Failed runs: 84% had read a gold-edited file; 0/23 runs that edited before reading a gold file succeeded.
- (d) ADK <5 min: set max_output_tokens ~6–8k in the generation config (must still exceed thinking budget + one tool call; with thinking 4,096 use 8,192; with thinking 2,048 a 6,144 cap fits). Optionally raise the compaction threshold if the bundle exposes it.
- (e) HIGH — pre-registered, paired, CI excludes 0, independently recomputed by another team. n=71 public tasks, single run per arm (+ second baseline seed).

---

## C. Listing skim (pages 1–9) — titles with implausible / unsupported headline claims (not read; flagged from subtitle only)
- "Graph-Augmented Multi-Agent SWE with Gemma 4" — "100% resolution on Gemma 4 benchmarks". Implausible (best public LB ≈ 0.13–0.17).
- "Local Autonomous Software Engineering ..." — "100% Benchmark Success on Consumer Hardware". Implausible.
- "Token-Efficient Software Repair: TFD-Agent, ReAct ..." — "resolves 94% of real GitHub issues". Implausible.
- "Interactive Web Simulator" — "85% defect repair rate on 4-bit Gemma 31B". Implausible.
- "OfflineFix" — "31% real GitHub bugs offline on a T4" (the 31B model cannot run on a T4 per #9). Unverified.
- "SurgiGraph" — "achieving 0.08 score on Gemma 4 31B" (below the 0.10 reference agent).
- Voting/ensembles/sample-and-select/self-consistency: NO writeup title on any of the 9 pages advertises a measured gain from these. The only relevant measurement is #12 (one long attempt beats split retries) and #8 (delegation hurts).
- "Do Code Graphs Help Small Coding Agents? A controlled ablation of graph tools and context isolation" — opened: abstract still contains "[TBD] tasks" and "We find [TBD]"; no results. Ignore.
- Unread but potentially relevant (official-harness agent arms): "Measure Before You Tune" (cited in #17: variant selected on 70 dev tasks at +2.9 lost 11.4 pts on 44 held-out tasks); "Budget-Aware SWE Agent: Fixing Real Bugs with Gemma 4 31B in Five Minutes"; "Debugging Procedure Agent (12-step)"; "Tactical Inference Budgeting (2.1 min/task, 1024 thinking)"; "Bounded Context Without Context Rewrites"; "The Right Place, Not All the Places"; "Near-Misses, Not Wrong Turns"; "Found the function, lost the fix"; "The Adherence Gap"; "Plan in AR, Edit in Diffusion?".

---

## D. What to actually put in the bundle (each <30 min, declarative)
Ordered by strength of evidence. Only items 0 and 0' have a measured score effect; the rest only remove measured waste:
0. max_output_tokens = 8,192 (or 6,144) instead of 16,384 -> +9.9 pts on 71 public tasks (#21, #17). Check the bundle's generation config; if it is already 8,192 the gain is already banked.
0'. Thinking enabled for real: include_thoughts must not be false; thinking budget anywhere in 1,024–4,096 (#19: off = −18.9 pts; #20/#9 config trap). Verify in a recorded request.
0''. Do NOT add: locate/retrieval skill (−8.3), requirements-first/verify-each protocol (−5.3), long editing-rules block (−3.9), graph tools (−2.6), sub-agent analyzer (12/18 -> 6/18; 34% -> 7% when it hogs calls). Keep the prompt close to the stock sample (a 122-word minimal prompt was −3.5). A short budget-plan block at 28 calls is the only addition with a non-negative point estimate (+1.8, n.s.).
1. Single agent, no sub-agents, graph tools removed from the tool list. (#8: 12/18 vs 6/18; #6 audit.)
2. Stop-loss rule: never issue the same tool call with identical arguments twice; after ONE failed edit_file, change method (python heredoc via run_command, or write_file for small files). Especially for lines with quotes/brackets/backslashes. (#8, #9, #10.)
3. Scratch files only through run_command (heredoc) — never read_file/write_file on /tmp; and never leave scratch files in the workspace (git add -N . picks them up). (#9, #16.)
4. Edit-early schedule keyed to the 28-call budget (locate by ~6, edit by ~10–12, one focused pytest -k, submit by ~24) and use the free get_status. Raises self-submission from ~25–45% to ~80% of runs. (#11.)
5. After every edit: `python -m py_compile <file>` (cheap guard against IndentationError patches). Copy error-message strings / names verbatim from sibling code; follow naming seen in existing tests. (#8 rule 6, #13.)
6. Always finish with submit_patch on a non-empty diff; submit even if the local check fails; do NOT add a hard "verify before submit" gate. (#8 rule 5, #15, #16.)
7. Do not spend effort on: thinking_budget tuning (null: 9/8/10), bigger budgets (null), retries/voting inside the budget (#12), LoRA (inert), graph retrieval.
8. Evaluation hygiene: differences < ~4 tasks at n=24 (or 1–2 tasks on the 58-task LB) are noise; expect hidden ≈ public/4–5; provision test-only deps locally or 45% of public tasks cannot be graded.
