# Literature digest: SWE-agent techniques for small/open-weight models under a 28-call / 5-min / 32k budget

Conventions: **MEASURED** = number from a cited source. **SPECULATION** = my inference/arithmetic, not from a source. Target setting: Gemma 4 31B 4-bit on vLLM (~30 tok/s/stream, ~2.1x aggregate at 3 streams), 32k ctx, <=28 tool calls, ~5 min, Google ADK declarative bundle, baseline ~17%, tasks bimodal.

Bottom line up front (details + citations below):
1. Oracle-free selection captures roughly half of the best-of-N headroom across papers (DEI ~0-79% at N=2-3 depending on agent; SWE-Gym 53% at k=8; R2E-Gym 55% at k=26; CodeMonkeys 48% at 10). At N=2-3 measured selected gains are +0 to +7 pts absolute.
2. Scaffold structure matters more than sampling for ~32B models: Qwen2.5-Coder-32B zero-shot is 3.0% (Lite) in free-form OpenHands vs 19.0% in the structured MoatlessTools workflow.
3. Cheap deterministic ACI guardrails are each worth 2-8 pts in SWE-agent ablations (lint-gated edit +3.0, capped search +6.0 vs iterative, 100-line window +5.3 vs full file, last-5-observation history +3.0).
4. Existing regression tests are the best cheap selector signal (+4.5 pts in R2E-Gym's execution verifier; +1.3 pts in Agentless); model-written repro tests are wrong more than half the time even with GPT-4o.
5. BM25 on raw issue text gets the gold file at top-1 only 40% of the time on Lite (64% top-5, 75% top-10): good as a free hint, not as a replacement for localisation.

## Q1. Sample-and-select: gains from 1 -> 2/3/5 samples, oracle gap, and which oracle-free signals work

### Takeaway
At N=2-3, any-of-N oracle is +5 to +10 pts over a single run, and an LLM judge recovers 0-80% of that (median about half). Test-execution signals (existing regression tests first) beat pure patch-text voting and pure LLM judging; the big published wins (Agentless, CodeMonkeys, R2E-Gym) use 10-40 samples and do not fit our budget, but their N<=3 analogues do.

### Cited Findings (MEASURED)
- DEI, same agent re-run N times, SWE-bench Lite. Format: single-run avg / oracle Union@N / LLM-judge-selected:
  - Agentless: N=2 19.5 / 24.7 / 22.0; N=3 20.3 / 28.0 / 24.0; N=5 20.5 / 31.3 / 23.7; N=10 20.4 / 34.7 / 26.0
  - Aider: N=2 22.3 / 27.0 / 22.3; N=3 21.6 / 29.0 / 22.0; N=5 22.1 / 35.3 / 25.3; N=10 21.7 / 38.0 / 24.7
  - Moatless: N=2 15.0 / 21.3 / 20.0; N=3 15.9 / 26.0 / 23.0; N=5 15.5 / 30.3 / 25.7; N=10 15.9 / 35.3 / 26.3
  — [DEI, arXiv 2408.07060](https://arxiv.org/html/2408.07060v1)
- DEI judge design: LLM gives each candidate a 1-10 rubric score from issue text + retrieved code context + code before/after patch; candidates ranked by mean over 10 votes (default). Requiring explanations before the score helped: Agentless 26.0 vs 23.0, Aider 24.6 vs 23.3, Moatless 25.6 vs 25.3, open-agent pool 34.6 vs 32.3. — [DEI](https://arxiv.org/html/2408.07060v1)
- DEI across 10 different agents: average 26.7%, oracle union 54.3%, DEI-selected 35.7%. — [DEI](https://arxiv.org/html/2408.07060v1)
- Agentless (GPT-4o, Lite, 40 patches = 4 location sets x [1 greedy + 9 at T=0.8]): normalised-patch majority voting alone 77/300 (25.67%); + regression-test filter 81 (27.00%); + reproduction-test filter 96 (32.00%). Any-of-40 oracle = 126 (42.0%). Text says 1 greedy sample per location set gives "about 80" fixes and performance plateaus around 40 samples. — [Agentless, arXiv 2407.01489](https://arxiv.org/html/2407.01489v2)
- Agentless patch normalisation before voting: parse old and new code to AST, unparse to canonical source with docstrings removed (so whitespace, newlines, comments are ignored), then take the textual diff of the canonicalised code; vote on identical diffs. Voting is applied after test filtering. The "80 with 1 greedy sample per location set" figure (4 patches total) is described in the context of voting after test filtering; the paper does not state the exact configuration. — [Agentless](https://arxiv.org/html/2407.01489v2)
- Agentless reproduction tests: 213/300 (71.0%) issues got a test printing "Issue reproduced" on the original repo; only 94 print "Issue resolved" once the ground-truth patch is applied (31.3% of all issues, ~44% of the 213). — [Agentless](https://arxiv.org/html/2407.01489v2)
- Augment's open-source SWE-bench Verified agent (65.4%) uses OpenAI o1 as a "majority vote ensembler": it is shown the candidate diffs and asked to pick the most common solution; CLI default is 8 candidates. The README gives no single-run score, so the ensembling gain cannot be computed from it. — [augment-swebench-agent README](https://github.com/augmentcode/augment-swebench-agent)
- SWE-Gym (fine-tuned Qwen2.5-Coder-32B, OpenHands, Verified): Pass@1 20.6; oracle Pass@8 37.8, Pass@16 42.8; learned-verifier Best@8 29.8 (LoRA; 27.2 full fine-tune), Best@16 32.0. Candidates sampled at T=0.5. A verifier trained only on off-policy (Claude/GPT) trajectories plateaus around 22. — [SWE-Gym, arXiv 2412.21139](https://arxiv.org/html/2412.21139v2)
- SWE-Gym MoatlessTools + learned verifier, Lite, k=8: 7B 10.0 -> 13.3; 32B 19.7 -> 26.3. — [SWE-Gym](https://arxiv.org/html/2412.21139v2)
- R2E-Gym (fine-tuned Qwen2.5-Coder-32B, Verified): Pass@1 34.4; oracle Pass@26 64.4. Execution-based verifier alone plateaus ~43.7; execution-free LLM verifier alone ~42.8; hybrid Best@16 49.4, Best@26 51.0. Regression tests alone raise the execution-based verifier 42.9 -> 47.4. Execution-free verifier given only the final patch scores 37.6 vs 42.8 when also given the trajectory. — [R2E-Gym, arXiv 2504.07164](https://arxiv.org/html/2504.07164v1)
- R2E-Gym on generated tests: for most problems fewer than 20% of generated tests are discriminative; "toxic" tests that rank wrong patches above right ones reach up to 10% of tests on some problems. — [R2E-Gym](https://arxiv.org/html/2504.07164v1)
- CodeMonkeys (Claude 3.5 Sonnet, Verified): 10 edit + 10 test state machines per issue (each up to 8 iterations); coverage/oracle 69.8%; random selection 45.8%; final selection 57.4%; total ~$2,292 for the benchmark. Model-only selection without test-based top-3 filtering underperformed test-based majority voting; with filtering it beat it (values only in a figure). — [CodeMonkeys, arXiv 2501.14723](https://arxiv.org/html/2501.14723v1)
- CodeMonkeys ensemble over other systems' outputs: coverage 80.8%, random 60.9%, selected 66.2%, best member 62.8%. — [CodeMonkeys](https://arxiv.org/html/2501.14723v1)
- SWE-Search (MCTS over Moatless), Lite, base -> MCTS: GPT-4o 25.7 -> 31.0; GPT-4o-mini 13.0 -> 17.0; Qwen2.5-72B 18.0 -> 24.7; DeepSeek-V2.5 16.3 -> 21.0; Llama-3.1-70B 13.6 -> 17.7. Budget: up to 100 iterations, tree depth 20. LLM value function picked the correct finished solution 73% of the time; a 5-agent, 3-round debate discriminator raised that to 84%. — [SWE-Search, arXiv 2410.20285](https://arxiv.org/html/2410.20285v4)
- AutoCodeRover (GPT-4, Lite): 19.0% single run vs 26.0% pass@3 (oracle over 3 runs); 195 s and 37k tokens per task single-run. — [AutoCodeRover, arXiv 2404.05427](https://arxiv.org/html/2404.05427v3)

### Inferences (SPECULATION — my arithmetic)
- Selection efficiency = (selected - avg) / (oracle - avg), computed from the numbers above: DEI N=2: Agentless 48%, Aider 0%, Moatless 79%; N=3: 48%, 5%, 70%; SWE-Gym k=8 53%, k=16 51%; R2E-Gym k=26 55%; CodeMonkeys 48%. Rule of thumb: plan on capturing ~half of oracle headroom, with high variance at N=2-3.
- Our regime: 17% baseline with ~25% of tasks solvable implies per-run p ~ 0.68 on solvable tasks if the solvable set is really only a quarter (0.25 x 0.68 = 0.17). Independent best-of-3 oracle = 1 - 0.32^3 = 0.967 -> ~24%; at 50% capture -> ~20.5%. So realistic expected gain from N=3 sample-and-select is about +2 to +5 pts absolute, capped near the solvable fraction unless diversity enlarges the solvable set. It is a variance-reduction play, not a capability play.
- Does exact/normalised majority voting help at p = 0.3-0.6? P(at least 2 of 3 correct) = 3p^2(1-p) + p^3: p=0.3 -> 0.216 (worse than 0.3); p=0.5 -> 0.50 (equal); p=0.6 -> 0.648; p=0.68 -> 0.758. And that assumes every pair of correct patches is textually identical after normalisation, which is false in general. So at N=3 majority voting alone is neutral-to-harmful below p ~ 0.5. Agentless's own data point the same way: with 40 samples, voting alone reached 77 and test-based filtering added +19 (77 -> 96), i.e. most of the selection value came from execution, not from agreement. (Its "80 with 4 patches" figure probably includes test filtering, so it is not a clean voting-only comparison.) Use agreement as a high-precision accept signal (two normalised patches identical -> take it), and fall back to test evidence, then judge.
- Recommended oracle-free selection cascade for N=3, ordered by evidence strength: (1) drop empty/unparseable/syntax-failing patches; (2) drop patches that newly break existing tests that pass on the unpatched repo (R2E-Gym +4.5, Agentless +1.3); (3) if two normalised patches agree, take that; (4) otherwise a single T=0 LLM judge call with explanation-before-score (DEI: explanations +0.3 to +3.0), preferring the smallest patch on ties. Model-written repro tests are optional and low-yield for a 31B model: GPT-4o's were valid for only 31% of issues.
- Implementation under budget (ADK): a fully agentic 3x rollout does not fit — 28 calls / 3 = ~9 calls each, below the median 12 steps of resolved SWE-agent runs. What fits is the Agentless shape: `SequentialAgent[ localiser (shared, ~8-12 calls) -> ParallelAgent[3 patch-writer LlmAgents, no tools, output_key=patch_i, one at T=0 and two at T~0.8] -> one skill script call that applies each patch to a scratch copy, runs py_compile + the nearest existing test file, normalises, votes, picks -> submit ]`. Patch writers consume 0 tool calls; selection is 1 call. With 2.1x aggregate throughput, three parallel 400-token patch generations take ~19 s at ~21 tok/s per stream versus ~13 s for one.
- Cannot be implemented in budget: CodeMonkeys (10x10 state machines, ~$4.6/issue by my division), R2E-Gym at 16-26 rollouts of 40 steps, SWE-Search (100 iterations), Agentless at 40 patches + 40 repro tests, DEI's 10 judge votes per candidate, any learned verifier (needs training data and a second model).

### Gaps
- No source found reporting oracle-free selection at N=2/3 where the *selector* is a 7B-32B model; DEI's judge is GPT-4-class. SWE-Gym/R2E-Gym k=2,3 values exist only as figure curves.
- Agentless does not report how often the regression filter rejects a correct patch (false-reject rate), only the net +4 instances.
- Augment publishes no with/without-ensemble delta in its README; Refact and "trajectory ensemble" numbers were not retrieved in the time available.
- If the Agentless "80 at 4 patches -> 96 at 40 patches" reading is right (configuration not confirmed by the paper), then a 10x increase in samples bought +5.3 pts with GPT-4o; treat as indicative only.

## Q2. Temperature and diversity

### Takeaway
Every sample-and-select system keeps one greedy sample and draws the rest at T = 0.5-0.9; selectors/judges run at T=0. Measured single-run quality is not clearly worse at T up to 0.8 — run-to-run noise dominates.

### Cited Findings (MEASURED)
- Agentless: 1 greedy + 9 samples at T=0.8 per location set. — [Agentless](https://arxiv.org/html/2407.01489v2)
- R2E-Gym: 1 trajectory at T=0, 25 each at T=0.8 and T=0.9. — [R2E-Gym](https://arxiv.org/html/2504.07164v1)
- CodeMonkeys: T=0.5 (Claude) / 0.6 (DeepSeek-V3) for generation; T=0 for relevance, ranking, selection. — [CodeMonkeys](https://arxiv.org/html/2501.14723v1)
- SWE-Gym: evaluation at T=0; verifier candidates at T=0.5; gpt-4o successful trajectories on SWE-Gym Lite (30 turns) by temperature: 0 -> 19, 0.2 -> 11, 0.3 -> 17, 0.4 -> 21, 0.5 -> 18, 0.8 -> 20; on full SWE-Gym (50 turns) T=0 4.55% vs T=1 7.71% (different run configs). — [SWE-Gym](https://arxiv.org/html/2412.21139v2)

### Inferences (SPECULATION)
- For N=3: stream A at T=0 (keeps the baseline behaviour as one candidate), B and C at T ~0.7-0.8. If only one patch survives filtering, prefer A.
- Diversity from different localisation sets mattered more than temperature in Agentless (4x10 multi-location = 96 vs 40 samples from one greedy location = 88, MEASURED in the same paper). Cheap analogue: give patch-writer B the second-ranked candidate function as its focus.

### Gaps
- No temperature ablation found for a 7B-32B model on SWE-bench-style tasks, and none for Gemma.

## Q3. ACI design: which interface choices matter (SWE-agent / mini-SWE-agent)

### Takeaway
Deterministic tool-wrapper choices are worth 2-8 pts each with zero model cost; they are the highest-certainty changes available.

### Cited Findings (MEASURED) — SWE-agent, GPT-4 Turbo, SWE-bench Lite, default config 18.0%
- Edit command: with lint guardrail 18.0; without lint 15.0 (-3.0); no edit command 10.3 (-7.7).
- Search: summarised/capped 18.0; iterative (next/prev result) 12.0 (-6.0); no search tool 15.7 (-2.3).
- File viewer window: 100 lines 18.0; 30 lines 14.3 (-3.7); full file 12.7 (-5.3).
- Context: keep last 5 observations 18.0; full history 15.0 (-3.0); no demonstration 16.3 (-1.7).
- Shell-only baseline: 11.0%.
- 51.7% of trajectories contain at least one failed edit; an edit eventually succeeds 90.5% of the time overall but only 57.2% after one failed edit.
- Resolved instances take a median 12 steps; unresolved a mean 21 steps; 93.0% of resolved instances submit before the budget runs out (69.0% of all instances).
— [SWE-agent, arXiv 2405.15793](https://arxiv.org/html/2405.15793v3)
- mini-SWE-agent: bash-only (no tool-calling interface), linear append-only history, stateless `subprocess.run` actions, agent class ~100 lines; README claims >74% on SWE-bench Verified with frontier models; no small/open-model numbers given. — [mini-swe-agent README](https://github.com/SWE-agent/mini-swe-agent)
- Small models fail structurally, not just on reasoning: zero-shot Qwen2.5-Coder-32B in OpenHands had 27.0% empty patches and 16.7% stuck-in-loop on Lite (9.5% / 29.4% on Verified); 7B: 40.3% empty, 47.0% stuck (Lite). — [SWE-Gym](https://arxiv.org/html/2412.21139v2)
- Scaffold effect for the same 32B model, zero-shot, Lite: OpenHands 3.0% vs MoatlessTools 19.0% (24.3% empty patches). — [SWE-Gym](https://arxiv.org/html/2412.21139v2)

### Inferences (SPECULATION)
- mini-SWE-agent's bash-only result is a frontier-model result; SWE-agent's own ablation (shell-only 11.0 vs 18.0) and the OpenHands-vs-Moatless gap say weaker models need the guardrails. Do not go bash-only with a 31B model.
- Implementation under budget (ADK Python function tools, no extra calls): (a) `edit` does exact-string replace, then `ast.parse`/`py_compile`; on failure it reverts and returns the error plus the surrounding lines — the 57.2% recovery number says to make the first failure maximally informative; (b) `search` returns at most ~50 hits grouped as `file: count` then top lines, and tells the model to narrow if truncated; (c) `read` returns a ~100-line window with line numbers; (d) a `before_model_callback` that elides tool outputs older than the last 5 to stay under 32k; (e) loop guard: reject an identical repeated tool call and say so; (f) empty-patch guard: `submit` refuses an empty diff, and a forced-edit nudge fires around call ~18. Given 24-27% empty patches and 17-29% loops for zero-shot 32B models, (e) and (f) target the largest structural failure buckets.
- The 28-call cap is not the binding constraint on solvable tasks (median 12 steps when resolved); time is. Spend the budget on fewer, better-informed calls.

### Gaps
- All ACI ablations are GPT-4 Turbo, 2024; no replication on a ~30B open model was found.

## Q4. Localisation: hierarchical (Agentless) vs BM25/embedding; is deterministic BM25 good enough?

### Takeaway
BM25 on raw issue text is not good enough alone (40% top-1 on Lite) but is a free, useful prior (75% top-10); one LLM call to pick files from a repo tree does better (~79% in Agentless with GPT-4o).

### Cited Findings (MEASURED)
- BM25, SWE-bench Lite, raw issue as query: Hit@1 0.400, Hit@5 0.640, Hit@10 0.753. With an LLM-reformulated query (Qwen3-30B, T=0; explanation + identifiers + snippets): Hit@1 0.476, Hit@5 0.757, Hit@10 0.853. Hit@3 not reported. — [Reformulate, Retrieve, Localize, arXiv 2512.07022](https://arxiv.org/html/2512.07022v1)
- BM25 recall of gold files on full SWE-bench by context budget (13k / 27k / 50k tokens): any-file 34.77 / 51.27 / 58.38; all-files 26.09 / 39.83 / 45.90. Gold patches average 1.7 files, 3 functions, 32.8 lines. — [SWE-bench, arXiv 2310.06770](https://arxiv.org/html/2310.06770v3)
- Agentless file-level "contains ground truth" (GPT-4o, Lite): LLM prompting on repo structure 78.67%; embedding retrieval 67.67% (70.33% with irrelevant-folder filtering); combined 81.67%. End-to-end correct location in final patches: file 69.7%, function 52.0%, line 35.3%. Localisation cost: $0.02 (prompting) to $0.06 (combined) per issue. — [Agentless](https://arxiv.org/html/2407.01489v2)
- AutoCodeRover failure breakdown (Lite, over 3 runs): success 26.0%, wrong patch at correct location 29.3%, wrong location in correct file 20.0%, wrong file 18.0%, no patch 6.7%. — [AutoCodeRover](https://arxiv.org/html/2404.05427v3)

### Inferences (SPECULATION)
- Implementation under budget: a skill script run as call #1 that (i) extracts identifiers, file paths, and traceback frames from the issue, (ii) BM25-ranks source files (pure-Python `rank_bm25` or a 40-line implementation; exclude tests/docs), (iii) greps for exact identifier definitions, and returns the top ~10 files plus `def`/`class` hits with line numbers, capped to ~1.5k tokens. This replaces 3-6 exploratory search calls on the 64-75% of tasks where the gold file is in the top 5-10, and costs nothing when it misses.
- Then one skeleton read (signatures only, Agentless-style) of the top 2-3 files before opening a 100-line window. Agentless measured skeleton format 58.33% vs complete files 53.67% for element localisation, so the cheaper view was also the better one (MEASURED, same paper).
- Wrong file + wrong location account for 38% of AutoCodeRover outcomes versus 29% wrong patch at the right place, so localisation help is worth about as much as patch-quality help.

### Gaps
- No localisation accuracy numbers found for a 7B-32B model doing Agentless-style hierarchical localisation.
- The Reformulate paper does not report Hit@3; a search snippet attributed top-1 43.6% / top-4 59.7% / top-30 87.7% BM25 recall to SWT-Bench Verified but I could not verify the primary source.

## Q5. AutoCodeRover, Moatless, OpenHands CodeAct: what transfers to 28 calls

### Cited Findings (MEASURED)
- AutoCodeRover AST search APIs: `search_class`, `search_class_in_file`, `search_method`, `search_method_in_class`, `search_method_in_file`, `search_code`, `search_code_in_file`; context retrieval capped at 10 rounds; patch retry limit 3; 195 s / 37k tokens per task. — [AutoCodeRover](https://arxiv.org/html/2404.05427v3)
- AutoCodeRover with spectrum-based fault localisation from the test suite: 19.0% -> 22.0% (top-5 suspicious methods supplied). — [AutoCodeRover](https://arxiv.org/html/2404.05427v3)
- Of AutoCodeRover's plausible patches (pass the given tests), 65.4% (51/78) were actually correct. — [AutoCodeRover](https://arxiv.org/html/2404.05427v3)
- Structured Moatless workflow vs free-form OpenHands CodeAct for zero-shot Qwen2.5-Coder-32B on Lite: 19.0% vs 3.0%. OpenHands evaluation there allowed up to 100 turns. — [SWE-Gym](https://arxiv.org/html/2412.21139v2)
- SWE-Search/MCTS: +4 to +7 pts but with up to 100 iterations. — [SWE-Search](https://arxiv.org/html/2410.20285v4)

### Inferences (SPECULATION)
- Transfers: AST-level search tools that return a whole method or a class skeleton in one call (one `search_method_in_class` replaces grep + open + scroll = 3 calls). Implement as a Python tool using `ast` over the repo; trivially fits ADK.
- Transfers: a fixed stage order (locate -> read -> edit -> verify -> submit) as a `SequentialAgent`, since the structured scaffold is where the 3% -> 19% gap comes from for a 32B model.
- Does not transfer: SBFL (+3 pts) depends on a failing test that exercises the bug; we have no hidden tests, so it only works if a model-written repro test fails for the right reason. MCTS does not fit 28 calls. CodeAct's free-form 100-turn loop is the worst fit.

## Q6. Existing tests as a regression filter

### Takeaway
Net-positive in both papers that isolate it, but neither reports the false-reject rate for correct patches.

### Cited Findings (MEASURED)
- Agentless: adding regression-test filtering to majority voting 77 -> 81 resolved of 300 (+1.33 pts) at $0.01 per issue; selection keeps the patches with the fewest regression failures and falls back to regression-only when no patch passes a repro test. — [Agentless](https://arxiv.org/html/2407.01489v2)
- Agentless regression-test selection mechanism: run all existing tests on the unpatched repo to get the passing set, then one LLM call is shown that list and asked which tests "should not be ran" because fixing the issue may legitimately change them; those are removed. The paper notes not all passing tests are valid regression tests, and does not report how many remain or how many correct patches fail the filtered set. — [Agentless](https://arxiv.org/html/2407.01489v2)
- R2E-Gym: regression tests alone lift the execution-based verifier 42.9 -> 47.4 at 26 candidates. — [R2E-Gym](https://arxiv.org/html/2504.07164v1)
- Passing the available tests is weak evidence of correctness: 65.4% of AutoCodeRover's test-passing patches were correct. — [AutoCodeRover](https://arxiv.org/html/2404.05427v3)

### Inferences (SPECULATION)
- Use as a relative filter, never an absolute gate: record which tests pass on the unpatched repo, and rank candidates by number of newly failing tests (Agentless's "fewest failures" rule), so that a legitimately changed test cannot veto every candidate.
- Implementation under budget: one skill script call that runs only the test file(s) adjacent to the edited module (`tests/test_<module>.py`, or `pytest -k <symbol>`), with `-x -q` and a 45-60 s timeout, on baseline and on each candidate. Full suites will not fit in 5 minutes. With one candidate it is still useful as a self-check that triggers one repair attempt.

### Gaps
- No measured false-reject rate; no numbers on how often the adjacent-tests-only subset catches what the full suite would.

## Q7. Gemma-specific tool calling, thinking mode, and published SWE results

### Takeaway
Gemma 4's native tool-call syntax is not JSON and the vLLM parser still has open bugs as of v0.32.0; malformed calls fed back into history cause loops. The model itself is capable (third party: ~54% on a Verified subset with generous budget), so our 17% is largely budget/scaffold-bound.

### Cited Findings (MEASURED / reported)
- Official format (Gemma 4, Transformers): tools are declared in the system turn as `<|tool>declaration:NAME{...}<tool|>`; the model emits `<|tool_call>call:NAME{arg:<|"|>value<|"|>}<tool_call|>` (strings wrapped in `<|"|>`, numbers bare, keys unquoted) and stops; results go back as `tool_responses` entries (`{"name", "response"}`) attached to the assistant message alongside `tool_calls`, which the template renders as `response:NAME{...}<tool_response|>`. Thinking is enabled with `enable_thinking=True` and is returned under a separate `thinking` key; the official multi-turn example appends only tool calls, tool responses and final content to history, not the thinking text. The page gives no sampling settings. — [Google Gemma function-calling docs](https://gemma.ai/get-started/capabilities/function-calling/) (redirect target of ai.google.dev/gemma/docs/capabilities/function-calling)
- The same non-JSON syntax is why JSON-assuming parsers break. — [HF forum thread](https://discuss.huggingface.co/t/gemma-4-bug-fixes-and-research-request/176979)
- vLLM issue #39468 (open; reported on 0.19.0, still reproducible on 0.24.0 and 0.32.0) with `--enable-auto-tool-choice --tool-call-parser gemma4 --reasoning-parser gemma4` on gemma-4-31B-it: the `<|"|>` delimiter leaks into argument values producing invalid JSON; raw tool-call text returned as plain content with `finish_reason: "stop"`; array items merged under broken keys. Reported workarounds: disable `--reasoning-parser`; simplify schemas (renaming one enum value stopped the leak in 40 runs for one user). — [vLLM #39468](https://github.com/vllm-project/vllm/issues/39468)
- ADK issue #5650: Gemma via LiteLLM looped forever because ADK sent tool results with role `tool` while Gemma's template expects `tool_responses`; fixed by commit 3d07960 (18 May 2026) with a follow-up on 15 Jul 2026 to match HF-style `gemma-4` model names. — [adk-python #5650](https://github.com/google/adk-python/issues/5650)
- Community reports: under long context Gemma 4 malforms its own tool calls and then imitates the malformed call from history; template problems with multi-round tool calls, string-typed arguments, thinking preservation; suggested mitigations are `stream:false` for tool calls, deserialising argument strings to objects, minimal schemas, capping retries, suppressing duplicate calls, and never feeding malformed turns back. The thread gives no sampling settings and several statuses are unverified. — [HF forum thread](https://discuss.huggingface.co/t/gemma-4-bug-fixes-and-research-request/176979)
- Third-party result: Gemma 4 31B IT scores 53.92% on Vals' SWE-bench Verified subset (reasoning effort high, max output 32,768; harness and task count not stated) and 39.33% +/- 5.21 on Terminal-Bench 2.0 with 855 s latency. — [vals.ai](https://www.vals.ai/models/google_gemma-4-31b-it)
- Comparable open models: Devstral Small 24B (agentic fine-tune) 46.8% on Verified under OpenHands, vs SWE-smith-LM 32B 40.2% (SWE-agent scaffold) and Claude 3.5 Haiku 40.6%; its model card's vLLM example uses temperature 0.15 — [Devstral-Small-2505 model card](https://huggingface.co/mistralai/Devstral-Small-2505). Devstral Small 1.1 is reported at 53.6% (search summary of [Mistral's announcement](https://mistral.ai/fr/news/devstral-2507/), not fetched). A 2026 paper reports Devstral Small 2 at 68% under the vendor harness but 56.4% under an open harness — [arXiv 2604.00362](https://arxiv.org/pdf/2604.00362). Base Qwen2.5-Coder-32B: 7.0% Verified zero-shot in OpenHands; 20.6% (SWE-Gym) and 34.4% (R2E-Gym) after fine-tuning. — [R2E-Gym](https://arxiv.org/html/2504.07164v1)

### Inferences (SPECULATION)
- Before any agent-design work, verify three things in the actual stack: ADK version includes the `tool_responses` fix and matches your model name string; streaming is off for tool-call turns; and tool schemas are flat (string/int args only, no enums, no nested arrays/objects). A whole-file or multi-line `new_string` argument is exactly where the delimiter-leak bug bites, so the edit tool is the highest-risk schema.
- Add an ADK `after_model_callback` that detects raw `<|tool_call>` or `<|"|>` in text content and either re-parses it deterministically or drops the turn and re-asks, rather than appending it to history. This directly targets the poisoned-history loop.
- Strip thinking text from history between turns (the official example does not carry it forward); this also saves 32k-context space.
- Thinking mode costs output tokens at 30 tok/s; with 300 s there are only ~9,000 single-stream output tokens in total. Cap or disable thinking on routine navigation turns and allow it only on the patch-writing turn.
- The Vals figure is on a different task subset with far more budget; treat it only as evidence that capability headroom exists.

### Gaps
- No official Google SWE-bench number for Gemma 4 found; no Gemma 3 SWE-bench result retrieved; no published data on 4-bit quantisation's effect on Gemma 4 tool-call reliability (one forum poster's BF16 control suggested quantisation was not the cause of malformed calls — anecdotal).

## Q8. Parallel / batched inference on vLLM at 2-4 streams

### Takeaway
Published data show aggregate throughput rising nearly linearly at low concurrency with a modest per-stream slowdown; our measured 2.1x at 3 streams (~21 tok/s each) is worse than those but still makes 3 parallel short generations cheap.

### Cited Findings (MEASURED)
- One vLLM write-up: 12.76 tok/s for a single sequence vs 341.24 tok/s aggregate at batch 32, per-sequence speed falling to 10.66 tok/s (-16%). — [Towards Data Science](https://towardsdatascience.com/continuous-batching-beats-static-and-dynamic-by-up-to-291-in-vllm)
- 70B-class AWQ model on one NVIDIA L20: 108.84 aggregate tok/s at concurrency 10 with 11-15 tok/s per request. — [arXiv 2609.05420](https://arxiv.org/pdf/2609.05420)
- Agent-inference profiling on a Blackwell GPU: 401 tok/s at 1 req/s arrival vs 595 tok/s at 2 req/s (arrival rates, not fixed concurrency). — [arXiv 2609.29707](https://arxiv.org/pdf/2609.29707)

### Inferences (SPECULATION)
- Token budget: 300 s x 30 tok/s = ~9,000 output tokens single-stream, or ~18,900 across 3 streams (300 x 63), before prompt-processing and tool time. Parallelism roughly doubles the output-token budget, and it is the only lever that does.
- Three parallel streams share a long common prefix (system prompt + issue + localised code); vLLM prefix caching should make the fan-out prompt cost near one prefill, so put all shared context first and the per-stream variation (focus hint) last.
- ADK `ParallelAgent` gives this directly; make the branches tool-free so they cannot multiply the tool-call count.

### Gaps
- No clean published 1/2/3/4-concurrency benchmark for a ~30B 4-bit model was found; the sources above are different hardware and batch sizes. Our own 2.1x measurement is the best number available.
