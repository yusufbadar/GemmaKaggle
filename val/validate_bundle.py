#!/usr/bin/env python
"""Local validator mirroring the Kaggle scoring harness compile path.

Usage: validate_bundle.py <submission_dir> [--zip out.zip]
Exits non-zero on any failure.
"""
from __future__ import annotations

import asyncio
import json
import os
import re
import shutil
import sys
import tempfile
import zipfile
from pathlib import Path
from types import SimpleNamespace

import yaml

ALLOWED_MODEL_NAMES = frozenset(
    {
        "gemma-4-31b-it-qat-w4a16-ct",
        "gemma-4-12b-it-qat-w4a16-ct",
        "gemma-4-e4b-it-qat-w4a16-ct",
        "gemma-4-e2b-it-qat-w4a16-ct",
    }
)
TASKS = Path(__file__).resolve().parents[1] / "comp" / "tasks.jsonl"
FAILS: list[str] = []
WARNS: list[str] = []


def ok(msg: str) -> None:
    print(f"  [ok]   {msg}")


def fail(msg: str) -> None:
    FAILS.append(msg)
    print(f"  [FAIL] {msg}")


def warn(msg: str) -> None:
    WARNS.append(msg)
    print(f"  [warn] {msg}")


def iter_agents(agent, seen=None):
    seen = seen if seen is not None else set()
    if id(agent) in seen:
        return
    seen.add(id(agent))
    yield agent
    for sa in getattr(agent, "sub_agents", None) or []:
        yield from iter_agents(sa, seen)
    for t in getattr(agent, "tools", None) or []:
        inner = getattr(t, "agent", None)
        if inner is not None:
            yield from iter_agents(inner, seen)


