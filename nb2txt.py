import json, sys, pathlib
src = pathlib.Path(sys.argv[1]); out = pathlib.Path(sys.argv[2]); with_out = len(sys.argv) > 3
nb = json.loads(src.read_text())
parts = []
for i, c in enumerate(nb.get("cells", [])):
    s = "".join(c.get("source", []))
    parts.append(f"\n##### CELL {i} [{c.get('cell_type')}] #####\n{s}")
    if with_out and c.get("cell_type") == "code":
        for o in c.get("outputs", []):
            t = ""
            if "text" in o: t = "".join(o["text"])
            elif "data" in o and "text/plain" in o["data"]: t = "".join(o["data"]["text/plain"])
            if t: parts.append(f"\n----- OUTPUT -----\n{t[:6000]}")
out.write_text("\n".join(parts))
print(out, len("\n".join(parts)))
