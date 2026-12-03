# ADK / swegemma internals: compaction, errors, budgets, termination

Source-code findings (ADK 1.36.1 + installed swegemma/adk_submission/adk_eval_core), each confirmed
where marked EMPIRICAL by a scripted mock-vLLM run through the real `run_agent_sandbox` loop
(modified copy of `val/dryrun.py`, bundle `candidates/budget_fit_v5_c9829b6a`).

Abbreviations: `SP` = `/Users/yusufbadar/Kaggle Gemma/val/.venv/lib/python3.12/site-packages`.
`AR` = `SP/swegemma/harness/agent_runner.py`. `CMP` = `SP/google/adk/apps/compaction.py`.
`LL` = `SP/google/adk/models/lite_llm.py`. `CT` = `SP/google/adk/flows/llm_flows/contents.py`.

Not verifiable locally (no vLLM, no Gemma chat template): the exact vLLM overflow rule and how the
Gemma-4 template renders earlier `reasoning` fields. Those two points rest on the harness README.

---------------------------------------------------------------------------------------------------

## 1. Context compaction

### 1.1 When it triggers
- Token-threshold compaction is a **request processor that runs before EVERY LLM call**, in the
  middle of an invocation: `SP/google/adk/flows/llm_flows/compaction.py:32-55`, registered between
  `instructions` and `contents` in `single_flow.py:45-50`. (The comment in `runners.py:599-600`
  "we don't compact in the middle of an invocation" is stale.)
- Condition (`CMP:443-449`): `prompt_token_count` of the **most recent session event that carries
  usage_metadata** is `>= 14336`. That number is vLLM's real `usage.prompt_tokens` of the PREVIOUS
  LLM call (`LL:1682-1690`, `CMP:156-173`), i.e. system prompt + tool schemas + whole history as
  tokenised by the server. Fallback when no usage exists: chars/4 of text parts (`CMP:125-153`).
- The measurement **lags one step**: it does not include the previous assistant output nor the
  latest tool result. A step may add up to ~8192 (assistant output incl. thoughts) + ~4-5k tokens
  (tool result) on top of a prompt that was just under 14336.
- Second precondition (`CMP:252-259`): more than `event_retention_size` (5) raw events exist after
  the last compaction's end timestamp. Otherwise nothing happens.
- The sliding-window part (`compaction_interval=15`, `overlap_size=2`) counts **invocations**
  (`run_async` calls), `CMP:613-633`. One task = 1 invocation + at most a few nudge invocations,
  so 15 is never reached. It is inert here. Only the token threshold matters.
- There is also a **post-invocation** pass (`runners.py:598-609`): when a turn ends and no
  token compaction ran during that invocation, the same token check runs once more. EMPIRICAL
  (`trail`): final text-only reply on a call whose prompt was 14478 tokens -> a summary LLM call
  ran after the reply, before the harness nudge.

### 1.2 What is summarised, what stays verbatim
- Candidates = all non-compaction events after the last compaction (`CMP:252-257`). The split
  keeps the last 5 events, moved earlier so that no retained tool response loses its tool call
  (`CMP:389-422`). With one tool call per step this retains **6 events = the last 3 complete
  (assistant tool-call, tool-result) pairs**. Everything before is replaced.
- **The first user message (problem statement, budget block, instructions, workspace layout) IS
  compacted.** It is event 0 and is inside the compacted range; raw events whose timestamp lies in
  a compaction range are dropped from the prompt (`CT:403-414`). EMPIRICAL: after the first
  compaction the message list is `system, user("For context:" / "[model] said: <summary>"),
  assistant, tool, assistant, tool, assistant, tool`.
- How the summary appears: the summary is materialised as an event with `author='model'`
  (`CT:390-401`); since that author is not the agent name it is rewritten as another agent's
  message (`CT:609-613`, `CT:632-641`): a **user-role** message with two text parts,
  `"For context:"` and `"[model] said: <summary text>"`. Thought parts of the summary are dropped
  (`CT:636-638`). Role order stays system/user/assistant/tool, so no template role problem.
- Rolling: on later compactions the previous summary is prepended as seed (`CMP:279-294`) and the
  new summary supersedes it. Only one summary is ever visible.
