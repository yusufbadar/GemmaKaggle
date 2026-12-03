# Skill-script and multi-agent bundles in `gemma-4-developer-agent` — local record

Started 2026-12-02 20:02:24 UTC. All paths are relative to `/Users/yusufbadar/Kaggle Gemma/`. LOCAL material only. Nothing from `candidates/`, `kernels/`, `research/public`, `research/evgen` was executed; scripts were read as text (docstrings extracted with `ast.parse`, no import/exec). "MEASURED" = a number in a local file; "SPECULATION/INFERENCE" is labelled.

NAME COLLISION WARNING: there are two unrelated "V24"s. (a) Luis Specian's "Moving Failures V24" = the `repo-tools` SKILL bundle (`candidates/evgen_v24_p18`, `research/evgen/p7_decoded/v24_base`). (b) `research/runs/ds_runs/agents/v24` = a plain single agent with NO skill that scored LB 0.24 (`candidates/gemmaruns_v24_lb024_single_draw`). Do not merge their scores.

## Q1. Which bundles have `skills/` or `sub_agents/`; what the scripts do; how they are invoked

### Takeaway
In `candidates/` (23 bundles) exactly one uses skills (`evgen_v24_p18`, skill `repo-tools`, 21 stdlib-Python scripts, ~12k lines, and it REMOVES all native tools except `get_status`/`submit_patch`) and exactly one is multi-agent (`evgen_p33`, `SequentialAgent`: tool-less 85-word "contrast" planner -> K0 repair agent). All the named "superagent"/"patchsmith"/"doubt"/"guide"/"scoreto"/"caveman"/"gemmaruns_v24"/"k0_original" candidates are plain single LlmAgents (4 files). A second family of skill + sub-agent bundles with per-task logs lives in `research/runs/ds_runs/agents/` (v11–v18b `codegraph` skill + SequentialAgent/AgentTool; v37 `test-context` skill).

