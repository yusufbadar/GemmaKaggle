# Harness mechanics for a ParallelAgent N-fixer design

## Bottom line
1. Loader accepts it. `agent_class: SequentialAgent|ParallelAgent|LoopAgent` + `sub_agents: [{config_path: ...}]`, `agent_tool`, `skills`, per-agent `generate_content_config` (temperature, seed) all compile; nothing rejects them.
2. Branches are truly concurrent (asyncio.TaskGroup): N LLM requests are in flight at once, no client semaphore. Native tools are sync and serialised; skill scripts run in threads (concurrent).
3. Blocker A: ONE tool budget. `ctx.tool_calls_used` is per task, shared by all agents, AgentTool children and `run_skill_script`. 3 fixers share the 28. Turns (80) and wall clock are shared too.
4. Blocker B: compaction is session-wide, not per branch. Any branch whose last prompt >= 14336 tokens triggers a summary of ALL branches' events (keeps the globally last 5), and the branch-less summary is shown to every branch.
5. Blocker C: `read_file/edit_file/write_file` only accept paths under `/workspace`. Copies must live inside it (e.g. `/workspace/.wt/a`) and be put in `.git/info/exclude`, or fixers work via shell/skill scripts only.
6. Blocker D: the patch is always `git diff` of `/workspace` vs `_swegemma_baseline`. The winner's diff must be applied back into `/workspace` before `submit_patch`.
7. Blocker E: `submit_patch` is global. Once set, the first text-only final event of ANY agent ends the run. Give `submit_patch` only to the last (selector) agent.
8. A nudge re-runs the whole root pipeline (all fixers again). A branch exception cancels its siblings and aborts the task (fallback diff still taken).
9. Agent after the ParallelAgent has no branch, so it sees every branch's history: use `include_contents: none` + `{key?}` state.
10. Verdict: mechanically workable only as "N cheap fixers (about 8 calls each) + selector", or with work moved into skill scripts (1 call each, unbounded work inside). YAML shape at the end.

Abbreviations: `SP` = `/Users/yusufbadar/Kaggle Gemma/val/.venv/lib/python3.12/site-packages`,
`AR` = `SP/swegemma/harness/agent_runner.py`, `CTX` = `SP/swegemma/context.py`,
`CT` = `SP/google/adk/flows/llm_flows/contents.py`, `CMP` = `SP/google/adk/apps/compaction.py`,
`ST` = `SP/google/adk/tools/skill_toolset.py`, `PA` = `SP/google/adk/agents/parallel_agent.py`.
Versions: google-adk 1.36.1, swegemma 0.2.11, adk_submission 0.2.13, Python 3.12.
Nothing here was run against a live model; "VERIFIED" = read in source, "INFERRED" = deduced from it.

---------------------------------------------------------------------------------------------------

## 1. Tool-call budget

- VERIFIED. Enforced in the tool wrapper, not in ADK. `@budget_gated` (`SP/swegemma/tools/base.py:72-112`)
  calls `ctx.check_budget(count_tool_call=...)` (`CTX:468-551`), which under `self._lock` returns a
  `BudgetExceeded` JSON when `self.tool_calls_used >= self.budget.tool_calls` and otherwise does
  `self.tool_calls_used += 1` (`CTX:549-550`).
- VERIFIED. The counter is on the single per-task context. All tools are closures over that one `ctx`
  (`tools = context.create_tools()`, `AR:601`; `SP/swegemma/tools/__init__.py:37-45`) and the same registry is
  used for every agent in the tree (`AR:616-618`). So it is **global across root, sub-agents and parallel
  branches**: 3 fixers share 28.
- VERIFIED. Exhaustion is not an exception: the tool is not executed and the model gets
  `{"status":"error","error_type":"BudgetExceeded",...}`. The harness stops only after the current `run_async`
  returns: `AR:932-945` sets "Agent exceeded tool call budget" and breaks, no nudge. The fallback diff is then
  taken (`AR:1054-1078`). In a pipeline this means the remaining agents still run (each LLM call returning errors
  for counted tools) until the pipeline ends.
