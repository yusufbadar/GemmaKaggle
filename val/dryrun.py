#!/usr/bin/env python
"""End-to-end dry run of a submission bundle through the REAL swegemma agent loop
(`run_agent_sandbox`) using a subprocess sandbox with a toy git repo and a scripted
mock OpenAI-compatible server standing in for vLLM.

Usage: dryrun.py <submission_dir> [--mode happy|silent|noedit]
Prints the requests the harness would send to vLLM and the extracted patch.
"""
from __future__ import annotations

import asyncio
import json
import sys
import tempfile
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import yaml

MODE = "happy"
REQUESTS: list[dict] = []
COUNTERS: dict[str, int] = {}
KNOWN = {
    "run_command", "read_file", "edit_file", "write_file", "get_status", "submit_patch",
    "get_code_neighbors", "search_similar_code", "get_code_subgraph",
}


def tool_call(name: str, args: dict, idx: int) -> dict:
    return {
        "role": "assistant",
        "content": None,
        "tool_calls": [
            {"id": f"call_{idx}", "type": "function", "function": {"name": name, "arguments": json.dumps(args)}}
        ],
    }


def decide(body: dict) -> tuple[dict, str]:
    tools = [t.get("function", {}).get("name") for t in body.get("tools") or []]
    msgs = body.get("messages") or []
    sys_txt = next((m.get("content") for m in msgs if m.get("role") == "system"), "") or ""
    if isinstance(sys_txt, list):
        sys_txt = json.dumps(sys_txt)
    key = f"{len(sys_txt)}:{','.join(sorted(t for t in tools if t))}"
    n = COUNTERS.get(key, 0)
    COUNTERS[key] = n + 1
    extra = [t for t in tools if t and t not in KNOWN]

    if MODE == "silent":
        return {"role": "assistant", "content": "I think the bug is in pkg/calc.py."}, "stop"

    if "submit_patch" in tools:
        script: list[tuple[str, dict]] = [("run_command", {"command": "ls -la && git status --short"})]
        if "get_status" in tools:
            script.append(("get_status", {}))
        if "read_file" in tools:
            script.append(("read_file", {"filepath": "pkg/calc.py"}))
        else:
            script.append(("run_command", {"command": "cat pkg/calc.py"}))
        for name in extra[:2]:
            script.append((name, {"request": "Locate the bug in add()"}))
        if MODE != "noedit":
            if "edit_file" in tools:
                script.append(("edit_file", {"filepath": "pkg/calc.py", "old_string": "return a - b", "new_string": "return a + b"}))
            else:
                script.append(("run_command", {"command": "sed -i.bak 's/a - b/a + b/' pkg/calc.py && rm -f pkg/calc.py.bak"}))
            script.append(("run_command", {"command": "python3 -c \"from pkg.calc import add; assert add(1, 2) == 3; print('ok')\" && git diff"}))
            script.append(("submit_patch", {}))
        if n < len(script):
            name, args = script[n]
            return tool_call(name, args, n), "tool_calls"
        return {"role": "assistant", "content": "Done"}, "stop"

    # sub-agent / helper without submit_patch
    if n == 0 and "read_file" in tools:
        return tool_call("read_file", {"filepath": "pkg/calc.py"}, n), "tool_calls"
    return {"role": "assistant", "content": "Root cause: pkg/calc.py add() subtracts instead of adding. Fix: return a + b."}, "stop"


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *a):  # noqa: D401
        return

    def do_GET(self):  # noqa: N802
        payload = json.dumps({"object": "list", "data": [{"id": "mock", "object": "model"}]}).encode()
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(payload)))
        self.end_headers()
        self.wfile.write(payload)

    def do_POST(self):  # noqa: N802
        n = int(self.headers.get("Content-Length", "0"))
        body = json.loads(self.rfile.read(n) or b"{}")
        REQUESTS.append(body)
        msg, finish = decide(body)
        resp = {
            "id": f"chatcmpl-{len(REQUESTS)}",
            "object": "chat.completion",
            "created": 0,
            "model": body.get("model", "mock"),
            "choices": [{"index": 0, "message": msg, "finish_reason": finish}],
            "usage": {"prompt_tokens": 100, "completion_tokens": 20, "total_tokens": 120},
        }
        if body.get("stream"):
            delta = dict(msg)
            if delta.get("tool_calls"):
                delta["tool_calls"] = [dict(tc, index=i) for i, tc in enumerate(delta["tool_calls"])]
            chunk = {
                "id": resp["id"], "object": "chat.completion.chunk", "created": 0, "model": resp["model"],
                "choices": [{"index": 0, "delta": delta, "finish_reason": finish}],
            }
            data = f"data: {json.dumps(chunk)}\n\ndata: [DONE]\n\n".encode()
            self.send_response(200)
            self.send_header("Content-Type", "text/event-stream")
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)
            return
        payload = json.dumps(resp).encode()
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(payload)))
        self.end_headers()
        self.wfile.write(payload)