### Cited Findings (MEASURED from files)
- Candidate inventory (file listing of `candidates/*`): `skills/` only in `evgen_v24_p18`; `agent_class`/`sub_agents` only in `evgen_p33` (`contrast.yaml`, `repair.yaml` at bundle root, not in `sub_agents/`). `matterhorn_superagent`, `superagent_v8_9f8886a9`, `patchsmith_v11`, `prvsiyan_doubt`, `hitarth_guide`, `leoprovorov_scoreto`, `gemmaruns_v24_lb024_single_draw`, `caveman_thinking_v3_a3084832`, `evgen_k0_original`, `bliver_022`, `budget_fit_v5_c9829b6a`, `evgen_budgetfit_v5`, `flexo_*`, `xiuchisun_budgetfit`, `design_*`, `x_robust6`: only `agent.yaml`, `eval_config.yaml`, `configs/sampling.yaml`, `prompts/system.md` (`ayush_adapter` adds a LoRA adapter). "SuperAgent" is a name only — `research/runs/ds_draws/public_config_draws.csv` lists its bundle files as `agent.yaml;configs/sampling.yaml;eval_config.yaml;prompts/system.md`.
- `candidates/evgen_v24_p18/agent.yaml`: `name: swe_agent_v24`, `skills: [skills/repo-tools]`, `tools: [get_status, submit_patch]` — no `run_command`/`read_file`/`edit_file`. `eval_config.yaml`: timeout_seconds 240, max_tool_calls 28, max_time_minutes 8, max_turns 80. `configs/sampling.yaml`: temp 0.2, top_p 0.95, max_output_tokens 8192, thinking_budget 4096. `NOTICE.txt`: "P18 uses the V24 repository-tools agent by Luis Specian (MIT). Upstream: github.com/lspecian/gemma4-moving-failures ... Agent family for E073 and E075".
- Invocation (`candidates/evgen_v24_p18/prompts/system.md`): every call is `run_skill_script` with exactly three params: `skill_name: repo-tools`, `file_path: <script>.py`, `args: {key: "string", ...}`. The prompt (not SKILL.md) carries all call formats; SKILL.md is 8 lines. Prompt mandates "Your first call is always locate.py query=<issue title verbatim + every identifier, path and error message>", "aim for 6-8 calls", usual path "locate.py, one or two reads, then edit.py by line numbers ..., then run.py, check_patch.py, submit_patch". It includes a paragraph on recovering from rejected calls ("Argument 'skill_name' is required", "Skill '...' not found") — i.e. the author observed malformed skill calls.
- What each script does (module docstrings in `candidates/evgen_v24_p18/skills/repo-tools/scripts/`):
  - `locate.py` (656 lines): "Rank the files and functions most likely to need changing for an issue." Stdlib only; BM25 over identifiers per .py file + best function's BM25 + BM25 of query over the file path + boosts for files defining identifiers named in the issue, mentioned paths/modules, traceback frames, error/quoted text in string literals. Options `k=4`, `show=no`. Uses `kb.py`.
  - `kb.py` (948): sqlite "code knowledge base" in `/tmp/repo_tools/kb.sqlite`, keyed by repo root + `git rev-parse HEAD`, built lazily on first call, incrementally re-indexed; tables files/symbols/refs (AST-derived); also last 2000 commits for `history.py`.
  - `show.py` (970): prints one function/class or a line range (max 100 lines) with line numbers, plus a "Names used here" block (where attributes/functions used are defined) via `names.py`.
  - `search.py` (490): literal/regex search over *.py, max 10 hits, each as `file:line Enclosing.def: text`, source before tests.
  - `edit.py` (2462): replace unique OLD->NEW or line range START..END, up to 4 hunks per call; "refuse edits that break Python syntax"; prints the diff and one `CHECK:` line (`compiles; no new undefined names; import X OK`); `guards.py` (655) imports the edited module in a subprocess and UNDOES an edit after which the module no longer imports; refuses test edits. It does NOT run tests.
  - `run.py` (573): one test file with `pytest -x -q` (optional `k=`) or a Python snippet; timeout "tests 90 s, snippets 60 s" (docstring; SKILL.md says snippets 15 s — the two texts disagree); prints exit status + last 25 lines; on timeout prints where the code was.
  - `tests_for.py` (72): ranks existing tests that reference a file/symbol and prints ready `run.py` args.
  - `check_patch.py` (290): lists changed files, flags test/config/scratch files, compiles changed .py, tries importing changed modules, warns on added `while True:`; `clean=yes` reverts stray files and test edits.
  - `create.py` (346): new file in one call; .py must parse. `callers.py` (110), `outline.py` (237), `history.py` (103), `hypothesis.py` (106), `status.py` (79): definitions/usages, file outline, git history, guess tracker, progress summary.
  - `flow.py` (2569): "Flow engine: working memory ... and the rules that steer the agent's next call". Records every call in sqlite; every script prints a footer of <=3 lines: optional `BUDGET:` line then `NEXT:` lines with pre-filled calls; identical repeat calls are not run (stored output replayed); checks beyond a hard cap refused. Constants: `TARGET_CALLS = 24`, `TIME_BUDGET_S = 460`, `N_EXPLORE_FIRST = 3`, `MAX_CHECKS_HARD = 3`, `MAX_SNIPPETS_BEFORE_EDIT = 5`, `BUDGET_EDIT_FRAC = 0.5`, `BUDGET_FINISH_FRAC = 0.8`, `MEMO_AT_TOKENS = 12500`, `CTX_LIMIT_TOKENS = 24576`; emits a `MEMO:` line around the harness's 14,336-token compaction.
  - `argfix.py` (517): repairs malformed args (JSON list in a string, whole command in one string, `/workspace/` prefixes) and prints a NOTE; `repro.py`/`reproduce_bug.py`/`reproduce_issue.py` (13 lines each): aliases for script names the model INVENTS, routed to `run.py snippet`.
