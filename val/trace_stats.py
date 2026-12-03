#!/usr/bin/env python
"""Summarise real-model ATIF traces: step counts, tool sequence, submit loops,
compactions, timing. Usage: trace_stats.py <traces_dir> [--seq]
"""
from __future__ import annotations

import collections
import json
import sys
from pathlib import Path

ABBR = {
    "run_command": "R", "read_file": "r", "edit_file": "E", "write_file": "W", "get_status": "g",
    "submit_patch": "S", "get_code_neighbors": "n", "search_similar_code": "s", "get_code_subgraph": "G",
}


def main() -> None:
    d = Path(sys.argv[1])
    show_seq = "--seq" in sys.argv
    tot = collections.Counter()
    rows = []
    for p in sorted(d.glob("trace_*.json")):
        t = json.loads(p.read_text())
        steps = t.get("steps", [])
        fm = t.get("final_metrics", {})
        seq = []
        names = collections.Counter()
        errs = collections.Counter()
        text_only = 0
        compactions = 0
        last_el = 0.0
        first_edit_el = None
        first_submit_el = None
        agent_steps = 0
        tail_text = ""
        for s in steps:
            src = s.get("source")
            msg = s.get("message") or ""
            if src == "user" and isinstance(msg, str) and "For context:" in msg[:200]:
                compactions += 1
                seq.append("|C|")
            if src == "user" and isinstance(msg, str) and msg.startswith(("Please continue", "Your previous response")):
                seq.append("<nudge>")
            if src != "agent":
                continue
            agent_steps += 1
            tcs = s.get("tool_calls") or []
            if not tcs:
                text_only += 1
                seq.append("T")
                tail_text = str(msg)[:80]
                continue
            for tc in tcs:
                fn = tc.get("function_name", "?")
                names[fn] += 1
                seq.append(ABBR.get(fn, "?"))
                el = (tc.get("extra") or {}).get("elapsed_s")
                if isinstance(el, (int, float)):
                    last_el = max(last_el, el)
                    if fn in ("edit_file", "write_file") and first_edit_el is None:
                        first_edit_el = el
                    if fn == "submit_patch" and first_submit_el is None:
                        first_submit_el = el
            obs = json.dumps(s.get("observation", ""))
            for et in ("BudgetExceeded", "FileEditError", "CommandError", "TimeoutExceeded", "ValidationError", "TurnBudget", "Turn budget"):
                if et in obs:
                    errs[et] += 1
        tot.update(names)
        rows.append((p.stem.replace("trace_", ""), agent_steps, sum(names.values()), names.get("submit_patch", 0),
                     text_only, compactions, first_edit_el, first_submit_el, last_el,
                     fm.get("total_completion_tokens"), dict(errs), "".join(seq), tail_text))
    print(f"{'task':16} steps calls subm text comp  1stEdit 1stSub  lastEl  outTok errors")
    for r in rows:
        fe = f"{r[6]:.0f}" if r[6] is not None else "-"
        fs = f"{r[7]:.0f}" if r[7] is not None else "-"
        print(f"{r[0]:16} {r[1]:5} {r[2]:5} {r[3]:4} {r[4]:4} {r[5]:4} {fe:>8} {fs:>6} {r[8]:7.0f} {str(r[9]):>7} {r[10]}")
        if show_seq:
            print(f"    seq: {r[11]}   last-text: {r[12]!r}")
    n = len(rows) or 1
    print("TOTAL tool calls by name:", dict(tot))
    print(f"mean steps {sum(r[1] for r in rows)/n:.1f} | mean submit calls {sum(r[3] for r in rows)/n:.2f} | "
          f"tasks with >2 submits {sum(1 for r in rows if r[3] > 2)} | compactions/task {sum(r[5] for r in rows)/n:.2f} | "
          f"mean last elapsed {sum(r[8] for r in rows)/n:.0f}s")


if __name__ == "__main__":
    main()