def main() -> int:
    global MODE
    args = sys.argv[1:]
    if "--mode" in args:
        i = args.index("--mode")
        MODE = args[i + 1]
        del args[i : i + 2]
    sub = Path(args[0]).resolve()

    server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    port = server.server_address[1]
    threading.Thread(target=server.serve_forever, daemon=True).start()
    api_base = f"http://127.0.0.1:{port}/v1"

    import litellm
    from adk_submission import ModelRegistry, discover_adapters
    from adk_submission.discovery import discover_declared_models
    from adk_submission.resolvers.generation import install_litellm_reasoning_patch
    from google.adk.agents.context_cache_config import ContextCacheConfig
    from google.adk.apps._configs import EventsCompactionConfig
    from google.adk.models.lite_llm import LiteLlm
    from swegemma.config import ALLOWED_ADAPTER_EXTENSIONS, EvalConfig, build_submission_limits
    from swegemma.harness import agent_runner as ar
    from swegemma.models import load_tasks
    from swegemma.sandbox.subprocess import SubprocessManager

    litellm.drop_params = True
    install_litellm_reasoning_patch()

    model = next(iter(discover_declared_models(sub)))
    adapters = discover_adapters(str(sub), adapter_extensions=ALLOWED_ADAPTER_EXTENSIONS)
    registry = ModelRegistry()
    registry.register(model, LiteLlm(model=f"openai/{model}", api_base=api_base, api_key="EMPTY"))
    for name in (getattr(adapters, "adapters", None) or {}):
        registry.register(name, LiteLlm(model=f"openai/{name}", api_base=api_base, api_key="EMPTY"))
        registry.register(f"adapter:{name}", LiteLlm(model=f"openai/{name}", api_base=api_base, api_key="EMPTY"))

    ecf = next((sub / n for n in ("eval_config.yaml", "eval_config.yml") if (sub / n).is_file()), None)
    raw = (yaml.safe_load(ecf.read_text(encoding="utf-8")) or {}) if ecf else {}
    sec = raw.get("evaluation", raw)
    tr = sec.get("max_turns", sec.get("max_llm_calls"))
    limits, gen = build_submission_limits()
    cfg = EvalConfig(
        tasks_path=Path(__file__).resolve().parents[1] / "comp" / "tasks.jsonl",
        snapshots_dir=Path("/nonexistent"),
        results_dir=Path(tempfile.mkdtemp(prefix="dryres_")),
        submission_dir=sub,
        models=registry,
        sandbox="subprocess",
        timeout_seconds=int(sec.get("timeout_seconds", 300)),
        max_time_minutes=float(sec.get("max_time_minutes", 60.0)),
        max_tool_calls=int(sec.get("max_tool_calls", 100)),
        max_turns=int(tr) if tr is not None else None,
        limits=limits,
        generation_constraints=gen,
        adapter_manifest=adapters,
        context_cache_config=ContextCacheConfig(min_tokens=2048, ttl_seconds=1800, cache_intervals=10),
        events_compaction_config=EventsCompactionConfig(
            compaction_interval=15, overlap_size=2, token_threshold=14336, event_retention_size=5
        ),
        graph_dir="/nonexistent/graphs",
        embeddings_dir="/nonexistent/embeddings",
        display_mode="quiet",
    )

    # Replace only the heavyweight container bootstrap with a toy repo.
    def fake_extract(docker, sandbox_id, snapshot_path, **kw):
        res = docker.exec(
            sandbox_id,
            "cd /workspace && git init -q . && git config user.email a@b.c && git config user.name x "
            "&& mkdir -p pkg tests && printf 'def add(a, b):\\n    return a - b\\n' > pkg/calc.py "
            "&& touch pkg/__init__.py && printf 'from pkg.calc import add\\n\\n\\ndef test_add():\\n    assert add(1, 2) == 3\\n' > tests/test_calc.py",
        )
        assert res.exit_code == 0, res.stderr

    ar.setup_container_wheels = lambda *a, **k: None
    ar.extract_snapshot = fake_extract
    ar.install_editable_package = lambda *a, **k: None
    ar.install_test_dependencies = lambda *a, **k: None
    ar.setup_workspace_test_config = lambda *a, **k: None

    task = load_tasks(cfg.tasks_path)[0]
    mgr = SubprocessManager(timeout_seconds=cfg.harness.command_timeout_seconds or 300)

    async def go():
        return await ar.run_agent_sandbox(mgr, cfg, task, Path("/nonexistent/snap.tgz"))

    patch, err, trace = asyncio.run(go())
    server.shutdown()

    print(f"=== mode={MODE} requests={len(REQUESTS)} agent_error={err!r}")
    for i, r in enumerate(REQUESTS):
        tools = [t.get("function", {}).get("name") for t in r.get("tools") or []]
        msgs = r.get("messages") or []
        other = {k: v for k, v in r.items() if k not in ("messages", "tools")}
        roles = "".join((m.get("role") or "?")[0] for m in msgs)
        print(f"[{i}] params={json.dumps(other, default=str)[:600]}")
        print(f"     tools={tools} roles={roles}")
        if i == 0:
            for m in msgs:
                c = m.get("content")
                c = c if isinstance(c, str) else json.dumps(c)
                print(f"     --- {m.get('role')} ({len(c)} chars) ---")
                print("     " + c[:700].replace("\n", "\n     "))
                if len(c) > 1400:
                    print("     [...]")
                    print("     " + c[-700:].replace("\n", "\n     "))
            if r.get("tools"):
                print("     first tool schema:", json.dumps(r["tools"][0])[:700])
    last = REQUESTS[-1] if REQUESTS else {}
    print("=== last request tail messages:")
    for m in (last.get("messages") or [])[-4:]:
        print("    ", json.dumps(m, default=str)[:500])
    print("=== PATCH ===")
    print(patch)
    ok = (MODE != "happy") or ("return a + b" in (patch or ""))
    print("DRYRUN:", "PASS" if ok and (MODE != "happy" or not err) else "FAIL")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
