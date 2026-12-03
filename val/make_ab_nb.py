#!/usr/bin/env python
"""Build a private Kaggle notebook that runs several bundles head to head on the
same tasks with the real 31B model. Arms are interleaved task by task and run
with bounded concurrency against one vLLM server, so every arm sees identical
conditions. The per-task time cap is scaled to compensate for concurrency.

Usage: make_ab_nb.py <out_dir> <slug> <guard_minutes> <concurrency> <time_scale> <tasks_csv> <name>=<bundle_dir> [...]
"""
from __future__ import annotations

import json
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
KAGGLE_USER = os.environ["KAGGLE_USERNAME"]
STARTER = ROOT / "kernels/ryanholbrook_getting-started-gemma-4-developer-agent/getting-started-gemma-4-developer-agent.ipynb"


def code(src: str) -> dict:
    return {"cell_type": "code", "execution_count": None, "metadata": {}, "outputs": [], "source": src}


def main() -> None:
    out_dir = Path(sys.argv[1])
    slug = sys.argv[2]
    guard_minutes = float(sys.argv[3])
    concurrency = int(sys.argv[4])
    time_scale = float(sys.argv[5])
    task_ids = [t for t in sys.argv[6].split(",") if t]
    bundles: dict[str, dict[str, str]] = {}
    for spec in sys.argv[7:]:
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
    # Locate inputs dynamically: mount paths differ between sessions.
    wh_old = "WHEELHOUSE_DIR = Path('/kaggle/input/datasets/metric/gemma-4-developer-agent-wheelhouse')"
    assert install_src.count(wh_old) == 1
    install_src = install_src.replace(wh_old, (
        "print('inputs mounted:')\n"
        "for _dp, _dn, _fn in os.walk('/kaggle/input'):\n"
        "    if _dp.count(os.sep) >= 6:\n"
        "        _dn[:] = []\n"
        "        continue\n"
        "    print('  ', _dp, '|', len(_fn), 'files')\n"
        "_hits = glob.glob('/kaggle/input/**/adk_submission*.whl', recursive=True)\n"
        "assert _hits, 'harness wheelhouse not mounted under /kaggle/input'\n"
        "WHEELHOUSE_DIR = Path(_hits[0]).parent\n"
        "print('wheelhouse:', WHEELHOUSE_DIR)"
    ))
    mp_old = "MODEL_PATH = Path(f'/kaggle/input/models/google/gemma-4/other/{declared_model}/2')"
    assert vllm_src.count(mp_old) == 1
    vllm_src = vllm_src.replace(mp_old, (
        "import glob as _g\n"
        "_m = [Path(p).parent for p in _g.glob('/kaggle/input/**/config.json', recursive=True) if declared_model in p]\n"
        "assert _m, f'weights for {declared_model} not mounted'\n"
        "MODEL_PATH = _m[0]\n"
        "print('model path:', MODEL_PATH)"
    ))

    setup_src = f'''
import re, json, time
from swegemma.models import load_tasks

T_KERNEL_START = time.time()
import glob as _g2
_t = _g2.glob('/kaggle/input/**/tasks.jsonl', recursive=True)
assert _t, 'competition data not mounted'
DATA_DIR = Path(_t[0]).parent
print('competition data:', DATA_DIR)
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
TASK_IDS = {json.dumps(task_ids)}
GUARD_SECONDS = {guard_minutes} * 60
CONCURRENCY = {concurrency}
TIME_SCALE = {time_scale}
print('tasks loaded:', len(tasks), '| selected:', len(TASK_IDS), '| concurrency', CONCURRENCY, '| time scale', TIME_SCALE)
'''

    eval_src = '''
import asyncio, concurrent.futures, glob, collections
import pandas as pd, yaml
from google.adk.agents.context_cache_config import ContextCacheConfig
from google.adk.apps._configs import EventsCompactionConfig
from swegemma.config import EvalConfig, build_submission_limits
from swegemma.evaluate import Evaluator

print('vLLM ready after', round(time.time() - T_KERNEL_START), 's since setup cell')
limits, gen_constraints = build_submission_limits()
by_id = {t.instance_id: t for t in tasks}
SEL = [by_id[i] for i in TASK_IDS if i in by_id]
EVALS = {}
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
        max_time_minutes=float(sec.get('max_time_minutes', 60.0)) * TIME_SCALE,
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
    EVALS[name] = Evaluator(cfg)

ROWS = []
T_EVAL = time.time()
JOBS = [(name, task) for task in SEL for name in AGENTS]


async def run_all():
    sem = asyncio.Semaphore(CONCURRENCY)

    async def one(idx, name, task):
        async with sem:
            if time.time() - T_EVAL > GUARD_SECONDS:
                return None
            t0 = time.time()
            try:
                r = await EVALS[name].evaluate_task(task=task, task_index=idx, total_tasks=len(JOBS))
                patch = (r.agent_patch or '').strip()
                row = dict(agent=name, task=task.instance_id, resolved=bool(r.resolved), patch_chars=len(patch),
                           tool_calls=r.tool_calls, exit_code=r.test_exit_code,
                           seconds=round(r.duration_seconds, 1), wall=round(time.time() - t0, 1),
                           error=(getattr(r, 'error', None) or '')[:200])
            except Exception as e:
                row = dict(agent=name, task=task.instance_id, resolved=None, patch_chars=None, tool_calls=None,
                           exit_code=None, seconds=None, wall=round(time.time() - t0, 1),
                           error=f'{type(e).__name__}: {str(e)[:200]}')
            ROWS.append(row)
            print(row, flush=True)
            pd.DataFrame(ROWS).to_csv(WORKING_DIR / 'ab_summary.csv', index=False)
            return row

    return await asyncio.gather(*[one(i, n, t) for i, (n, t) in enumerate(JOBS, 1)])


with concurrent.futures.ThreadPoolExecutor(max_workers=1) as pool:
    pool.submit(lambda: asyncio.run(run_all())).result()

df = pd.DataFrame(ROWS)
df.to_csv(WORKING_DIR / 'ab_summary.csv', index=False)
print(df.to_string())
names = list(AGENTS)
for a in names:
    s = df[df.agent == a]
    if len(s):
        print('SUMMARY', a, '| tasks', len(s), '| resolved', int(s.resolved.fillna(False).astype(bool).sum()),
              '| empty patch', int((s.patch_chars.fillna(0) == 0).sum()),
              '| errors', int((s.error.fillna('') != '').sum()),
              '| mean s', round(s.seconds.dropna().mean(), 1),
              '| mean tool calls', round(s.tool_calls.dropna().mean(), 1))
if len(names) >= 2 and len(df):
    piv = df.pivot_table(index='task', columns='agent', values='resolved', aggfunc='first').dropna()
    a, b = names[0], names[1]
    if a in piv and b in piv:
        pa, pb = piv[a].astype(bool), piv[b].astype(bool)
        print('PAIRED', a, 'vs', b, '| n', len(piv), '| both', int((pa & pb).sum()), f'| only {a}', int((pa & ~pb).sum()),
              f'| only {b}', int((~pa & pb).sum()), '| neither', int((~pa & ~pb).sum()))
'''

    readout_src = '''
for name in AGENTS:
    base = WORKING_DIR / f'results_{name}'
    print('\\n' + '=' * 90 + f'\\nAGENT {name}\\n' + '=' * 90)
    for tr in sorted(glob.glob(str(base / 'traces' / '*.json'))):
        txt = open(tr, errors='ignore').read()
        names_ = collections.Counter(re.findall(r'"name"\\s*:\\s*"(run_command|read_file|edit_file|write_file|get_status|submit_patch|get_code_neighbors|search_similar_code|get_code_subgraph)"', txt))
        errs = collections.Counter(re.findall(r'error_type\\\\?"\\s*:\\s*\\\\?"([A-Za-z_]+)', txt))
        print(f'--- {tr.split("/")[-1]}  tool calls: {dict(names_)}  errors: {dict(errs)}')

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
    print("wrote", out_dir, "bundles:", list(bundles), "tasks:", len(task_ids))


if __name__ == "__main__":
    main()