def check_dir(sub: Path) -> dict:
    from adk_submission import (
        ModelRegistry,
        compile_submission,
        discover_adapters,
        validate_directory,
    )
    from adk_submission.discovery import discover_declared_models
    from google.adk.models.lite_llm import LiteLlm
    from swegemma.config import (
        ALLOWED_ADAPTER_EXTENSIONS,
        ALLOWED_SUBMISSION_EXTENSIONS,
        MAX_SUBMISSION_SIZE_BYTES,
        EvalConfig,
        build_submission_limits,
    )
    from swegemma.context import SwegemmaContext
    from swegemma.harness.agent_runner import (
        _extract_declared_tools,
        _wrap_skill_toolset_tools,
        build_agent_prompt,
        resolve_swegemma_adapter,
    )
    from swegemma.models import load_tasks

    info: dict = {}
    limits, gen = build_submission_limits()

    print(f"== {sub}")
    # --- 0. filesystem hygiene
    total = 0
    for dp, dns, fns in os.walk(sub, followlinks=False):
        for n in (*dns, *fns):
            p = Path(dp) / n
            if p.is_symlink():
                fail(f"symlink: {p.relative_to(sub)}")
        for n in fns:
            p = Path(dp) / n
            total += p.stat().st_size
            if p.suffix.lower() not in ALLOWED_SUBMISSION_EXTENSIONS:
                fail(f"disallowed extension: {p.relative_to(sub)}")
            if n.startswith("."):
                fail(f"hidden file: {p.relative_to(sub)}")
            if p.suffix.lower() in {".yaml", ".yml", ".md", ".txt", ".json", ".py"}:
                raw = p.read_bytes()
                try:
                    raw.decode("utf-8")
                except UnicodeDecodeError as e:
                    fail(f"not utf-8: {p.relative_to(sub)}: {e}")
                if raw.startswith(b"\xef\xbb\xbf"):
                    fail(f"BOM in {p.relative_to(sub)}")
                if b"\r\n" in raw:
                    warn(f"CRLF line endings in {p.relative_to(sub)}")
                if b"\x00" in raw:
                    fail(f"NUL byte in {p.relative_to(sub)}")
    if total > MAX_SUBMISSION_SIZE_BYTES:
        fail(f"size {total} > 3GiB")
    ok(f"files clean, total {total} bytes")
    roots = [n for n in ("agent.yaml", "agent.yml", "root_agent.yaml", "root_agent.yml") if (sub / n).is_file()]
    if len(roots) != 1:
        fail(f"need exactly one root config, found {roots}")
    else:
        ok(f"root config: {roots[0]}")

    # --- 1. validate_directory
    try:
        validate_directory(sub, limits=limits)
        ok("validate_directory passed")
    except Exception as e:  # noqa: BLE001
        fail(f"validate_directory: {type(e).__name__}: {e}")
        return info

    # --- 2. single declared model
    models = discover_declared_models(sub)
    info["models"] = sorted(models)
    if len(models) != 1:
        fail(f"declared models != 1: {sorted(models)}")
        return info
    model = next(iter(models))
    if model not in ALLOWED_MODEL_NAMES:
        fail(f"model {model!r} not allowed")
    else:
        ok(f"single allowed model: {model}")

    # --- 3. adapters
    adapters = discover_adapters(str(sub), adapter_extensions=ALLOWED_ADAPTER_EXTENSIONS)
    adapter_map = getattr(adapters, "adapters", None) or {}
    info["adapters"] = sorted(adapter_map)
    for name, ai in adapter_map.items():
        if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._-]*", name):
            fail(f"unsafe adapter name {name!r}")
        print(f"         adapter {name}: rank={getattr(ai, 'rank', None)} path={getattr(ai, 'path', None)}")
    ok(f"adapters: {sorted(adapter_map) or 'none'}")

    # --- 4. eval_config exactly like the starter notebook / inference.py
    ecf = next((sub / n for n in ("eval_config.yaml", "eval_config.yml") if (sub / n).is_file()), None)
    raw = (yaml.safe_load(ecf.read_text(encoding="utf-8")) or {}) if ecf else {}
    if not isinstance(raw, dict):
        fail(f"eval_config is not a mapping: {type(raw)}")
        raw = {}
    sec = raw.get("evaluation", raw)
    try:
        timeout_seconds = int(sec.get("timeout_seconds", 300))
        max_tool_calls = int(sec.get("max_tool_calls", 100))
        max_time_minutes = float(sec.get("max_time_minutes", 60.0))
        tr = sec.get("max_turns", sec.get("max_llm_calls"))
        max_turns = int(tr) if tr is not None else None
    except Exception as e:  # noqa: BLE001
        fail(f"eval_config parse: {type(e).__name__}: {e}")
        return info
    info["eval"] = dict(
        timeout_seconds=timeout_seconds,
        max_tool_calls=max_tool_calls,
        max_time_minutes=max_time_minutes,
        max_turns=max_turns,
        present=bool(ecf),
        keys=sorted(sec.keys()) if isinstance(sec, dict) else None,
    )
    ok(f"eval_config: {info['eval']}")
    unknown = set(sec.keys()) - {"timeout_seconds", "max_tool_calls", "max_time_minutes", "max_turns", "max_llm_calls", "verification_timeout_seconds"}
    if unknown:
        warn(f"eval_config unknown keys (ignored by harness): {sorted(unknown)}")

    # --- 5. compile with the REAL tool registry and a LiteLlm model registry
    registry = ModelRegistry()
    registry.register(model, LiteLlm(model=f"openai/{model}", api_base="http://127.0.0.1:8000/v1", api_key="EMPTY"))
    for name in adapter_map:
        registry.register(name, LiteLlm(model=f"openai/{name}", api_base="http://127.0.0.1:8000/v1", api_key="EMPTY"))
        registry.register(f"adapter:{name}", LiteLlm(model=f"openai/{name}", api_base="http://127.0.0.1:8000/v1", api_key="EMPTY"))

    tasks = load_tasks(TASKS)
    task = tasks[0]
    cfg = EvalConfig(
        tasks_path=TASKS,
        snapshots_dir=Path("/nonexistent/snapshots"),
        results_dir=Path(tempfile.mkdtemp(prefix="valres_")),
        submission_dir=sub,
        models=registry,
        sandbox="subprocess",
        timeout_seconds=timeout_seconds,
        max_time_minutes=max_time_minutes,
        max_tool_calls=max_tool_calls,
        max_turns=max_turns,
        limits=limits,
        generation_constraints=gen,
        adapter_manifest=adapters,
        graph_dir="/nonexistent/graphs",
        embeddings_dir="/nonexistent/embeddings",
    )
    info["budget"] = repr(cfg.budget)
    info["harness"] = repr(cfg.harness)
    print(f"         budget={cfg.budget}")
    print(f"         harness={cfg.harness}")
    ctx = SwegemmaContext(
        docker_manager=None,
        container_id="fake",
        task=task,
        repo=task.repo,
        graph_dir=cfg.graph_dir,
        embeddings_dir=cfg.embeddings_dir,
        budget=cfg.budget,
        harness=cfg.harness,
    )
    tools = ctx.create_tools()
    info["available_tools"] = sorted(tools)
    try:
        agent = compile_submission(
            submission_dir=sub,
            tool_registry=tools,
            model_registry=registry,
            code_executor=None,
            script_timeout=timeout_seconds,
            limits=limits,
            generation_constraints=gen,
            adapter_manifest=adapters,
            adapter_resolver_fn=lambda base, ai: resolve_swegemma_adapter(base, ai, registry),
        )
        _wrap_skill_toolset_tools(agent)
        ok(f"compile_submission -> {type(agent).__name__}(name={agent.name!r})")
    except Exception as e:  # noqa: BLE001
        import traceback

        traceback.print_exc()
        fail(f"compile_submission: {type(e).__name__}: {e}")
        return info

    declared = _extract_declared_tools(agent)
    info["declared_tools"] = sorted(declared) if declared else None
    ok(f"declared tools: {info['declared_tools']}")
    if not declared or "submit_patch" not in declared:
        warn("submit_patch not declared anywhere (harness falls back to git diff)")

    # --- 6. per-agent details + instruction templating with the real ADK function
    from google.adk.utils.instructions_utils import inject_session_state

    state_full = {"problem_description": task.problem_statement, "hints": "some hints"}
    state_nohints = {"problem_description": task.problem_statement}
    agents = list(iter_agents(agent))
    info["agents"] = []
    for a in agents:
        d = {"name": a.name, "class": type(a).__name__}
        m = getattr(a, "model", None)
        d["model"] = getattr(m, "model", m)
        gcc = getattr(a, "generate_content_config", None)
        d["gen"] = gcc.model_dump(exclude_none=True) if gcc is not None else None
        pl = getattr(a, "planner", None)
        d["planner"] = repr(pl)[:300] if pl is not None else None
        tc = getattr(pl, "thinking_config", None)
        if tc is not None:
            d["planner_thinking"] = tc.model_dump(exclude_none=True)
        d["tools"] = [getattr(t, "name", getattr(t, "__name__", type(t).__name__)) for t in (getattr(a, "tools", None) or [])]
        d["include_contents"] = getattr(a, "include_contents", None)
        d["output_key"] = getattr(a, "output_key", None)
        for attr in ("instruction", "global_instruction"):
            ins = getattr(a, attr, None)
            if isinstance(ins, str) and ins:
                d[f"{attr}_chars"] = len(ins)
                for label, st in (("with-hints", state_full), ("no-hints", state_nohints)):
                    fake = SimpleNamespace(
                        _invocation_context=SimpleNamespace(
                            session=SimpleNamespace(state=st, app_name="a", user_id="u", id="s"),
                            artifact_service=None,
                        )
                    )
                    try:
                        out = asyncio.run(inject_session_state(ins, fake))
                        if out != ins:
                            print(f"         {a.name}.{attr} [{label}] templating changed text ({len(ins)} -> {len(out)} chars)")
                    except Exception as e:  # noqa: BLE001
                        fail(f"{a.name}.{attr} templating [{label}]: {type(e).__name__}: {e}")
                braces = sorted(set(re.findall(r"{+[^{}]*}+", ins)))
                if braces:
                    d[f"{attr}_braces"] = braces[:40]
        info["agents"].append(d)
        print("         agent:", json.dumps(d, default=str)[:1500])
    ok(f"{len(agents)} agent(s) inspected, instruction templating safe")

    # --- 7. the harness prompt builds
    try:
        prompt = build_agent_prompt(task=task, config=cfg, workspace_tree="./fastapi\n./tests", enable_sandbox_testing=True, declared_tools=declared)
        info["initial_prompt_chars"] = len(prompt)
        ok(f"build_agent_prompt ok ({len(prompt)} chars)")
        info["initial_prompt_sample"] = prompt
    except Exception as e:  # noqa: BLE001
        fail(f"build_agent_prompt: {type(e).__name__}: {e}")
    return info


