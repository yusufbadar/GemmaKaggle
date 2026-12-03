#!/usr/bin/env python
"""Build a private Kaggle notebook that runs the official harness with the real
31B model on a few training tasks for one or more bundles (sequentially).

Usage: make_smoke_nb.py <out_dir> <slug> <guard_minutes> <bundle_name>=<bundle_dir> [...]
"""
from __future__ import annotations

import json
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
KAGGLE_USER = os.environ["KAGGLE_USERNAME"]
STARTER = ROOT / "kernels/ryanholbrook_getting-started-gemma-4-developer-agent/getting-started-gemma-4-developer-agent.ipynb"

TASK_IDS = [
    "rich_3894", "fastapi_14616", "rich_4076", "fastapi_9753", "rich_3777",
    "fastapi_15280", "rich_3930", "fastapi_5624", "rich_3468", "fastapi_14479",
    "rich_3521", "fastapi_14873",
]


def code(src: str) -> dict:
    return {"cell_type": "code", "execution_count": None, "metadata": {}, "outputs": [], "source": src}


def main() -> None:
    out_dir = Path(sys.argv[1])
    slug = sys.argv[2]
    guard_minutes = float(sys.argv[3])
    bundles: dict[str, dict[str, str]] = {}
    for spec in sys.argv[4:]:
        name, d = spec.split("=", 1)
        dp = Path(d)
        bundles[name] = {
            str(p.relative_to(dp)): p.read_text(encoding="utf-8") for p in sorted(dp.rglob("*")) if p.is_file()
        }
        assert "agent.yaml" in bundles[name], f"no agent.yaml in {d}"

    starter = json.loads(STARTER.read_text())
    cells = starter["cells"]
    install_src = "".join(cells[2]["source"])
    vllm_src = "".join(cells[8]["source"])
    assert "Wheelhouse installation complete" in install_src
    assert "VllmServer(vllm_cfg" in vllm_src

    setup_src = f'''
import re, json, time
from swegemma.models import load_tasks

T_KERNEL_START = time.time()
DATA_DIR = Path('/kaggle/input/competitions/gemma-4-developer-agent')
WORKING_DIR = Path('/kaggle/working')
WORKING_DIR.mkdir(parents=True, exist_ok=True)
GRAPH_DIR = str(DATA_DIR / 'graphs')
EMBEDDINGS_DIR = str(DATA_DIR / 'embeddings')

BUNDLES = json.loads({json.dumps(json.dumps(bundles))})
AGENTS = {{}}
for name, files in BUNDLES.items():
    root = WORKING_DIR / 'bundles' / name
    for rel, text in files.items():
        p = root / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(text, encoding='utf-8')
    AGENTS[name] = root
    print('bundle', name, sorted(files))
AGENT_DIR = next(iter(AGENTS.values()))

TASKS_PATH = DATA_DIR / 'tasks.jsonl'
tasks = load_tasks(TASKS_PATH)
TASK_IDS = {json.dumps(TASK_IDS)}
GUARD_SECONDS = {guard_minutes} * 60
print('tasks loaded:', len(tasks), '| selected:', TASK_IDS)
'''

    eval_src = '''
import asyncio, concurrent.futures, glob, collections
import pandas as pd, yaml
from google.adk.agents.context_cache_config import ContextCacheConfig
from google.adk.apps._configs import EventsCompactionConfig
from swegemma.config import EvalConfig, build_submission_limits
from swegemma.evaluate import Evaluator

print('vLLM ready after', round(time.time() - T_KERNEL_START), 's since setup cell')


def run_sync(fn, **kwargs):
    with concurrent.futures.ThreadPoolExecutor(max_workers=1) as pool:
        return pool.submit(lambda: asyncio.run(fn(**kwargs))).result()


limits, gen_constraints = build_submission_limits()
by_id = {t.instance_id: t for t in tasks}
SEL = [by_id[i] for i in TASK_IDS if i in by_id]
T_EVAL = time.time()
ROWS = []
for name, folder in AGENTS.items():
    raw = yaml.safe_load((folder / 'eval_config.yaml').read_text(encoding='utf-8')) or {}
    sec = raw.get('evaluation', raw)
    tr = sec.get('max_turns', sec.get('max_llm_calls'))
    cfg = EvalConfig(
        tasks_path=TASKS_PATH,
        snapshots_dir=DATA_DIR / 'snapshots',
        results_dir=WORKING_DIR / f'results_{name}',
        submission_dir=folder,
        models=models,
        sandbox='subprocess',
        timeout_seconds=int(sec.get('timeout_seconds', 300)),
        verification_timeout_seconds=300,
        max_time_minutes=float(sec.get('max_time_minutes', 60.0)),
        max_tool_calls=int(sec.get('max_tool_calls', 100)),
        max_turns=int(tr) if tr is not None else None,
        limits=limits,
        generation_constraints=gen_constraints,
        adapter_manifest=adapters,
        context_cache_config=ContextCacheConfig(min_tokens=2048, ttl_seconds=1800, cache_intervals=10),
        events_compaction_config=EventsCompactionConfig(
            compaction_interval=15, overlap_size=2, token_threshold=14336, event_retention_size=5
        ),
        graph_dir=GRAPH_DIR,
        embeddings_dir=EMBEDDINGS_DIR,
        wheels_dir=DATA_DIR / 'wheels',
        verbose=False,
    )
    print('ARM', name, '| budget', cfg.budget, flush=True)
    ev = Evaluator(cfg)
    for idx, task in enumerate(SEL, 1):
        if time.time() - T_EVAL > GUARD_SECONDS:
            print('guard reached, stopping before', task.instance_id, flush=True)
            break
        t0 = time.time()
        try:
            r = run_sync(ev.evaluate_task, task=task, task_index=idx, total_tasks=len(SEL))
            patch = (r.agent_patch or '').strip()
            row = dict(agent=name, task=task.instance_id, resolved=r.resolved, patch_chars=len(patch),
                       tool_calls=r.tool_calls, exit_code=r.test_exit_code,
                       agent_seconds=round(r.duration_seconds, 1), wall_seconds=round(time.time() - t0, 1),
                       error=(getattr(r, 'error', None) or '')[:300])
        except Exception as e:
            row = dict(agent=name, task=task.instance_id, resolved=None, patch_chars=None, tool_calls=None,
                       exit_code=None, agent_seconds=None, wall_seconds=round(time.time() - t0, 1),
                       error=f'{type(e).__name__}: {str(e)[:300]}')
        ROWS.append(row)
        print(row, flush=True)
        pd.DataFrame(ROWS).to_csv(WORKING_DIR / 'smoke_summary.csv', index=False)

df = pd.DataFrame(ROWS)
df.to_csv(WORKING_DIR / 'smoke_summary.csv', index=False)
print(df.to_string())
for a in AGENTS:
    s = df[df.agent == a]
    if len(s):
        print('SUMMARY', a, '| tasks', len(s), '| resolved', int(s.resolved.fillna(False).astype(bool).sum()),
              '| empty patch', int((s.patch_chars.fillna(0) == 0).sum()),
              '| mean agent s', round(s.agent_seconds.dropna().mean(), 1),
              '| mean wall s', round(s.wall_seconds.mean(), 1),
              '| mean tool calls', round(s.tool_calls.dropna().mean(), 1))
'''

    readout_src = '''
for name in AGENTS:
    base = WORKING_DIR / f'results_{name}'
    print('\\n' + '=' * 90 + f'\\nAGENT {name}\\n' + '=' * 90)
    for tr in sorted(glob.glob(str(base / 'traces' / '*.json'))):
        txt = open(tr, errors='ignore').read()
        names = collections.Counter(re.findall(r'"name"\\s*:\\s*"(run_command|read_file|edit_file|write_file|get_status|submit_patch|get_code_neighbors|search_similar_code|get_code_subgraph)"', txt))
        errs = collections.Counter(re.findall(r'error_type\\\\?"\\s*:\\s*\\\\?"([A-Za-z_]+)', txt))
        print(f'--- {tr.split("/")[-1]}  tool calls: {dict(names)}  errors: {dict(errs)}')
    for lg in sorted(glob.glob(str(base / 'logs' / '*.log'))):
        lines = open(lg, errors='ignore').read().splitlines()
        print(f'\\n--- transcript tail {lg.split("/")[-1]} ({len(lines)} lines)')
        print('\\n'.join(l[:200] for l in lines[-30:]))

try:
    server_instance.stop()
except Exception as e:
    print('stop failed', e)
print('total kernel seconds', round(time.time() - T_KERNEL_START))
'''

    nb = {
        "cells": [code(install_src), code(setup_src), code(vllm_src), code(eval_src), code(readout_src)],
        "metadata": starter["metadata"],
        "nbformat": 4,
        "nbformat_minor": 4,
    }
    out_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / f"{slug}.ipynb").write_text(json.dumps(nb, indent=1))
    meta = {
        "id": f"{KAGGLE_USER}/{slug}",
        "title": slug,
        "code_file": f"{slug}.ipynb",
        "language": "python",
        "kernel_type": "notebook",
        "is_private": True,
        "enable_gpu": True,
        "enable_tpu": False,
        "enable_internet": False,
        "keywords": [],
        "dataset_sources": ["metric/gemma-4-developer-agent-wheelhouse"],
        "kernel_sources": [],
        "competition_sources": ["gemma-4-developer-agent"],
        "model_sources": ["google/gemma-4/Other/gemma-4-31b-it-qat-w4a16-ct/2"],
        "docker_image": "gcr.io/kaggle-private-byod/python@sha256:37c64f7dd9c54116ecd1bcc88817c5469b88387388fade02bfa8bf3fc647d461",
        "machine_shape": "NvidiaL4",
    }
    (out_dir / "kernel-metadata.json").write_text(json.dumps(meta, indent=1))
    print("wrote", out_dir, "bundles:", list(bundles))


if __name__ == "__main__":
    main()