- `candidates/evgen_p33`: `agent.yaml` = `agent_class: SequentialAgent`, sub_agents `contrast.yaml` (tools `[]`, `output_key: p33_contrast_note`, max_output_tokens 1100, thinking 384, prompt: return DIRECT or CONTRAST plan, "at most 85 words", no diagnosis) then `repair.yaml` (K0 tools run_command/read_file/edit_file/write_file/get_status/submit_patch; system prompt ends with `{p33_contrast_note?}`). `eval_config.yaml`: timeout 300, max_tool_calls 60, max_time_minutes 15, max_turns 200. `NOTICE.md`: "No skill code, task files, traces, or historical patches are included."
- `research/runs/ds_runs/agents/` (dataset "Gemma 4 agent runs", `README.md`): v11, v13 = `SequentialAgent` locator -> coder, both with skill `codegraph` + all 9 native tools; v14, v15, v17 = `SequentialAgent` solver (thinking 256) -> coder (runs only if solver did not submit) + `codegraph`; v18/v18b = root `lead` LlmAgent whose ONLY tool is `agent_tool: {config_path: sub_agents/solver.yaml, skip_summarization: true}` (rationale in the yaml: the AgentTool child runs in its own session and avoids the root-conversation compaction at 14,336 tokens, which "happened in 38 of 40 tasks (median: step 17, t=114 s) and cost 10% of the run" in v14); v19–v35 single agent, no skill, no sub-agents; v37 single agent + skill `test-context`. `codegraph/SKILL.md`: `run_skill_script(skill_name="codegraph", file_path="scripts/codegraph.py", args={"command":"locate","query":...})` returns "top files and ~8 candidate definitions as path:start-end signature, with callers, callees, subclasses and test files"; also `command: show`. `test-context/SKILL.md`: `scripts/context.py` with `query`, `source` — returns existing test examples + fixture context, "without running tests". The local copy contains only the SKILL.md files; the `scripts/` are NOT on disk.
- Other skill bundles on disk: `research/evgen/p7_decoded/v24_base`, `research/evgen/p7_decoded/p29_candidate` (adds `paired_probe.py`), `research/evgen/p7/patchsmith_p16_v2_pcbfi37c_evidence (1)` and `.../patchsmith_p17_v2_wzpmexnp_evidence (1)` (repo-tools bundle + ATIF trace + log for `httpx_3672`). Evgen's earlier P7–P15 used an "AST Scout" skill ("indexes Python functions and methods, ranks them by issue terms and operation families ... A repeated query returns REPEAT_QUERY; diff checks detect empty edits, helper-only patches, protected paths and syntax errors") — `research/runs/txt/evgen33.txt` (HTML-stripped line ~439).
- One public notebook version with a sub-agent in `research/runs/ds_draws/public_config_draws.csv`: dmitriigluzdov "Gemma 4: Task Soundness, Serving and Evaluation" v7 (2026-10-03), files `agent.yaml;configs/sampling.yaml;prompts/analyzer.md;prompts/system.md;sub_agents/code_analyzer.yaml` (the starter-kit analyzer AgentTool layout). No traced public version in that CSV contains `skills/`.
- Harness support (`comp/HARNESS_README.md` lines 113–144, 351–353, 689–690): `skills`, `sub_agents`, `agent_tool`, `SequentialAgent`, `ParallelAgent` ("concurrently in isolated branches"), `LoopAgent` (max_iterations <= 500) are all accepted; skill tools are ADK `SkillToolset` `load_skill`, `load_skill_resource`, `run_skill_script`; the harness coerces `["name"]` -> `"name"` for `skill_name`/`file_path`.

### Inferences
- No ParallelAgent or LoopAgent bundle exists anywhere in the local material (grep of all `agent.yaml` under candidates/ and research/ found only SequentialAgent and agent_tool).

### Gaps
- `codegraph.py` and `context.py` script sources are not local; their algorithm is known only from SKILL.md descriptions.

## Q2. Measured scores for these bundles

### Takeaway
Every skill or multi-agent bundle with a public-LB number scored BELOW the best plain single agents: codegraph+SequentialAgent 0.12 (x3), solver->coder 0.17/0.13, AgentTool 0.15, repo-tools V24/P18 0.17 then 0.10, analyzer sub-agent 0.10 — versus 0.18–0.24 for single agents by the same authors. The `test-context` skill bundle (v37) overran the 12 h limit and got no score. Local (offline) numbers for the repo-tools V24 skill agent are much higher (47/113, 45/113) but are the author's own L40S runs on a different panel.

