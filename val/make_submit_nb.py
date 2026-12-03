#!/usr/bin/env python
"""Fallback submission route: build a CPU-only notebook that writes the exact
bytes of a local submission.zip to /kaggle/working/submission.zip.

Usage: make_submit_nb.py <submission.zip> <out_dir> <slug>
"""
from __future__ import annotations

import base64
import hashlib
import json
import os
import sys
from pathlib import Path


def main() -> None:
    zip_path = Path(sys.argv[1])
    out_dir = Path(sys.argv[2])
    slug = sys.argv[3]
    data = zip_path.read_bytes()
    sha = hashlib.sha256(data).hexdigest()
    b64 = base64.b64encode(data).decode()
    src = f'''import base64, hashlib, zipfile
from pathlib import Path

DATA = base64.b64decode("{b64}")
assert hashlib.sha256(DATA).hexdigest() == "{sha}"
out = Path("/kaggle/working/submission.zip")
out.write_bytes(DATA)
with zipfile.ZipFile(out) as zf:
    assert zf.testzip() is None
    names = zf.namelist()
assert "agent.yaml" in names, names
print("wrote", out, len(DATA), "bytes", names)
'''
    nb = {
        "cells": [{"cell_type": "code", "execution_count": None, "metadata": {}, "outputs": [], "source": src}],
        "metadata": {
            "kernelspec": {"display_name": "Python 3", "language": "python", "name": "python3"},
            "language_info": {"name": "python"},
        },
        "nbformat": 4,
        "nbformat_minor": 4,
    }
    out_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / f"{slug}.ipynb").write_text(json.dumps(nb, indent=1))
    meta = {
        "id": f"{os.environ['KAGGLE_USERNAME']}/{slug}",
        "title": slug,
        "code_file": f"{slug}.ipynb",
        "language": "python",
        "kernel_type": "notebook",
        "is_private": True,
        "enable_gpu": False,
        "enable_tpu": False,
        "enable_internet": False,
        "keywords": [],
        "dataset_sources": [],
        "kernel_sources": [],
        "competition_sources": ["gemma-4-developer-agent"],
        "model_sources": [],
    }
    (out_dir / "kernel-metadata.json").write_text(json.dumps(meta, indent=1))
    print("wrote", out_dir, "sha256", sha)


if __name__ == "__main__":
    main()
