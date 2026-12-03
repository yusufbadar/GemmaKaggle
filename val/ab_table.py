#!/usr/bin/env python
"""Tabulate head-to-head rows from one or more kernel logs. Usage: ab_table.py <log> [<log> ...]"""
import ast, collections, sys
R = []
for p in sys.argv[1:]:
    for l in open(p, errors="ignore"):
        if l.startswith("{'agent'"):
            try:
                R.append(ast.literal_eval(l.strip()))
            except Exception:
                pass
arms = []
for r in R:
    if r["agent"] not in arms:
        arms.append(r["agent"])
by = collections.OrderedDict()
for r in R:
    by.setdefault(r["task"], {})[r["agent"]] = r
print(f"{'task':15}", *[f"{a:>22}" for a in arms])
for t, d in by.items():
    cells = []
    for a in arms:
        r = d.get(a)
        if r is None or r.get("resolved") is None:
            cells.append("-")
        else:
            flag = "T" if "timeout" in (r.get("error") or "") else ("L" if "turns" in (r.get("error") or "") else " ")
            cells.append(f"{'Y' if r['resolved'] else 'n'} p={r['patch_chars']:5} c={r['tool_calls']:2} {r['seconds']:4.0f}s{flag}")
    print(f"{t:15}", *[f"{c:>22}" for c in cells])
common = [t for t, d in by.items() if all(a in d and d[a].get("resolved") is not None for a in arms)]
for a in arms:
    S = [r for r in R if r["agent"] == a and r.get("resolved") is not None]
    C = [by[t][a] for t in common]
    print(f"{a:8} n={len(S):2} resolved={sum(1 for r in S if r['resolved']):2} empty={sum(1 for r in S if not r['patch_chars']):2} "
          f"timeouts={sum(1 for r in S if 'timeout' in (r.get('error') or '')):2} turnlimit={sum(1 for r in S if 'turns' in (r.get('error') or '')):2} "
          f"mean_s={sum(r['seconds'] for r in S)/max(1,len(S)):4.0f} | on {len(common)} common tasks: resolved={sum(1 for r in C if r['resolved'])} empty={sum(1 for r in C if not r['patch_chars'])}")