### Cited Findings (MEASURED)
- `research/runs/ds_runs/leaderboard.json` (public LB per version, 58 public tasks): v11 0.12, v12 0.12, v13 0.12 (locator->coder + codegraph); v16 0.08; v17 0.17 and 0.13 (same bundle, two draws; solver->coder + codegraph); v18 0.15 (AgentTool lead + codegraph); v19 0.18 (first single agent, no skill); v24 0.24; v25 0.15; v27 0.15; v30 0.17; v35 0.17. `README.md`: "v29 and v37 exceeded the scorer's time limit and have no leaderboard score."
- Same dataset, Kaggle 4xL4 local runs (my aggregation of `research/runs/ds_runs/runs.jsonl`, 1514 rows; resolved/n, mean harness tool calls, mean seconds, empty patches):
  - v11 dev40 6/40, 26.4 calls, 239 s, 9 empty
  - v13 dev40 8/40, 33.4 calls, 314 s, 8 empty (kinds/task: read 12.2, search 8.5, script 3.7, edit 3.3, locate 1.8)
  - v14 dev40 8/40, 35.4 calls, 301 s, 9 empty (script 7.4, locate 1.2)
  - v15 dev40 4/40, 37.3 calls, 229 s, 21 empty (script 14.7, locate 9.3) — heaviest skill/script use, worst result
  - v17 dev 7/23 (287 s), dev2 13/23 (239 s); v18 dev 8/23 (269 s), dev2 10/23 (235 s); v18b dev 7/23, dev2 10/23
  - v19 (no skill, single) dev 8/23 (20.1 calls, 331 s), dev2 11/23 (21.5 calls, 262 s)
  - v20_base dev+dev2 18/46; v25 dev+dev2 19/46 (507 s)
  - heldout66 (four at a time, 12-min cap): v24 23/66 (407 s), v27 23/66, v29 27/66, v30 33/66 (464 s), v31 33/66 (433 s), v32 31/66, v35 25/66, v37 (test-context skill) 28/66 with the highest mean time, 508 s, 32.2 calls, 17 empty patches.
  - So on identical dev/dev2 sets: v17 (skill + SequentialAgent) 20/46, v18 (skill + AgentTool) 18/46, v19 (neither) 19/46 — indistinguishable at n=46; v37 vs v30/v31 on heldout66: 28 vs 33 (−5/66) and +44–75 s/task.
- Repo-tools V24 skill agent: "47/113 · 45/113 — Two local runs by Luis Specian"; "K0 34/68 — TechNaom's local experiment" (`research/runs/txt/evgen33.txt`, top cards; evgen notes these are "local measurements from the original authors on different panels"). Evgen's own public LB: "0.10 — My latest reported Public Score (V24/P18); an earlier run of that configuration scored 0.17. My historical V41 scored 0.20." (same file, lines ~17–18). I.e. the repo-tools skill bundle = 0.17 then 0.10 (≈10/58 then ≈6/58) on Kaggle.
- Author-side timeouts for the repo-tools family (comments by its author inside `candidates/evgen_v24_p18/eval_config.yaml`): "v7 needed 11.75 h at 5 min/task (~52 s overhead per task)"; "two 'system error' submissions (v18d+rft2, v19b; v18d itself took ~11.7 h end to end)"; "v22: 8 min / 28 calls / 240 s test timeout (the public 0.18 bundle: copies scored 0.12-0.18; a run with these caps finished under 12 h)".
- LB snapshot `research/evgen/lb/gemma-4-developer-agent-publicleaderboard-2026-12-02T19:01:58.csv`: LuisSpecian (repo-tools author) 0.24, rank 12, 39 submissions; Evgen Dvorkin 0.20 (32 subs); Matterhorn3838 0.20; top score 0.25. Which bundle produced each team's best is NOT stated locally.
- `evgen_p33` (SequentialAgent): evgen: "P33 passed two scripted-model CPU integration checks and its first real-model GPU task, fastapi_14419 (1/1). I selected P33 for my final submission; its leaderboard score is not yet known." (`research/runs/txt/evgen33.txt`). No LB number found.
- Sub-agent public notebook: dmitriigluzdov v7 with `sub_agents/code_analyzer.yaml` scored 0.10 (6/58); the same author's later single-agent SuperAgent-V8 copy scored 0.13 (`research/runs/ds_draws/public_config_draws.csv`).
- Evgen's sub-agent experiment P19 vs P20 ("TechNaom main-v11" reproduction vs "Reconstructed agent with a subagent"): "one additional passing test, but no additional resolved issue"; total episode duration +65.5%; paid tool calls 155 -> 213, LLM calls 202 -> 295 over six episodes; on rich_3894 the delegating version took 357.98 s vs 100.35 s; on fastapi_13537 "the subagent runs from 10.7 to 354.8 s, and the edit occurs only at 476.6 s" (`research/runs/txt/evgen33.txt`, lines ~400, 1281–1283).
- Evgen P32 (reviewer tool `check_alternative`): "None of the four P32 episodes contains a call to the reviewer ... a previously confirmed PASS was lost: timeout after 905.15 seconds and 50 calls ... Providing a tool does not guarantee that the model will use it."
- Evgen P7–P12 (Scout skill): "14 episodes, 10 nonempty patches ... No episode ended with resolved=true."