- VERIFIED. Free tools: `submit_patch`, `get_status` (`count_tool_call=False`,
  `SP/swegemma/tools/execution.py:76`, `:119`).
- VERIFIED. **`run_skill_script` is counted (1 per call).** `AdkSandboxCodeExecutor.execute_code` first calls
  `self.budget_check_fn()` (`SP/adk_eval_core/sandbox/base.py:179-186`), wired to `context.check_budget`
  (`AR:609-615`), whose default is `count_tool_call=True`. When exhausted the script is not run and the JSON
  error comes back as `stderr`. No `budget_warning` is attached to skill results.
- VERIFIED (by absence). `load_skill` / `load_skill_resource` never reach the executor or `check_budget`; the
  harness only sanitises their args (`AR:61`, `AR:97-131`, `AR:250-259`). Free in tool budget, one LLM turn each.
- VERIFIED. An AgentTool invocation itself is not counted (`SP/google/adk/tools/agent_tool.py:203-290`, no
  budget hook). The inner agent's tools are the same ctx-bound functions, so **its tool calls are counted** in
  the shared counter.

## 2. Wall clock and turns

- VERIFIED. One `asyncio.timeout(max_time_minutes*60)` wraps the whole outer loop (`AR:718-728`, `:783`);
  it covers every sub-agent and branch. `TimeoutError` -> `AR:1026-1031`, fallback diff still taken.
- VERIFIED. `RunConfig(max_llm_calls=remaining_turns)` per `run_async` (`AR:789-801`). ADK counts in
  `_InvocationCostManager` (`SP/google/adk/agents/invocation_context.py:82-98`, `:318-329`), incremented before
  every LLM call (`SP/google/adk/flows/llm_flows/base_llm_flow.py:1291`). ParallelAgent builds branch contexts
  with `invocation_context.model_copy()` (`PA:41`); a shallow pydantic copy shares private attributes (checked
  with a 5-line snippet: `a._m is b._m` -> True). So **`max_llm_calls` is global per invocation across
  branches**. Sequential sub-agents get the same `ctx` object (`sequential_agent.py:77`).
- VERIFIED. Harness turn counter `llm_calls_used` counts every non-partial model event from any author
  (`CTX:277-299`, comment "from root or sub-agents"). `max_turns` is shared.
- VERIFIED. AgentTool children run in a new `Runner` with a new `InMemorySessionService` and **no run_config**
  (`agent_tool.py:241-268`), so ADK's `max_llm_calls` does not apply inside them. Parent plugins are propagated
  (`include_plugins=True`, `agent_tool.py:126`, `:236-240`), so the display plugin still feeds
  `handle_adk_event` and the harness turn counter (INFERRED for the plugin path).
- INFERRED. `LlmCallsLimitExceededError` raised inside a parallel branch surfaces as an `ExceptionGroup`
  from the TaskGroup; it misses `except (TimeoutError, LlmCallsLimitExceededError)` and lands in
  `except Exception` (`AR:1039-1043`) as "Sandbox execution error". Outcome is the same (fallback diff).

## 3. ParallelAgent behaviour (ADK 1.36.1)

- VERIFIED. Concurrency: one task per sub-agent in an `asyncio.TaskGroup` (`PA:51-85`, 3.11+ path selected at
  `PA:186-190`). Each branch waits after each event until the runner has consumed it
  (`await resume_signal.wait()`, `PA:63-66`), then continues. LLM calls are `await acompletion(...)`
  (`SP/google/adk/models/lite_llm.py:2467`), so N requests are in flight together.
- VERIFIED. Native tools are plain sync functions executed on the event loop and additionally serialised by
  `ctx.tool_lock` (`base.py:82-93`, `CTX:68`). A 60 s pytest in one branch freezes every branch's client side
  (vLLM keeps generating). Tool time is additive, LLM time overlaps.
