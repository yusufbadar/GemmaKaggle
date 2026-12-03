# Prompt technique inventory vs. harness contract

Scope: 10 public bundles under `/Users/yusufbadar/Kaggle Gemma/candidates/`, checked against the real harness source in
`/Users/yusufbadar/Kaggle Gemma/val/.venv/lib/python3.12/site-packages/swegemma/` (agent_runner.py, tools/*.py, context.py, budget.py),
ADK 1.36.1 `google/adk/utils/instructions_utils.py`, and `/Users/yusufbadar/Kaggle Gemma/comp/HARNESS_README.md`.
Nothing under candidates/ or research/ was executed. The only code run was the real `build_agent_prompt()` with a fake task/config
(script: `/private/tmp/claude-501/-Users-yusufbadar-Kaggle-Gemma/3edb665c-6ed7-454a-8a81-55196203e309/scratchpad/cmp_prompt.py`).

Abbreviations: BF5 = budget_fit_v5_c9829b6a, CAV3 = caveman_thinking_v3_a3084832, BLV = bliver_022, SA8 = superagent_v8_9f8886a9,
FX2 = flexo_v2, GR24 = gemmaruns_v24_lb024_single_draw, FXS = flexo_short, HIT = hitarth_guide, PS11 = patchsmith_v11, MH = matterhorn_superagent.

## 0. Bundle configs and leaderboard evidence

| Bundle | Prompt words | Tools | temp / top_k | thinking | calls / min / cmd-timeout | LB evidence (from task context) |
|---|---|---|---|---|---|---|
| BF5 | 739 | 9 | 0.2 / - | 4096 | 28 / 8 / 240 | 14 draws, mean 9.93/58, range 8-11 |
| CAV3 | 846 | 9 | 0.2 / - | 4096 | 28 / 8 / 240 | 6 draws, mean 10.0/58 |
| BLV | 762 | 9 | 0.2 / - | 4096 | **40** / 8 / 240 | "0.22" label = single draw (lucky-draw band); >28 calls is on the established hurts/timeouts list |
| SA8 | 830 | 9 | 0.2 / - | 4096 | 28 / 8 / 240 | 4 draws, mean 9.75/58 |
| FX2 | 1052 | 9 | 0.2 / - | 4096 | 28 / 8 / 240 | 8 draws, mean 9.25/58 |
| GR24 | 553 | 6 | **1.0 / 64** | 4096 | 28 / 8 / 240 | 0.24 single draw (lucky-draw band) |
| FXS | 301 | 6 | 0.2 / - | **1024** | 28 / **6** / 240 | no repeated-draw evidence known |
| HIT | 174 | 6 | 0.2 / - | 4096 | 28 / 8 / 240 | no repeated-draw evidence known |
| PS11 | 730 | 6 | 0.2 / - | 4096 | **40** / 8 / **60** | no repeated-draw evidence known; 40 calls is on the hurts list |
| MH | 590 | 9 | **0.7 / 64** | **3072** | 28 / 8 / 240 | no repeated-draw evidence known |

All ten use top_p 0.95, max_output_tokens 8192, include_thoughts true, max_turns 80. Every budget number written in a prompt matches that bundle's own eval_config.yaml (no numeric mismatch found in any of the ten).
Identical files (md5): BF5 system.md == evgen_budgetfit_v5 == leoprovorov_scoreto == xiuchisun_budgetfit; FX2 system.md == prvsiyan_doubt.

Family structure (corrects the task's assumption): BF5, CAV3 and BLV are one family (BF5 is the base). **FX2 is not a BF5 derivative; it is SA8 plus 9 changed lines.** FXS is a compressed FX2. HIT is a compressed GR24. PS11 and MH are independent.

## 1. Technique table (rows) vs bundles (columns)

Y = present, y = weak/partial, - = absent, X = present but factually wrong against the harness.

| # | Technique | BF5 | CAV3 | BLV | SA8 | FX2 | GR24 | FXS | HIT | PS11 | MH |
|---|---|---|---|---|---|---|---|---|---|---|---|
| 1 | Persona "expert autonomous engineer" | Y | Y | Y | y | y | Y | y | - | y | Y |
| 2 | "Hidden tests are written from the issue; issue literals are the spec" framing | - | - | - | Y | Y | y | Y | y | - | y |
| 3 | Budget numbers restated in system prompt | Y | Y | Y | Y | Y | Y | Y | Y | - | Y |
| 4 | "Working tree is graded as-is even without submit_patch" | Y | Y | Y | Y | Y | Y | Y | Y | - | Y |
| 5 | Hard edit deadline: source file edited by tool call 12 | Y | Y | Y | Y | Y | Y | Y | Y | y (6-8, soft) | Y |
| 6 | Explicit call-phase plan (1-8 locate / 9-12 edit / 13-20 verify) | y | y | y | Y | Y | - | Y | - | - | Y |
| 7 | No new exploration after call 20 | Y | Y | Y | Y | Y | y | - | - | y (4 min) | - |
| 8 | Extract the contract (names, messages, types, edge cases) before first tool call | y | y | y | Y | Y | Y | Y | Y | Y | Y |
| 9 | One `git grep -n ... -- '*.py' \| head -20` localisation | Y | Y | Y | Y | y | Y | Y | Y | Y | Y |
| 10 | Batch several searches / reads into one run_command | - | - | - | - | Y | - | y | - | Y | y |
| 11 | Bounded reads (lines per read) | y | y | y | 40 | 40 | 120 | 60 | 120 | 80-120 | 80-120 |
| 12 | Bug: locate where behaviour is produced, check callers | - | - | - | Y | Y | - | - | - | y | Y |
| 13 | Feature: copy nearest sibling + registration points (`__all__`, dispatch, imports) | - | - | - | Y | Y | - | - | - | Y | Y |
| 14 | Run the issue's repro snippet once via `python -c` | - | - | - | Y | Y | - | y | - | y | - |
| 15 | Prefer edit_file; write_file only for new source files | y | y | y | Y | Y | Y | Y | - | Y | Y |
| 16 | edit_file hygiene (old_string copied exactly, short and unique) | - | - | - | - | Y | Y | Y | - | Y | Y |
| 17 | Fallback after failed edit_file (re-read; python replace after 2 fails) | - | - | - | - | Y | - | y | - | Y | Y |
| 18 | Fix cause not symptom; do not special-case the example | - | - | - | Y | Y | - | Y | - | Y | Y |
| 19 | Keep signatures / defaults / style; no refactor | Y | Y | Y | Y | Y | Y | Y | - | Y | Y |
| 20 | Use exact exception class and message text | Y | Y | Y | Y | Y | Y | Y | Y | Y | Y |
| 21 | Handle every edge case listed in the issue | - | - | - | Y | Y | - | y | - | Y | - |
| 22 | Targeted tests only; never bare pytest | Y (x3) | Y (x3) | Y (x3) | Y | Y | Y | Y | Y | Y | Y |
| 23 | Shell `timeout N` wrapper on the test command | - | - | - | 150 s | 150 s | - | 30 s | - | 35 s | - |
| 24 | Ignore pre-existing failures; never repair tests/environment | Y (x3) | Y (x3) | Y (x3) | Y | Y | Y | y | Y | Y | Y |
| 25 | Cap on verification (1-2 checks, one repair) | Y | Y | Y | Y | Y | Y | Y | Y | Y | Y |
| 26 | `py_compile` as cheap fallback check | y | y | y | Y | Y | - | - | - | Y | Y |
| 27 | `git diff` self-audit before submit | - | - | - | Y | Y | - | Y | Y | Y | Y |
| 28 | After submit_patch check patch_size/files_changed > 0 | Y | Y | Y | Y | Y | - | Y | - | - | - |
| 29 | If files_changed is 0: edit and submit again | - | - | - | Y | Y | - | Y | - | - | - |
| 30 | Submit even if the local check is red / skipped | - | - | - | - | - | Y | - | - | y | - |
| 31 | Explicit final text reply to end session | Y | Y | Y ("Done") | Y | Y | - | - | - | Y | - |
| 32 | Never create/modify/delete tests | Y (x2) | Y (x2) | Y (x2) | Y | Y | Y | Y | Y | Y | Y |
| 33 | Extended protected list (conftest.py, pytest.ini, pyproject, setup.cfg) | - | - | - | - | - | Y | - | Y | Y | Y |
| 34 | Scratch files only in /tmp | - | - | - | y | y | Y | - | Y | Y | X (says use write_file) |
| 35 | Never look outside /workspace; deps installed | Y | Y | Y | Y | Y | Y | Y | - | y | - |
| 36 | Graph tools: prohibit | Y | Y | Y | Y | Y | n/a | n/a | n/a | n/a | - (conditional use, X) |
| 37 | Never conclude "nothing to change"; non-empty patch required | Y | Y | Y | Y | Y | Y | Y | Y | - (says no cosmetic patch) | y |
| 38 | Decision rules for ambiguity / stuck / empty search | - | - | - | Y | Y | - | - | - | Y | - |
| 39 | Thinking-style control (caveman; ban "Wait/Actually/But/However") | - | Y | - | - | - | - | - | - | y | - |
| 40 | Never repeat an identical tool call | - | Y | - | y | Y | - | - | - | Y | Y |
| 41 | FastAPI `docs_src/` hint | Y | Y | Y | Y | Y | Y | Y | - | Y | Y |
| 42 | "HTTP status codes" in the contract list | Y | Y | Y | - | - | Y | - | Y | - | Y |
| 43 | Sync/async parity (`Client`/`AsyncClient`), `@overload` stubs | - | - | - | - | - | - | - | - | - | Y |
| 44 | Compaction awareness | - | - | - | - | - | - | Y (14k tokens) | - | - | Y (/tmp/plan.md) |
| 45 | get_status usage | - | - | - | - | - | Y (<90 s) | - | - | Y | Y |
| 46 | Problem statement injected into system prompt via ADK state template | - | - | Y | - | - | - | - | - | - | - |
| 47 | "Budget exhausted reply -> call submit_patch at once" | - | - | Y | - | - | - | - | - | - | - |
| 48 | Tool list restated in system prompt | - | - | - | - | - | - | - | - | - | Y |
| 49 | Pre-edit check / reproduction | - | - | - | y | y | - | Y | - | y (optional) | - |
| 50 | Time-based stop rule / reserve | - | - | - | - | - | y | y | - | Y (4 min, 75 s, 4 calls) | - |
| 51 | "Finish early" framing | - | - | - | - | - | Y | - | - | Y | - |
| 52 | Non-default sampling | - | - | - | - | - | T=1.0 | think 1024 | - | - | T=0.7, think 3072 |

Reading of the evidence: the four repeatedly measured bundles (BF5 9.93, CAV3 10.0, SA8 9.75, FX2 9.25) differ on rows 2, 6, 10, 12-14, 16-18, 21, 23, 27, 29, 38-40 and still land within one SD (1.56 tasks) of each other. No row has a measured effect. The rows shared by ALL four measured bundles are: 3, 4, 5, 7, 9, 19, 20, 22, 24, 25, 28, 31, 32, 35, 36, 37, 41 and the common config envelope. That shared core is the only thing with repeated-draw backing; everything else is unmeasured.

## 2. FastAPI / Rich / httpx / requests specific content (useless or harmful for private repos)

No prompt mentions Rich, requests, starlette or pydantic by name (grep: zero hits). Specific content found:

| Text | Where | Verdict for private repos |
|---|---|---|
| "For documentation code tasks (e.g. FastAPI), edit executable code under `docs_src/`" | BF5:17, CAV3:17, BLV:17, SA8:34, FX2:37, GR24:20, FXS:16; softer in PS11 ("Executable examples under docs_src can be the implementation target") and MH:29 | Useless: a private repo will not have `docs_src/`. Low harm, but it tells the model the repo may be FastAPI. |
| "I Gemma. FastAPI broke. I fix." (few-shot thought) | CAV3:35 | Harmful priming: a worked example naming the wrong framework inside the thinking template. |
| "HTTP status codes" as a contract item | BF5:16, CAV3:16, BLV:16, GR24:9, HIT:4, MH:23 | Web-framework bias; useless for non-web repos, harmless. |
| "sync and async variants (`Client` and `AsyncClient`)", "`@overload` type stubs" | MH:29 | httpx-specific; can trigger unnecessary multi-file edits. |
| "missing test data fixtures (e.g. `/test_data`)" | BF5:21, CAV3:21, BLV:21 | Artifact of the public training set; harmless. |
| `find tests -name "*<name>*.py"` | BF5:24 family, SA8/FX2 step 4 | Assumes a top-level `tests/` dir. The harness already sends a 3-level Workspace Layout tree, so the model can see the real test dir; a fixed `tests` path fails on `test/`, `src/pkg/tests/` layouts. |
| `git grep ... -- '*.py'` | all | Fine for Python repos; misses error strings stored in non-.py files. Minor. |

Caveat on "harmful": the leaderboard tasks already ARE private-repo tasks, and the bundles carrying these lines still average ~10/58. So the lines are measured as not catastrophic; removing them is a token saving with unmeasured upside, not a proven gain.

Unavoidable harness-side bias: the `read_file` tool description itself uses `"fastapi/main.py"` as its filepath example, and `run_command`'s description uses `"pytest tests/"` as its command example, which directly contradicts every prompt's "never run a full test directory" rule. That makes the never-bare-pytest rule worth keeping in the system prompt.

## 3. Contradictions and redundancy vs the harness

### 3.1 What the harness always sends (verified by running `build_agent_prompt`)
User message = task header + problem statement, optional `## Hints:`, `## Task Budget` (time, tool calls, turns), `## Execution Environment Rules` (240 s command timeout, 5000 chars command output, 150 lines and 10000 chars per read_file, offline / no pip), `## Instructions:` 0-5, optional `## Code Intelligence Tools`, `## Workspace Layout` (find, depth 3, max 200 lines).
Instructions verbatim in substance: 0 stay inside /workspace; 1 analyse the statement and hints; 2 "Inspect existing codebase conventions and test files before making edits"; 3 "Verify your implementation using targeted tests or inline assertions before submitting"; 4 "Call submit_patch only after your implementation is complete and verified"; 5 "As your final action, you must return a text-only response reporting your completion to terminate the session."

### 3.2 Harness mechanics that prompts get wrong or ignore (agent_runner.py 780-1100, tools/execution.py, tools/base.py)
1. **A text-only reply ends the session only if submit_patch was already called** (agent_runner.py ~850-865, `context.patch_submitted`). A text reply without a submission triggers a continuation nudge, up to 3 consecutive nudges, each costing one more LLM call. So "submit_patch, then one short text reply" is the fastest legal exit, and it matters for the 12-hour wall clock.
2. **Stale-submission trap.** `submit_patch` snapshots the diff at call time (`ctx.submitted_patch = diff`). The automatic working-tree fallback runs only when submit_patch was never called (agent_runner.py ~1053 `if not (... context.patch_submitted)`). Therefore the claim "the working tree is graded as it is" (row 4, in 9 of 10 prompts) is true only before the first submit_patch. Edits made after a submit and not re-submitted are lost; an early empty submit followed by a text reply ends the task with an empty patch. Only SA8/FX2/FXS tell the model to re-submit, and only for the files_changed == 0 case. HIT says "call submit_patch once", which is the riskiest wording.
3. `submit_patch` and `get_status` do not consume tool calls (`budget_gated(count_tool_call=False)`). PS11 states this correctly; BLV's "If a tool reply says the call budget is exhausted, call submit_patch at once; no other tool will run" is correct. No 28-call prompt tells the model that submit_patch is free.
4. From the 18th counted call onward on a 28-call budget, every tool result carries `budget_warning: "Only N tool call(s) remaining ... Finalize your edits and call submit_patch soon."` (tools/base.py, fires when remaining <= 10 and max >= 20). This harness nudge already implements "no new exploration after call 20"; row 7 is redundant but consistent.
5. `run_command` truncates stdout/stderr to 5000 chars **without any truncation flag**; `read_file` returns up to 150 lines / 10000 chars **with** `is_truncated` and `total_lines`. FX2's advice to read up to three ~40-line regions with `sed` in one run_command sits right at the 5000-char silent cut. read_file is the safer reader.
6. `write_file` and `read_file` reject absolute paths outside /workspace ("Path traversal detected"). **MH tells the model to use write_file "only in /tmp for notes"** and to save `/tmp/plan.md`: that call can only fail and burns a counted tool call. PS11 gets it right ("Never use write_file on /tmp").
7. Protected paths are silently stripped from the patch, not penalised: `test_*.py`, `*_test.py`, any `.py` under `tests/`, `test/`, `testing/`, plus `conftest.py`, `pytest.ini`, `pyproject.toml`, `tox.ini`, `setup.cfg`, `.pytest.ini`, `sitecustomize.py`, `usercustomize.py`, `*.pth`. "Modifying tests results in an automatic evaluation failure" (BF5 family) and "This is an automatic failure" (SA8/FX2) are false as mechanism but harmless as deterrent. The useful true statement is: such edits are discarded, and edits to pyproject.toml / setup.cfg are discarded too.
8. Untracked files created anywhere in /workspace enter the diff (`git add -N .`). Scratch files outside protected paths therefore ship in the patch. GR24's "fail grading" is overstated, but the /tmp rule (row 34) is sound.
9. `enable_sandbox_testing` defaults to True and the harness would say so in instruction 3 if pytest were disabled. PS11's "The competition sandbox may disable pytest" is speculative and redundant.

### 3.3 Per-prompt contradictions with the harness message
| Prompt | Contradiction / redundancy |
|---|---|
| BF5, CAV3, BLV | (a) Declares 3 graph tools and forbids them; if graph data exists for the repo the harness user message says "Use these tools for fast, targeted navigation" (direct system-vs-user conflict). (b) "they only accept exact fully-qualified ids" contradicts the tool descriptions, which advertise suffix matching (`'Class.method'`, `'parse_request'`). (c) "under 8-10 turns" vs "28 tool calls" vs harness "Max loop iterations: 80 turns": the word "turns" has three meanings. (d) never-bare-pytest stated 3 times, never-fix-tests 3 times, never-touch-tests 2 times, plus harness instruction 0 repeated in Anti-Patterns: about 200 of 739 words are repetition. (e) "Read only the specific target files... Do not wander" vs harness instruction 2 "Inspect ... test files before making edits" (mild). (f) "Once your targeted test passes: call submit_patch" gives no path for the case where no test can run, other than the budget section. |
| CAV3 | All of BF5, plus the FastAPI few-shot thought. "Never repeat a tool call" is a real addition. |
| BLV | All of BF5. 40 calls matches its own eval_config; conflicts with the established ">28 calls hurts". Template lines duplicate the problem statement that the user message already carries (see section 6). "reply with the single word Done" satisfies harness instruction 5 at minimum cost. |
| SA8, FX2 | Same graph-tool conflict (declared, forbidden with "They return nothing useful"). "An edit that exists counts, even if you never call submit_patch" subject to the stale-submission trap. `timeout 150` is tighter than, and consistent with, the harness 240 s. Otherwise the most harness-consistent of the measured prompts: explicit final summary, re-submit rule. FX2 adds the silent-truncation risk (3.2 item 5). |
| GR24 | "Call submit_patch ... even when the local check is red or you skipped it" contradicts harness instruction 4 ("only after ... complete and verified"). No final-text instruction; relies on harness instruction 5. "If get_status shows less than 90 seconds remaining" requires spending LLM turns on get_status polling. Otherwise consistent; 6 tools so no graph conflict. |
| HIT | No final-text instruction; "call submit_patch once" plus the stale-submission trap. Otherwise no contradiction; fully relies on the harness message for environment rules. |
| FXS | No final-text instruction. "Your history is compacted at about 14,000 tokens" matches README 7.2 (token_threshold 14,336). Pre-edit check (step 3) spends calls before the edit, in tension with its own edit-by-12 rule. Thinking budget 1024 is outside the measured envelope. |
| PS11 | "Do not manufacture a cosmetic patch just to edit early" is the opposite of row 37 used by every measured bundle. Speculative pytest-disabled text. 40 calls / 60 s timeout outside the measured envelope. Correct about free tools and /tmp. |
| MH | write_file-to-/tmp instruction is impossible (3.2 item 6). Recommends `search_similar_code` "when exact symbol names are unknown", but README 6.3 says the tool resolves the query against existing node keys/suffixes, so it cannot do free-text search. Tool list restated in the prompt duplicates the tool declarations. No final-text instruction. T=0.7 outside the measured envelope. |

### 3.4 Redundancy with the harness message (safe to shorten, not to rely on blindly)
Already stated by the harness on every task: budget numbers (row 3), stay in /workspace and deps pre-installed (row 35), targeted verification (row 22, positive form only), analyse the statement for paths/CLI/modules (row 8, weak form), final text reply (row 31). The harness does NOT state: the edit deadline, never-bare-pytest, ignore pre-existing failures, non-empty patch required, protected paths, re-submit after later edits, /tmp for scratch. Those are the places where a system prompt adds information.

## 4. Exact diffs inside the family

### 4.1 BF5 -> CAV3 (pure insertion, 12 lines after BF5 line 31; everything else byte-identical)
```
+ ## How You Think
+ You are Gemma 31B in a coding contest. Think short and plain, like a caveman. Act fast.
+ Example of good thinking:
+     I Gemma. FastAPI broke. I fix.
+     What wrong? I grep.
+     Found it. I edit small.
+     Test pass. I submit.
+ - Do not start a thought with "Wait", "Actually", "But" or "However". These start thought loops that go in circles.
+ - Never repeat a tool call you already made. If a result did not help, search a different name or read a different place.
+ - Make small, simple edits.
+ - Caveman talk is only for thinking. Write code, commands and file edits normally.
+ (blank line)
```
Configs identical. Measured: 10.0 (6 draws) vs 9.93 (14 draws): no detectable effect.

### 4.2 BF5 -> BLV (4 edits; config: max_tool_calls 28 -> 40)
```
30c30
<   3. Output a short summary of the fix to end the session.
>   3. Then reply with the single word Done.
32,33c32,33
< ## Budget: 28 tool calls, 8 minutes
< - You have at most 28 tool calls and 8 minutes for this task. ...
> ## Budget: 40 tool calls, 8 minutes
> - You have at most 40 tool calls and 8 minutes for this task. ...
36a37
> - If a tool reply says the call budget is exhausted, call submit_patch at once; no other tool will run.
45a47,49
> ## The task statement, verbatim
> {problem_description}
> {hints?}
```
Note BLV still says "By your 12th tool call" and "after your 20th tool call" (unchanged), so only the ceiling moved.

### 4.3 BF5 -> FX2
Not an edit of BF5: every one of the 45 lines differs except blank lines. FX2 shares ideas (28/8 budget, call-12 deadline, call-20 cutoff, graph-tool ban, docs_src line, never-bare-pytest, non-empty patch) but is a rewrite. Its true parent is SA8.

### 4.4 SA8 -> FX2 (the real diff; configs identical)
```
22,26c22,28   (section "## 2. Locate")
< - Use the paths and symbols from the issue directly. If there is no path, run one search: `git grep -n "most specific string or identifier" -- '*.py' | head -20`.
< - Use `read_file` on the relevant region (about 40 lines around the target) and not whole files.
< - For a bug: find where the wrong behaviour is produced, then check how callers use it with one `git grep -n "function_name" -- '*.py' | head`.
< - For a feature: ... copy its pattern. That pattern includes registration points such as `__all__`, option lists, dispatch tables, and imports.
< - If the issue includes a code snippet ... run it once with `python -c` ...
> - Use exact paths from the issue directly. When searches are necessary, combine independent searches for the issue's exact symbols, their callers and relevant test paths into one run_command. Use git grep with fixed-string patterns ... and git ls-files for tracked file paths; ...
> - Batch only searches whose inputs are already known. ... Limit each search to about 20 matching lines and keep total output short; never dump whole files or the repository tree.
> - Once the target is located, read the relevant implementation plus one relevant caller or test case. When both paths and line ranges are known, read these small regions in one run_command using sed with explicit line ranges, or use read_file for a single region. Aim for about 40 lines per region and at most three regions per command. ...
> - For a bug: find where the wrong behaviour is produced and use the caller or test to understand the contract before editing.
> - For a feature: ... (same, backticks removed)
> - Reuse paths and test names already discovered. Do not spend another tool call repeating a search that already answered the question.
> - If the issue includes a code snippet ... (same, backticks removed)
29c31,32      (section "## 3. Edit")
< - Use `edit_file` for changes to existing code. Use `write_file` only for a genuinely new source file that the issue requires.
> - Use edit_file for changes to existing code. Copy old_string exactly from the source, including whitespace, and choose a short unique match. Use write_file only for a genuinely new source file that the issue requires.
> - If edit_file reports no match or multiple matches, read the exact source region and retry with a smaller unique snippet. Never repeat an identical failed edit. After two matching failures, use one inline Python script through run_command with a quoted heredoc; assert that the old text occurs exactly once before replacing it and writing the file. Preserve unrelated content and do not rewrite the file from memory.
```
Net: FX2 = SA8 + command batching + sed multi-region reads + edit-failure recovery (+222 words). Measured: FX2 9.25 (8 draws) vs SA8 9.75 (4 draws): no gain, direction slightly negative, within noise.

### 4.5 FX2 -> BLV
Complete rewrite in both directions (same as 4.3 plus the 4.2 edits).

## 5. Recommended minimal technique set for a generic private-repo task

Tags: [E] evidence-backed = present in all four repeatedly measured bundles (no ablation exists, so "backed" means "inside the measured envelope"); [P] principled-but-unmeasured = follows from verified harness mechanics; [S] speculative.

Priority order:
1. [E] Keep the measured envelope unchanged: single agent, temperature 0.2, top_p 0.95, max_output_tokens 8192, thinking 4096, 28 tool calls, 240 s command timeout, 80 turns, 7-8 minutes.
2. [E] Non-empty source patch is mandatory: "an unedited tree scores zero", "never conclude nothing needs to change", best-guess edit by tool call 12.
3. [E]+[P] Never run a full test suite or a test directory; name one test file (plus `-k`). Keep it explicit because the run_command tool description shows `pytest tests/` as its example. Also the main protection for the 12-hour limit.
4. [E] Ignore pre-existing failures (fixtures, imports, data); never repair tests or the environment; at most one check and one repair.
5. [P] Exit protocol matched to the real loop: after the last edit call submit_patch, confirm files_changed > 0, then reply with one short text line. State that any edit made after submit_patch needs another submit_patch, and that submit_patch does not use up tool calls.
6. [E] Localise with one `git grep -n -F "<most specific literal>" | head -20`, then a bounded `read_file` range; no wandering.
7. [E] Exact-contract rule: names, signatures, exception classes and message strings from the issue are copied character for character (drop "HTTP status codes").
8. [E] Never create/modify test files; phrase it truthfully and extend it: edits to tests, conftest.py, pytest.ini, pyproject.toml, setup.cfg, tox.ini are discarded.
9. [P] Scratch work only in /tmp via run_command (heredoc or `python -c`); never write_file outside /workspace (it errors) and never leave stray files in /workspace (they enter the diff).
10. [E] Minimal change; keep signatures, defaults, style; no refactor.
11. [P] Declare 6 tools and delete the graph-tool sentence, OR keep 9 tools and the BF5 sentence exactly as measured. Do not mix (never mention undeclared tools). 6 tools gives a user message identical to the no-graph case and removes the only system-vs-user conflict; 9 tools + ban is the configuration with 32 measured draws. Both are defensible; 6 tools is the cleaner, 9 the more measured.
12. [P] From SA8: feature tasks copy the nearest sibling including registration points; bug tasks fix where the behaviour is produced. Short, generic, repo-agnostic (SA8 9.75 over 4 draws, so inside noise).
13. [P] edit_file hygiene in one line: old_string copied exactly, short and unique; on a failed match re-read the region and retry smaller, never repeat the identical call.
14. [S] Problem statement pinned in the system prompt via `{problem_description}` and `{hints?}` so it survives event compaction (threshold 14,336 tokens). Costs the statement's tokens a second time on every request. Only BLV used it (one lucky-band draw, confounded with 40 calls).
15. [S] "Never repeat a tool call" / anti-loop wording (CAV3 has it, no measurable effect).

Techniques to drop:
- FastAPI `docs_src/` line, "HTTP status codes", `Client`/`AsyncClient`/`@overload` parity, the caveman block (FastAPI few-shot; 10.0 vs 9.93 = no gain for +107 words).
- BF5's triple repetition of the pytest / fix-tests rules and the "under 8-10 turns" sentence.
- False mechanism claims: "automatic evaluation failure", "they only accept exact fully-qualified ids", MH's write_file-to-/tmp, MH's search_similar_code-for-unknown-names, PS11's pytest-may-be-disabled.
- PS11's "do not manufacture a cosmetic patch just to edit early" (opposes the one rule every measured bundle shares).
- FX2's sed multi-region batching and heredoc replacement recipe (longest prompt, lowest measured mean, silent 5000-char truncation risk).
- MH's `/tmp/plan.md` anchor and in-prompt tool list; GR24's get_status polling.
- Everything outside the measured envelope: temperature 1.0 / 0.7, top_k, thinking 1024 / 3072, 40 tool calls, 60 s command timeout, pre-edit test runs.
- `find tests -name ...` with a hard-coded `tests` path (use the Workspace Layout tree the harness already supplies).

Wall-clock note that should shape the choice: 12 h / 120 tasks = 360 s per task; minus ~52 s setup leaves about 308 s mean agent time. A bundle whose sessions routinely run to the 8-minute cap cannot finish (120 x (52 + 480) s = 17.7 h). The prompt elements that end sessions early (rows 25, 28, 31; the "Done" reply; no polling; no post-submit exploration) are therefore safety features for the hard limit, not just score features.

## 6. Curly braces, and 6 vs 9 tools

### 6.1 Curly braces
- In the ten prompts only BLV contains braces: lines 48-49, `{problem_description}` and `{hints?}`.
- Elsewhere in candidates/: evgen_v24_p18 line 86 `{problem_description}`; evgen_p33 line 22 `{p33_contrast_note?}` (optional, resolves to empty).
- Mechanism (ADK 1.36.1 `google/adk/utils/instructions_utils.py` lines 70-125, regex `{+[^{}]*}+`): the harness creates the session with state `problem_description` (always) and `hints` (only when non-empty) (agent_runner.py 676-686). ADK substitutes `{name}` from state. If `name` is a valid Python identifier and is NOT in state, ADK raises `KeyError("Context variable not found")` unless written `{name?}` (then empty string). Text inside braces that is not an identifier (`{}`, `{"a": 1}`, `{a, b}`) is left untouched. Double braces do NOT escape: `{{x}}` is stripped to `x` and raises the same KeyError.
- Consequences: `{problem_description}` is always safe; `{hints}` without `?` would crash every task that has no hints; `{hints?}` is safe. Any stray `{word}` in system.md (for example an f-string or a format placeholder in an example) would raise on every task. Substitution is single-pass over the template, so braces inside the injected problem statement are not re-expanded.
- Recommendation: keep system.md free of braces unless deliberately using `{problem_description}` / `{hints?}`.

### 6.2 6 tools vs 9 tools (verified by executing the real `build_agent_prompt`)
- No graph/embedding data for the task repo: the user message is byte-identical for 6 and 9 declared tools (1597 chars in the test case).
- Graph `.json` and embedding `.npz` (>100 bytes) present for the repo: the 9-tool bundle gets an extra 595-char `## Code Intelligence Tools` section ending "Use these tools for fast, targeted navigation" with the three tools listed; the 6-tool bundle gets nothing and its message equals the no-graph message. Only declared graph tools are listed.
- Independent of that section, 9 tools adds three function declarations (with docstrings and argument schemas) to every model request; graph tool calls are budget-gated and consume counted tool calls even when they return an error.
- The `File view limit` / `File character limit` lines depend on `read_file` being declared (all ten declare it).
- Whether graph data exists for the private repos in the scoring environment could not be determined locally. If it exists, every 9-tool bundle with a graph ban carries a system-vs-user contradiction on every task; if it does not, 9 vs 6 differs only by the three extra tool declarations.