- Third-party public commentary, `research/public/hitarthjain0_gemma-4-agent-what-took-lb-0-12-0-24/nb.txt` (scores "as the authors state them. I have not reproduced them"):
  - "Analyzer + coder split ... +1 task out of 129 in a controlled run, inside noise — Ayush Thakur's ablations (discussion 746250)"; same thread: "cutting the tool budget from 50 to 25 calls cost 14 tasks, and adding an analyzer sub-agent gained 1."
  - Author's own log: "25 Sep | baseline + an extra navigation skill | 0.00"; "26 Sep | clean analyzer + coder baseline | 0.08".
  - "romanrozen, 'LB TOP 1' | 0.12 | analyzer + coder, graph tools"; "yiyu0716, v19 | 0.17 | analyzer + editor, temp 1.0, 7.5 min / 100 calls, `g4-edit` SEARCH/REPLACE skill" (an edit-helper skill bundle; NOT present locally — no files, no traces); versus single-agent Budget-Fit 0.18 and "LB 0.24" single agent. Conclusion there: "One agent. The analyzer adds context and turns without a measured gain."
- `research/facts/dmitriigluzdov_gemma-4-public-agent-ideas-and-evidence/*.txt` cell 9: "identical files solved 4, 6 and 7 tasks for the coder–analyzer archive [romanrozen], 8 and 12 for the alternative-prompt archive, and 7, 7, 9, 11 and 13 for the released budget-aware files" (of 58) — the analyzer sub-agent bundle's three draws are all below the single-agent draws.

### Inferences
- The only positive public-LB evidence attached to any skill-using author is Luis Specian's team score 0.24, but no local file ties that score to the repo-tools bundle; evgen's two Kaggle draws of that exact bundle (0.17, 0.10) are the only attributable LB numbers.
- 0.10–0.17 for skill/multi-agent bundles sits inside the single-draw noise band of ordinary public configs (~10/58 average), so the record shows "no measurable gain", not a proven loss — except for time: every skill/sub-agent variant with timing data is slower per task.

### Gaps
- No repeated-draw LB data for any skill or multi-agent bundle beyond v17 (0.17, 0.13) and V24/P18 (0.17, 0.10).
- P33 leaderboard score: no evidence found.

## Q3. Did the 31B model actually call the skill tools? Cost? Budget accounting?

### Takeaway
Mixed: when native tools coexist with a skill, the model often ignores the skill (P7: zero `load_skill`/`run_skill_script` calls; P32 reviewer never called); when the skill is the ONLY interface (repo-tools), it calls it every step. Skill calls that execute count against `max_tool_calls`; calls rejected by the validator do not count as tool calls but still burn LLM turns/time.