- **The summariser never sees tool calls or tool results.** `_format_events_for_prompt`
  (`SP/google/adk/apps/llm_event_summarizer.py:73-81`) keeps only parts that have `.text`:
  the first user message, the model's thought text (thought parts have `.text`) and any visible
  model text. function_call args (commands, edits) and function_response payloads (file contents,
  test output, diffs) are omitted. EMPIRICAL: the summariser prompt contained `THOUGHT#` and
  `Workspace Layout` but neither the 4000-char command outputs nor the commands. The second
  summariser prompt no longer contained the workspace layout (only seed summary + thoughts).
  Consequence: after compaction the model knows only what the summary says plus the last 3 steps.
  Facts that were only in tool output (file contents, exact edits made) are gone unless the model
  restated them in its own thoughts/text.

### 1.3 Which model / prompt, extra latency, thinking
- Summariser = `LlmEventSummarizer(llm=agent.canonical_model)` (`CMP:223-236`): the same Gemma
  LiteLlm object. Prompt = fixed ADK default (`llm_event_summarizer.py:49-55`): "The following is
  a conversation history between a user and an AI agent. Please summarize the conversation,
  focusing on key information and decisions made, as well as any unresolved questions or tasks.
  The summary should be concise ... {conversation_history}". Not configurable from a bundle.
- It is **one extra, blocking LLM call per compaction** (`llm_event_summarizer.py:102-114`,
  awaited inside the request processor). Not counted in `max_turns` (no event is yielded, the
  compaction event has author 'user'), not covered by `ModelRetryPlugin` (direct model call).
  An exception there propagates and aborts the task (fallback diff still taken, see 2).
- The request has **no GenerateContentConfig** (`llm_event_summarizer.py:102-105`): no
  temperature, no top_p, no max_completion_tokens, no system prompt, no tools. But thinking IS
  inherited, because `apply_thinking_config_to_model` bakes it into the cloned model object's
  `_additional_args` (`SP/adk_submission/resolvers/generation.py:359-466`, used at
  `SP/adk_submission/builders/llm.py:75`; merged into every call at `LL:2250`).
  EMPIRICAL summariser request body: `{"model": ..., "chat_template_kwargs":
  {"enable_thinking": true}, "thinking_token_budget": 4096}` and nothing else. Agent request body:
  `{"temperature": 0.2, "top_p": 0.95, "max_completion_tokens": 8192, "chat_template_kwargs":
  {"enable_thinking": true}, "thinking_token_budget": 4096}`.
  So the summary call may think for up to 4096 tokens, runs at the server's default sampling and
  has no output cap. At ~30-35 tok/s (public traces) that is roughly 20-60 s typical, 2+ min worst.
- Compaction rewrites the history right after the system prompt, so vLLM's prefix cache is only
  valid for system prompt + tool schemas on the next call.
