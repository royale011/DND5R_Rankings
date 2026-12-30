"""Verify the historical ritual engine and its legal replacement before deriving new participants."""

import os
from pathlib import Path

from strength.adventure.validation import encode, verify_bundle
from tools.adventure_exact import vecna

out = Path(os.environ["PHASE"]) / "bell"
out.mkdir(exist_ok=True)
entries = {}
for variant in ("chapter", "strict"):
    for seat in ("full", "Rogue", "Bard"):
        exe = vecna.build(out, seat, variant)
        verify_bundle(exe, exe.name)
        entries[f"{seat}-{variant}"] = exe.name
        print(variant, seat, exe.name, flush=True)
(out / "base.json").write_bytes(encode(entries))
(out / "cases.json").write_bytes(encode(vecna.cases()))