def make_zip(sub: Path, out: Path) -> None:
    from swegemma.config import ALLOWED_SUBMISSION_EXTENSIONS, MAX_SUBMISSION_SIZE_BYTES

    if out.exists():
        out.unlink()
    files = sorted(p for p in sub.rglob("*") if p.is_file())
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as zf:
        for p in files:
            zi = zipfile.ZipInfo(str(p.relative_to(sub)).replace(os.sep, "/"), date_time=(2026, 12, 2, 0, 0, 0))
            zi.compress_type = zipfile.ZIP_DEFLATED
            zi.external_attr = 0o644 << 16
            zf.writestr(zi, p.read_bytes())
    with zipfile.ZipFile(out) as zf:
        bad = zf.testzip()
        if bad:
            fail(f"zip corrupt member {bad}")
        infos = zf.infolist()
        names = [i.filename for i in infos]
        tot = sum(i.file_size for i in infos)
        if tot > MAX_SUBMISSION_SIZE_BYTES:
            fail("zip too big")
        for i in infos:
            if not i.is_dir() and Path(i.filename).suffix.lower() not in ALLOWED_SUBMISSION_EXTENSIONS:
                fail(f"zip disallowed ext {i.filename}")
            if i.filename.startswith("/") or ".." in Path(i.filename).parts:
                fail(f"zip unsafe path {i.filename}")
        if not any(n in names for n in ("agent.yaml", "agent.yml", "root_agent.yaml", "root_agent.yml")):
            fail("no root agent config at zip root")
        print(f"  zip: {out} ({out.stat().st_size} bytes, {len(names)} entries)")
        for n in names:
            print(f"       {n}")


def main() -> int:
    args = sys.argv[1:]
    out_zip = None
    if "--zip" in args:
        i = args.index("--zip")
        out_zip = Path(args[i + 1])
        del args[i : i + 2]
    quiet_json = "--json" in args
    if quiet_json:
        args.remove("--json")
    sub = Path(args[0]).resolve()
    info = check_dir(sub)
    if out_zip and not FAILS:
        make_zip(sub, out_zip)
        # round trip: extract and validate the extracted tree again
        tmp = Path(tempfile.mkdtemp(prefix="valzip_")) / "submission"
        with zipfile.ZipFile(out_zip) as zf:
            zf.extractall(tmp)
        print("-- re-validating extracted zip")
        check_dir(tmp)
        shutil.rmtree(tmp.parent, ignore_errors=True)
    if quiet_json:
        info.pop("initial_prompt_sample", None)
        print(json.dumps(info, indent=1, default=str))
    print(f"\nRESULT: {'FAIL' if FAILS else 'PASS'}  fails={len(FAILS)} warns={len(WARNS)}")
    for f in FAILS:
        print("  FAIL:", f)
    for w in WARNS:
        print("  warn:", w)
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(main())