- VERIFIED. History isolation: branch = `"<parallel_name>.<sub_agent_name>"` (`PA:40-48`). An event is visible
  when `invocation_branch == event.branch or invocation_branch.startswith(event.branch + '.')`, and
  **always when either side has no branch** (`CT:748-763`). So each fixer sees the initial task message
  (no branch) and its own events, not its siblings'.
- VERIFIED. Consequence: the agent that runs after the ParallelAgent inside a SequentialAgent has no branch and
  **sees all events of all branches** (rewritten as "For context: [fixer_x] said ..." user text). That can
  overflow 32k. `include_contents: none` (allowed by schema, `schema.py:284`) limits it to the current turn,
  which starts at the latest user or other-agent event (`CT:542-582`); the task prompt is then not included,
  so put `{problem_description}` in that agent's instruction.
- VERIFIED. State is one shared session (`AR:675-686`). `output_key` stores the agent's final non-thought text
  as a state delta on its final event (`SP/google/adk/agents/llm_agent.py:830-860`). Different keys from
  different branches simply coexist. A later agent can template `{key}` in its instruction (state is read on
  every call, see `research/wf/adk_internals.md` section 4). Use `{key?}`: a branch that never produced final
  text leaves the key unset and a bare `{key}` raises KeyError and aborts the task.
- VERIFIED. Agent names must be unique in the tree (`SP/google/adk/agents/base_agent.py:571-612`), so each
  fixer needs its own YAML with its own `name` (they can `!include` the same prompt file).
- INFERRED (TaskGroup semantics + `PA:71-85`). An exception in one branch cancels the other branches and
  propagates; the harness aborts the task (`AR:1039-1043`) and takes the fallback diff. Typical triggers:
  context overflow 400 in one branch, bare `{key}` KeyError.
- VERIFIED. A ParallelAgent has no nudge or completion logic of its own; it ends when all branches emitted a
  final (text-only) event.

## 4. Tools, paths, cwd, limits

- VERIFIED. Registry: `run_command, read_file, write_file, edit_file, submit_patch, get_status,
  get_code_neighbors, search_similar_code, get_code_subgraph` (`SP/swegemma/tools/__init__.py:37-45`). Each
  LlmAgent lists its own subset in `tools:`; unknown names fail compilation (`resolvers/tools.py:64-65`).
- VERIFIED. File tools go through `_resolve_workspace_path` (`SP/swegemma/tools/workspace.py:22-55`): the path
  must be relative or start with `/workspace/`; any other absolute path raises "Path traversal detected", and
  the resolved path must stay inside `/workspace`. **`/tmp/wt1` is unreachable for read/edit/write_file;
  `/workspace/.wt/a/pkg/x.py` works** (`.wt/a/pkg/x.py` relative also works).
- VERIFIED. `run_command` has no path restriction. Docker: `exec_run(['/bin/bash','-c','timeout -k 5s N
  /bin/bash -c <cmd>'])` with no workdir argument (`SP/swegemma/sandbox/docker.py:693-712`), so cwd is the
  container's `working_dir='/workspace'` (`docker.py:90`, `:679`). Subprocess backend: `cwd=workspace_dir`,
  and the literal strings `/workspace` and `/tmp` in the command are regex-rewritten to per-sandbox dirs
  (`SP/swegemma/sandbox/subprocess.py:432-448`, `:497`).
- VERIFIED. No per-agent cwd exists. A different directory per sub-agent is possible only by prompting
  (`cd /workspace/.wt/a && ...` in every command, `.wt/a/...` prefix in every file path).
- VERIFIED. Timeout: `min(command_timeout_seconds, max(5, remaining_task_seconds))`
  (`execution.py:31-45`); default 300 (`SP/swegemma/budget.py:29`), set by eval_config `timeout_seconds`
  (example bundle uses 240). Output: stdout and stderr each cut to `max_stdout_chars` = 5000
  (`budget.py:30`, `execution.py:54-56`); read_file 10000 chars (`budget.py:32`).