### Cited Findings (MEASURED)
- `research/evgen/p7/patchsmith_p16_v2_pcbfi37c_evidence (1)/task_results.jsonl`: httpx_3672, `tool_calls: 28`, `total_llm_calls: 32`, `duration_seconds: 322.85`, patch 818 B, resolved false (test_exit_code 2 = env import defect, not patch quality). Trace `traces/trace_httpx_3672.json`: 35 steps, 290,493 prompt tokens, 7,979 completion tokens; only tool names present are `run_skill_script` and `submit_patch`; script file_path counts: locate.py 1, show.py 24, search.py 1, edit.py 3. => ~11.5 s per counted call; the budget hit its 28-call cap made up entirely of `run_skill_script` calls, so skill calls ARE counted.
- P17 (same dir pattern, `patchsmith_p17_v2_wzpmexnp_evidence (1)`): `tool_calls: 40` (cap 40), `total_llm_calls: 44`, 440.89 s, 420,329 prompt / 11,757 completion tokens; scripts: locate 1, show 23, edit 17, check_patch 1. In both traces the model read with show.py ~23 times despite the prompt's "aim for 6-8 calls".
- P18 `rich_3894` PASS: "42 tests passed, 4 skipped; 10 tool calls, 12 LLM calls, 234.88 s" (`research/runs/txt/evgen33.txt` line ~1175) — ~23 s per call including thinking.
- P7 (skill added next to 6 native tools): "In the actual P7 run, the model never received these results because it did not call the skill. Instead, it ran grep (steps 3–4) ... edited (28)"; "P7 does not intercept submit_patch and does not force the model to call the skill"; another card: "Scout never called; edit at step 28" (`evgen33.txt` lines ~440, 666, 688).
- P11 (nested-args skill interface): "44 consecutive INVALID_ARGUMENTS, 48 LLM calls, only 3 counted tool calls. Not a single probe executed." (`evgen33.txt` ~1050); echoed in `research/wf/trace_failures.md:120,182` ("Malformed tool arguments. Severe only with custom skill interfaces ... Keep the native tools only, no skills.").
- ds_runs `calls_by_kind` shows a `locate` kind used 1.2–1.8 times/task in v13/v14/v17/v18 and 9.3 times/task in v15 (4/40, 21 empty patches) (`research/runs/ds_runs/runs.jsonl`). README defines `tool_calls` "as the harness counts them".
- Uptake when the prompt mandates the codegraph skill alongside native tools (my count from `runs.jsonl`, tasks with >=1 `locate` call): v13 40/40, v14 38/40, v15 39/40, v17 45/46, v18 45/46; v19+ 0 (skill removed). So the 31B model does call a mandated locate skill in ~95–100% of tasks; contrast with evgen P7 (optional skill, 0 calls). Median time of first source edit: v13 75.6 s, v14 150.0 s, v17 95.0 s, v18 92.9 s, v19 (no skill) 124.9 s — the locate skill did not delay the first edit, yet resolved counts did not rise (Q2). Mean harness compactions per task: v13–v17 ≈1.4, v18 (AgentTool child session) 0.0, v19 0.78.
- `smoke/` (read-only check): no file under `smoke/` contains `run_skill_script` — the local smoke runs never exercised a skill bundle.
- `research/wf/adk_internals.md` §5.3: counted tools are those `@budget_gated`; `submit_patch` and `get_status` are free; failed calls count. It does not mention skill tools explicitly.
- `candidates/evgen_v24_p18/prompts/system.md` itself budgets "each call takes 10-40 seconds".

### Inferences
- First-call KB build cost (kb.py indexes the repo into sqlite on the first locate.py) is not separately timed in any local file. SPECULATION: seconds on these repo sizes.
- The 32k context is strained by skill output: P16 averaged ~8.3k prompt tokens per LLM call (290,493/35); flow.py plans around compaction at 14,336 tokens.

### Gaps
- No local trace of a codegraph or test-context skill call (ds_runs excludes transcripts by design).
- No measurement of per-script wall time separate from model generation time.

## Q4. Existing deterministic localiser / one-call edit+verify skills and their measured effect