- EMPIRICAL cadence with ~1.4k tokens added per step from a 4.4k baseline: compaction before LLM
  call 9, then again every 5 steps (prompt drops ~15.6k -> ~8.9k each time). A public note in
  `research/` reports the same for real runs ("compaction resets the prompt from about 15k to
  about 6k tokens twice per run").
- Finishing while above the threshold costs a wasted summary call: EMPIRICAL (`trailsubmit`)
  `submit_patch` emitted on a call with a 14478-token prompt -> summary call -> final "Done" call.

---------------------------------------------------------------------------------------------------

## 2. Request exceeding the context window

- Path: vLLM 400 -> `openai.BadRequestError` -> `litellm.ContextWindowExceededError` raised from
  `LiteLlm.generate_content_async` -> `_run_and_handle_error`
  (`SP/google/adk/flows/llm_flows/base_llm_flow.py:398-418`) asks plugins.
- `ModelRetryPlugin._is_retryable_error` (`SP/adk_eval_core/plugins/retry_plugin.py:54-117`):
  status 400 is not in (429, 500, 502, 503, 504), the type name matches none of the retryable
  names, the text has no retryable phrase -> returns None (`:127-131`) -> ADK re-raises. No retry.
  (Retry for real transient errors: 5 attempts, 3 s initial, x2, max 60 s; those sleeps consume
  the task's time budget.)
- `ToolErrorPlugin` (`AR:244-281`) only handles tool exceptions and unknown tool names (turned
  into `{"status":"error","error_type":...,"error":...}` tool results); it is not involved.
- The exception leaves `runner.run_async`, is caught by `except Exception` (`AR:1039-1043`):
  `agent_error = 'Sandbox execution error: ...'`. **The task's agent loop is aborted at once.**
- Then the fallback always runs when no patch was submitted (`AR:1054-1097`): `git add -N .` and
  `git diff --binary _swegemma_baseline`, protected test files stripped, result becomes the patch.
  `evaluate.py:324` only fails the task early when `agent_error and not agent_patch`; a non-empty
  fallback diff **is verified and scored**.
- EMPIRICAL (`overflow`): 400 on the 5th request -> exactly 5 requests (no retry), agent_error =
  "Sandbox execution error: litellm.ContextWindowExceededError ...", patch = the edit made earlier.
- When can it happen: prompt must exceed 32768 - 8192 = 24576 tokens while the previous call was
  under 14336 (otherwise compaction fires first), i.e. one step adding more than ~10k tokens, or
  three huge retained pairs right after a compaction. Possible ingredients: assistant output up to
  8192 tokens (thoughts are re-sent), a failing `run_command` returning stderr + stdout + stderr
  again (up to 15000 chars, `SP/swegemma/tools/execution.py:54-67`), `read_file` up to 10000 chars
  (`SP/swegemma/tools/workspace.py:151-163`), several parallel tool calls in one step.

---------------------------------------------------------------------------------------------------

## 3. thinking_budget / include_thoughts / max_output_tokens

- `max_output_tokens` -> `max_completion_tokens` (`LL:1950-1965`). On vLLM that caps everything
  generated in the call: reasoning + visible text + tool-call JSON. **Thinking tokens are inside
  the 8192.** `temperature`, `top_p` pass through unchanged.
- `thinking_budget > 0` -> `extra_body.chat_template_kwargs.enable_thinking = true` and
  `extra_body.thinking_token_budget = 4096` (`generation.py:437-446`); `thinking_budget: 0` ->
  `enable_thinking: false`. Stored on the model object, so it applies to every call made through
  that model, the summariser included.
- `include_thoughts: true`: reasoning returned by vLLM becomes `Part(thought=True)` in the session
  (`LL:1663-1665`, `LL:1714-1719`) and is **re-sent on every later call** as `reasoning_content`
  on each assistant message (`LL:922-940`), mirrored into `reasoning` for vLLM
  (`generation.py:65-77`). EMPIRICAL: every assistant history message carried its
  `reasoning_content`. Per the harness README the Gemma-4 template renders these as
  `<|channel>thought...<channel|>` in the tool-call context, so each step's thinking keeps costing
  prompt tokens until compacted. `include_thoughts: false` keeps thinking on for the current call
  but strips thought parts from responses and history (`generation.py:275`, `:325`), which also
  removes them from the summariser's input.
- Calls are non-streaming (RunConfig default `StreamingMode.NONE`; `base_llm_flow.py:1292-1296`,
  `LL:2466-2468`). finish_reason `length` -> `MAX_TOKENS` (`LL:1671-1681`), which selects the
  harness "token limit" nudge texts (`AR:974-995`).
- Tool results use role `tool` (the `tool_responses` branch needs "gemma4" in the model string;
  ours is "gemma-4-..."; `LL:814`).

---------------------------------------------------------------------------------------------------

## 4. System prompt, templating, context cache

- The instruction is rebuilt and attached as the system message **on every LLM call**
  (`SP/google/adk/flows/llm_flows/instructions.py:105-111`, `LL:1913-1920`). It is not a session
  event, so **it is never compacted or summarised**. It is absent only from the summariser call.
- State templating runs on every call (`instructions.py:54-58`). Session state holds
  `problem_description` always and `hints` only when the task has non-empty hints
  (`AR:676-681`). Regex `{+[^{}]*}+` (`SP/google/adk/utils/instructions_utils.py:124`):
  - `{problem_description}` -> replaced by the problem statement, every call.
  - `{hints?}` -> hints or empty string. `{hints}` without `?` raises when a task has no hints.
  - `{name}` where name is a valid identifier (or `app:`/`user:`/`temp:` + identifier) and not in
    state -> **`KeyError('Context variable not found: `name`.')`** (`instructions_utils.py:122`).
    It is raised in the pre-processing step of the first LLM call, outside model-error handling.
    EMPIRICAL (`{foo_bar}` appended to system.md): 0 requests sent, agent_error = "Sandbox
    execution error: 'Context variable not found: `foo_bar`.'", empty patch. Every task would fail.
  - Non-identifiers are left untouched (`instructions_utils.py:107-108`): `{}`, `{"a": 1}`,
    `{a b}`, `{x.y}` (except the `artifact.` prefix, which raises ValueError because there is no
    artifact service). `{{name}}` is NOT an escape: the regex strips all braces and still looks
    up `name`.
  `val/validate_bundle.py` already runs `inject_session_state` on the instruction (lines 256-293).
- `ContextCacheConfig`: the processor only sets `llm_request.cache_config`
  (`SP/google/adk/flows/llm_flows/context_cache_processor.py:63`). Only `google_llm.py` /
  `gemini_context_cache_manager.py` read it; `lite_llm.py` never does. **No effect with LiteLlm.**
  The only caching is vLLM's own automatic prefix cache (append-only history keeps it warm;
  compaction and any per-call change near the top of the prompt break it).

---------------------------------------------------------------------------------------------------

## 5. Termination and accounting

### 5.1 What ends a `run_async` turn
- ADK loops one LLM call per step until the last event `is_final_response()`
  (`base_llm_flow.py:862-875`; `SP/google/adk/events/event.py:83-98`): a model event with **no
  function call** (text and/or thoughts only). A response with no content at all yields no event
  and also ends the turn (`base_llm_flow.py:1020-1028`).
- Each `run_async` gets `RunConfig(max_llm_calls=remaining_turns)` (`AR:789-801`); exceeding it
  raises `LlmCallsLimitExceededError`, caught at `AR:1026-1038` (fallback diff still taken).
  `max_turns: 80` counts model events (`SP/swegemma/context.py:277-299`).

### 5.2 Harness outer loop after each turn (`AR:788-1024`), in this order
1. `patch_submitted` -> stop, success path (`AR:920-922`).
2. time exceeded -> stop (`AR:924-930`).
3. `tool_calls_used >= max_tool_calls` -> stop with "Agent exceeded tool call budget"
   (`AR:932-945`). No nudge is sent once the budget is fully used, even if exactly 28 were used.
4. turn budget -> stop (`AR:947-957`).
5. Nudges (`AR:962-1024`): `consecutive_nudges` resets to 0 only if the turn contained a tool
   call made while budget remained (`AR:832-839`). If already 3 -> stop. Otherwise send a new
   user message and start another invocation. Texts: generic "Please continue your work using the
   available tools, or call submit_patch when you have completed and verified your changes.";
   after finish_reason length: "...reached the token limit while thinking ... keep reasoning
   under a few sentences and emit your next tool call immediately, or call submit_patch...";
   when the visible text contains `<|tool_call>`: "...token limit before the tool call finished
   closing ... split the change into smaller incremental edits."
   So **4 consecutive text-only turns end the session** (3 nudges). EMPIRICAL (`empty`): edit,
   then empty replies -> 3 nudge requests -> session ends, agent_error None, fallback diff scored.

### 5.3 Tool-call budget
- Counted tools: run_command, read_file, edit_file, write_file and the graph tools
  (`@budget_gated`, `SP/swegemma/tools/base.py:72-112`; `context.py:468-551`). Failed calls count.
- **`submit_patch` and `get_status` are free** (`count_tool_call=False`,
  `SP/swegemma/tools/execution.py:77`, `:116`); they still return a TimeoutExceeded error once the
  session time is over (`context.py:527-547`). Both still cost one LLM call each.
- From 10 calls remaining every counted result carries `"budget_warning": "Only N tool call(s)
  remaining (U/28 used). Finalize your edits and call submit_patch soon."` (`base.py:47-69`, only
  when max >= 20). EMPIRICAL: first appears on the 18th counted call ("Only 10 ... (18/28 used)").
- When exhausted, the model sees as the tool result (the tool is not executed):
  `{"status": "error", "error_type": "BudgetExceeded", "error_message": "Tool call budget
  exhausted (28 calls)"}`. **The loop does not end there.** ADK keeps calling the model; every
  further counted call returns the same error. It ends only when the model emits a text-only reply
  (then rule 3 stops without nudge), calls `submit_patch` and then replies with text, or hits the
  turn/time limit. EMPIRICAL (`budget`): 33 requests; after exhaustion get_status and
  submit_patch still worked; final agent_error "Agent exceeded tool call budget (28 calls)";
  fallback diff extracted.

### 5.4 Time limit
- `asyncio.timeout(max_time_minutes*60)` wraps the whole loop (`AR:718-728`, `:783`), started
  after container setup (`AR:780`). An in-flight LLM call is cancelled. `run_command` is capped to
  `min(240, max(5, remaining))` seconds (`execution.py:31-45`). Tools are plain sync functions
  executed on the event loop (thread pool is off by default, `run_config.py:261-266`), so the
  timeout cannot fire during a tool call; it fires at the next await (overrun bounded by the
  command cap above, a few seconds).
- `TimeoutError` is caught (`AR:1026-1031`), then the **fallback diff is still extracted and
  scored** (`AR:1054-1097`). EMPIRICAL (`slow`, 3 s limit, 8 s model delay): agent_error "Agent
  exceeded session timeout (0.05 min)", patch = the earlier edit.
- So every on-disk edit counts at any abnormal end (timeout, overflow, tool budget, turn budget,
  nudge exhaustion, crash), **provided submit_patch was never called**.

### 5.5 submit_patch semantics and the cheapest ending
- `submit_patch` snapshots `git diff` at that instant into `ctx.submitted_patch` and sets
  `patch_submitted` (`execution.py:86-113`). Afterwards the final patch is always the last
  snapshot; the working-tree fallback is skipped (`AR:1048`, `:1054`).
  EMPIRICAL (`lateedit`): submit_patch, then edit_file, then "Done" -> **empty patch**. Edits made
  after the last submit_patch are lost.
- After the submit_patch result ADK makes one more LLM call. On a model event that is final, has
  visible text and no tool call, with `patch_submitted`, the harness breaks immediately
  (`AR:841-864`) and stops (`AR:920-922`). A thought-only final also ends the session via rule 1
  (EMPIRICAL `thoughtend`: 3 requests total), but lets the generator run on to the post-invocation
  compaction check.
- Cheapest clean ending = 2 LLM calls: one that emits `submit_patch`, one short text-only reply.
  Not calling submit_patch costs 4 text-only LLM calls (3 nudges) before the fallback diff.
- EMPIRICAL (`parallel`): `edit_file` + `submit_patch` in one assistant message both ran, edit
  first, patch captured (saves one LLM call). Parallel calls run as asyncio tasks created in call
  order with sync tool bodies, so the order held, but whether Gemma emits two calls in one
  message reliably is untested; do not build the prompt around it.

---------------------------------------------------------------------------------------------------

## Design implications for the prompt/bundle

1. Never put `{identifier}` in system.md except `{problem_description}` and `{hints?}`. Any other
   one zeroes the whole run. Re-run `validate_bundle.py` after every prompt edit.
2. The task statement disappears at the first compaction (typically after 5-10 steps). Putting
   `{problem_description}` (and `{hints?}`) in the system prompt keeps it visible on every call,
   costs its length once more per call but stays in the cached prefix. Public bundles using it:
   `bliver_022`, `evgen_v24_p18`; `budget_fit_v5` does not.
3. Tell the model what a compacted history looks like: a user message "For context: [model] said:
   ..." is a lossy summary of its own earlier work; file contents and its edits are no longer
   visible; `git diff` (one call) shows the current edits; do not redo or revert them.
4. The summary is built only from the task text and the model's own thoughts/text. Asking for a
   one-line note of root cause/file/edit in the reasoning before each edit is what survives.
5. Stay under ~14k prompt tokens when possible: short thoughts, small outputs (`| head`,
   `| tail`, `grep -n`, read_file line ranges, `pytest -x -q ... | tail -n 30`). Each compaction
   costs an unbounded thinking-enabled LLM call plus loss of context. Never produce huge outputs
   (failing commands return stderr twice plus stdout).
6. Edit early; an on-disk edit is scored even on timeout/overflow/crash as long as submit_patch
   was not called before later edits.
7. Call submit_patch once, as the last tool call after the final edit; if any edit follows, call
   it again. Then answer with one short visible sentence and no tool call.
8. After a `BudgetExceeded` result, or at `budget_warning` with few calls left: stop exploring,
   call submit_patch (free), then the one-line reply. Do not spend calls on get_status (free in
   budget but a full LLM call).
9. Never end a turn with text only before submit_patch: each such turn wastes an LLM call and
   four in a row end the session.
10. Keep thinking_budget well below max_output_tokens (thinking is inside the 8192 cap) so a
    tool call always fits; a truncated call yields a nudge and a wasted call.