## 5. Final patch

- VERIFIED. `submit_patch` (`execution.py:76-116`) runs `cd /workspace && git add -N .` then
  `cd /workspace && (git diff --binary _swegemma_baseline 2>/dev/null || git diff --binary HEAD)`, strips
  protected test files, stores `ctx.submitted_patch`, sets `ctx.patch_submitted = True`. Last call wins.
- VERIFIED. Fallback when never submitted: the identical two commands (`AR:1054-1078`), on every kind of
  ending (timeout, budget, crash, nudges exhausted).
- VERIFIED command / INFERRED git semantics. `git add -N .` marks untracked files intent-to-add, so new files
  appear in the diff. It honours `.gitignore` and `.git/info/exclude`. The harness pre-populates exclude with
  `__pycache__/, *.pyc, .pytest_cache/, *.egg-info/, build/, dist/, .coverage, .adk_exec_*.py`
  (`SP/swegemma/harness/container_setup.py:498-503`). Baseline = `git add -A && git commit && git tag -f
  _swegemma_baseline` (`container_setup.py:575-582`).
- INFERRED. A repo copy or worktree inside `/workspace` that is not excluded would be swept into the patch
  (thousands of new files, or a gitlink for a nested `.git`). `echo '.wt/' >> /workspace/.git/info/exclude`
  must run before the first submit/fallback. A diff taken inside a copy is never used by the harness; only
  the `/workspace` working tree counts.
- VERIFIED. `submit_patch` does not stop anything by itself. The harness breaks out of the event stream when a
  model-authored final event has visible text, no function call/response, and `context.patch_submitted`
  (`AR:841-864`), then leaves the outer loop (`AR:920-922`). The check is not per agent: **after any agent's
  submit, the next text-only final event from any agent (a sibling branch finishing, the submitter's own
  closing line) ends the whole run** and the patch is the last snapshot. Two branches submitting: second
  snapshot overwrites the first (both snapshot the same shared `/workspace`), run ends at the next final text.

## 6. Nudges and re-runs

- VERIFIED. After each `run_async`, if no patch was submitted and budgets remain, the harness sends a new user
  message and calls `runner.run_async` again; 3 consecutive nudges without a tool call end the session
  (`AR:962-1024`).
- VERIFIED. ADK chooses the agent for the new message with `_find_agent_to_run`
  (`SP/google/adk/runners.py:1082-1134`): a sub-agent is resumed only if every ancestor has
  `disallow_transfer_to_parent` and it is False (`runners.py:1136-1156`). Sequential/Parallel/Loop agents lack
  that attribute, so with a workflow root the **root is selected and the whole pipeline restarts**: all fixers
  run again (each sees its own earlier branch history plus the branch-less nudge), then the selector again.
- Consequence: the only clean ending is the last agent calling `submit_patch` followed by a short visible
  text. A selector that ends with text only costs a full pipeline re-run per nudge.

## 7. Compaction

- VERIFIED. Config comes from the harness (`AR:694-695`), not the bundle: token_threshold 14336,
  event_retention_size 5 (`comp/HARNESS_README.md:570-574`). The check runs before every LLM call of every
  agent (`SP/google/adk/flows/llm_flows/compaction.py:32-55`).
- VERIFIED. Trigger value = `prompt_token_count` of the most recent event with usage metadata, scanning
  `reversed(session.events)` **without branch filter** (`CMP:156-168`). Not a sum: three branches do not
  triple the count. But a small branch is compacted as soon as a sibling's latest call was >= 14336.
- VERIFIED. Candidates = all non-compaction session events after the last compaction, **all branches**
  (`CMP:239-296`, called with `events=session.events` at `CMP:451-454`). Only the globally last 5 events stay
  raw. The summary event is created without a branch (`SP/google/adk/apps/llm_event_summarizer.py:133-138`),
  so it is visible to every branch (`CT:756-757`), and every raw event inside its timestamp range is dropped
  for every branch (`CT:403-414`).