### Takeaway
Three deterministic localisers exist publicly (repo-tools `locate.py` = BM25+AST+path/traceback boosts keyed on issue text; `codegraph locate` = ranked definitions with callers/callees/tests; evgen's AST Scout). None has a clean ablation showing a Kaggle gain; measured outcomes are neutral-to-negative on LB and slower. No public skill does "apply edit + compile + run nearest tests" in one call — repo-tools `edit.py` does edit + compile + undefined-name + import check (auto-undo on broken import) but leaves tests to a separate `run.py`/`tests_for.py` call.

### Cited Findings (MEASURED)
- `locate.py` docstring (see Q1). Offline: 47/113, 45/113 (author). Kaggle: 0.17, 0.10 (evgen's draws of P18). Author system errors/12 h overruns in earlier versions (Q2).
- codegraph localiser: LB 0.12/0.12/0.12 (v11–v13), 0.17/0.13 (v17), 0.15 (v18); the author then removed it and scored 0.18 (v19) and 0.24 (v24) (`leaderboard.json`). Local dev sets: with vs without = 20/46, 18/46 vs 19/46.
- Scout: 0 resolved in 14 episodes (P7–P12), partly because it was not called or the interface failed.
- `test-context` retrieval skill (v37): heldout66 28/66 vs 33/66 for v30/v31, 508 s mean, and the Kaggle run exceeded the time limit (no score).
- Evgen on a CPU post-hoc check of Scout: for a known Rich task the search "returned AnsiDecoder.decode second" — "post-hoc diagnosis on a known task, not a held-out test".

### Gaps
- No localisation-accuracy metric (top-k file hit rate) for locate.py or codegraph in the local files — no evidence found.
- No measured effect of an edit-and-run-tests combined call — none exists publicly here.

## Q5. Task sandbox contents

### Cited Findings (MEASURED)
- `comp/docker/docker/Dockerfile.sandbox`: `FROM python:3.13-slim`; apt installs `git patch protobuf-compiler pigz`; pip installs `pytest pytest-timeout==2.1.0 typer pdm-backend setuptools wheel poetry-core hatchling flit-core editables`; shims `imp.py`, `telnetlib.py`. No ripgrep (`rg`) is installed; GNU `grep` from the slim base is what the public prompts use.
- `comp/HARNESS_README.md`: Container A is `network_mode="none"`; repo snapshot has git history only up to base_commit; setup runs `pip install --no-index --find-links=/wheels --no-build-isolation --no-deps -e /workspace`, streams cached test site-packages, writes `/workspace/pytest.ini` + `conftest.py`, commits "baseline"; `enable_sandbox_testing = True` by default so "pytest and unittest are available inside Container A" (lines 232–290, 333–337). Verification pytest timeout fixed at 300 s on the scorer (line 560); patch = `git add -N . && git diff --binary` (line 585–588); test/config file edits are stripped.
- Test duration: "the hidden-test run (at most 16 s, median 6 s, across the 74 tasks whose reference fix passes)" (`research/runs/ds_runs/agents/v17/eval_config.yaml` comment); "the Requests test modules already take about 70 s" (`.../v18/eval_config.yaml`). `timeout_seconds` in eval_config is also the per-command timeout and bounds harness setup commands.
- Local-eval caveat (evgen, `evgen33.txt` ~1171): with `sandbox="subprocess"` and swegemma 0.2.11 the editable install is skipped, so `src/`-layout repos (httpx) import from site-packages and tests fail at collection — an environment artefact of local subprocess runs, not of the Docker sandbox.

### Gaps
- Whether the Kaggle scorer's sandbox image is byte-identical to this Dockerfile: not verifiable locally.

## Overall bottom line (INFERENCE from the above)
- Measured public record: 0 of the skill-script or multi-agent bundles with an attributable Kaggle score beat 0.17; the same authors' single-agent/no-skill bundles reached 0.18–0.24. Two skill bundles are documented as blowing the 12 h limit (repo-tools v18d/v19b "system error", ds_runs v37).
- Failure modes actually observed: skill ignored when native tools exist; malformed `run_skill_script` args (44 consecutive rejections); over-reading (23–24 show.py calls) exhausting the 28/40-call cap; sub-agent delegation adding 65% time without extra resolves.
- Not disproven: a narrow-interface skill agent works offline (47/113 local); its Kaggle shortfall could be noise (n=2 draws) or the slower Kaggle generation speed.