- INFERRED consequence. One compaction during the parallel phase gives all fixers one mixed summary of each
  other's thoughts and removes most of their own history. Not a crash, but it destroys branch isolation. Each
  compaction is also an extra blocking LLM call. Keep every branch under ~14k prompt tokens (short fixers).

## 8. Skills

- VERIFIED. `skills: [skills/<name>]` on an LlmAgent -> `load_skill_from_dir` -> ADK `SkillToolset(skills,
  code_executor, script_timeout, additional_tools)` (`SP/adk_submission/resolvers/tools.py:129-264`,
  `builders/llm.py:67-69`). Tools exposed: list/search skills, `load_skill`, `load_skill_resource`,
  `run_skill_script` (`ST:92-254`, `:714`). Path validated inside the bundle, no symlinks, 50 MiB per skill.
- VERIFIED. Scripts execute **inside the task sandbox**: the executor writes
  `/workspace/.adk_exec_<hex>.py` and runs `python3` on it via `sandbox.run_command`
  (`SP/adk_eval_core/sandbox/base.py:201-210`). The wrapper materialises the skill's `references/`, `assets/`,
  `scripts/` into a temp dir, `chdir`s there, then `runpy.run_path` for `.py` or `subprocess.run(['bash',...])`
  for `.sh/.bash` (`ST:571-710`). cwd is the temp dir, so scripts must address the repo by absolute path
  (on the subprocess backend `/workspace` inside script text is not rewritten; the example bundle resolves it
  from env, `candidates/evgen_v24_p18/skills/repo-tools/scripts/guards.py:43`).
- VERIFIED. Args: `args` dict -> `--k v` pairs, or `args` list -> positional; `short_options` -> `-k v`;
  `positional_args` after `--` (`ST:638-678`, `:776-812`). All values become strings in `sys.argv`.
- VERIFIED. Timeout = `min(script_timeout, remaining task time)` where script_timeout =
  `command_timeout_seconds` or 300 (`AR:604-615`, `base.py:187-199`).
- VERIFIED. Output is returned as `{skill_name, file_path, stdout, stderr, status}` with **no truncation**
  (`ST:530-536`); the script must cap its own output.
- VERIFIED. Execution is `await asyncio.to_thread(execute_code, ...)` (`ST:494-498`) and not under
  `tool_lock`: skill scripts of different branches run concurrently, unlike `run_command`.
- So yes: one `run_skill_script` call (1 budget unit) can create N repo copies, or apply an edit and run
  pytest, or run the same test in N copies and print a ranking. It cannot call the LLM (no network).

## 9. Loader / validator restrictions

- VERIFIED. Four agent classes via discriminated union (`SP/adk_submission/schema.py:257-413`); builders in
  `builders/workflows.py:40-140`, `builders/sub_agents.py:17-75`, `builders/llm.py:33-97`. No rule rejects
  workflow agents, sub_agents, agent_tool or skills.
- VERIFIED. Workflow agents accept only `name, description, sub_agents, before/after_agent_callbacks`
  (+ `max_iterations` for LoopAgent); all models are `extra="forbid"` (`schema.py:247`, `:326-361`).
  `sub_agents` entries are `{config_path: ...}` only (`schema.py:45-54`), resolved inside the bundle.
- VERIFIED. Limits: 500 agents, depth 50, 1000 skills, loop iterations <= 500
  (`SP/adk_submission/limits.py:184-195`, `compiler.py:225-228`).
- VERIFIED. `generate_content_config` is per LlmAgent: temperature, top_p, top_k, max_output_tokens,
  stop_sequences, penalties, response_mime_type, seed, thinking_config (`schema.py:204-213`). Constraints:
  max_output_tokens 1..32768, thinking_budget 0..32768, defaults 16384 / 4096 when omitted
  (`SP/swegemma/config.py:59-67`). Different temperature/seed per fixer is allowed. Thinking config and seed
  are baked into a cloned model object per agent (`builders/llm.py:75`).
- VERIFIED (README) / not found in installed packages. One declared base model for the whole tree
  (`validate_single_declared_model`, `comp/HARNESS_README.md:187`); every agent must name the same model.
- Not present in the 4 example bundles: none uses workflow agents or agent_tool (all single LlmAgent;
  `evgen_v24_p18` uses a skill). The multi-agent path is untested by public examples.

## 10. Per-request LLM settings

- VERIFIED. Client = `LiteLlm(model='openai/<name>', api_base, api_key, num_retries=5)`
  (`SP/swegemma/cli.py:67-75`); no explicit request timeout is set there. Plus `ModelRetryPlugin`
  (5 retries, 3 s initial, x2, max 60 s; `SP/adk_eval_core/plugins/retry_plugin.py:33-50`, `:149`).
- VERIFIED. Non-streaming (`lite_llm.py:2467`). `max_output_tokens` -> `max_completion_tokens`, thinking via
  `chat_template_kwargs.enable_thinking` + `thinking_token_budget` (details in `adk_internals.md` section 3).
- VERIFIED (grep). No `Semaphore`/`Lock` in `lite_llm.py` or the harness model path; the only semaphore is
  the task-level `--concurrency` one (`SP/swegemma/evaluate.py:597`). N branch requests reach vLLM together;
  throughput per request then depends on vLLM batching (not measurable here).

---------------------------------------------------------------------------------------------------

## YAML shape the loader accepts (INFERRED from schema; not compiled here, run `val/validate_bundle.py`)

`agent.yaml`
```yaml
name: pipeline
agent_class: SequentialAgent
sub_agents:
  - config_path: sub_agents/fanout.yaml
  - config_path: sub_agents/selector.yaml
```
`sub_agents/fanout.yaml`
```yaml
name: fanout
agent_class: ParallelAgent
sub_agents:
  - config_path: fixer_a.yaml      # sibling file; `sub_agents/fixer_a.yaml` (root-relative) also resolves
  - config_path: fixer_b.yaml
  - config_path: fixer_c.yaml
```
Path rules (VERIFIED): `config_path` may not be absolute or contain `..`; it is tried relative to the
referencing YAML's directory first, then relative to the bundle root
(`SP/adk_submission/context.py:98-124`). `!include` resolves relative to the including file's directory and
must stay inside the bundle (`SP/adk_submission/yaml_loader.py:47-78`). Whether `..` inside an `!include`
path is accepted was NOT confirmed (it goes through `validate_sandboxed_path`, not the lexical `..` check);
safest is `sub_agents/prompts/*.md` with `!include prompts/fixer_a.md`.
`sub_agents/fixer_a.yaml` (b, c identical except name, output_key, directory, temperature/seed)
```yaml
name: fixer_a
model: gemma-4-31b-it-qat-w4a16-ct
instruction: !include ../prompts/fixer_a.md   # must say: work only in /workspace/.wt/a
tools: [run_command, read_file, edit_file]     # no submit_patch here
output_key: fix_a
generate_content_config:
  temperature: 0.2
  seed: 1
  max_output_tokens: 8192
  thinking_config: {thinking_budget: 4096, include_thoughts: true}
```
`sub_agents/selector.yaml`
```yaml
name: selector
model: gemma-4-31b-it-qat-w4a16-ct
include_contents: none
instruction: !include ../prompts/selector.md   # uses {problem_description} {fix_a?} {fix_b?} {fix_c?}
tools: [run_command, submit_patch]
```
Open points to check before building: `..` in `!include` paths (above); who creates the copies (a first sequential
agent or a skill script, plus the `.git/info/exclude` line); budget split (setup 1-2, 3 fixers x ~7, selector
~4 = 28).
