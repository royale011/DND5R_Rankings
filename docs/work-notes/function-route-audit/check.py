"""Verify the audit from its saved evidence, without the private simulation archive."""

import json, gzip
from pathlib import Path
from statistics import mean

p = Path(__file__).resolve().parent


def read(name):
    return json.loads(gzip.decompress((p / (name + ".json.gz")).read_bytes()))


db = read("inventory")
res = read("probes")["results"]
import re, hashlib
from urllib.parse import unquote

r = read("ranger_pick")
pr = read("probes")
fl = read("follow_up")
for name, blob in [("probe", pr), ("ranger_pick", r), ("inventory", db), ("follow_up", fl)]:
    assert hashlib.sha256((p / (name + ".py")).read_bytes()).hexdigest() == blob["source"], name
    assert blob["edition"] == db["edition"]
assert fl["engine"] == pr["source"]
a = res + fl["results"]
assert len(a) == 74 and len(set(x["key"] for x in a)) == 27
assert sum(len(t["rows"]) for t in a) == 234
assert sum(len(t["rows"]) * t["samples"] for t in a) == 380928
assert all(abs(v["before"] - v["signed"]) < 1e-8 for t in a for v in t["rows"])
assert sum(db["cells"].values()) == 4944240 and len(db["raw_base"]) == 34 and len(db["by_identity"]) == 579
assert len([x for x in db["movement"] if x[1] <= 16 and min(x[2:]) >= 1 - 1e-8]) == 497
assert len(db["dashes"]) == 12 and all(s[2:] == [30, 0, 0] for s in db["dashes"])
assert all(lv < 10 or 2 * speed >= need for lv, speed, need, *rest in db["monk"])
assert sum(x["base_checks"] for x in r["rows"]) == 426 and all(
    all(not v["control"] for v in x["skills"].values()) for x in r["rows"]
)
assert not any(db["ranger"]["levels"]["Animal Handling"][str(l)]["delivery"] for l in range(6, 21))
text = (p / "README.md").read_text("utf8")
for link in re.findall(r"\]\((.*?)\)", text):
    if link.startswith("https://"):
        continue
    path, _, anchor = link.partition("#")
    file = p / unquote(path) if path else p / "README.md"
    assert file.is_file(), link
    if anchor:
        assert any(
            h.lstrip("# ").replace("、", "") == anchor
            for h in file.read_text("utf8").splitlines()
            if h.startswith("#")
        ), anchor
for t in text.split("\n\n"):
    if t.startswith("|"):
        assert len(set(row.count("|") for row in t.splitlines())) == 1, t
assert all(v.rstrip() == v for v in text.splitlines())
for k, lv, mode, i, j in [
    ("Fighter", 14, "wind", 6, 1),
    ("Paladin", 14, "lay", 11, 1),
    ("Wizard", 14, "upcast", 8, 1),
    ("Warlock", 9, "cunning", 9, None),
    ("Rogue", 18, "dex", 15, None),
    ("Monk", 18, "dex", 18, None),
]:
    z = [
        s
        for o in a
        if (o["key"], o["level"], o["variant"]) == (k, lv, mode)
        for s in o["rows"]
        if s["job"]["task"] == i and s["job"].get("branch") == j
    ]
    print(k, mode, *[round(mean(x[u] for x in z) * 100, 3) for u in ("before", "after")])
for v in db["ranger"]["conditional"].values():
    for t, (net, b, c) in v.items():
        assert f"{c:.3f}" in text, (t, c)
print("All checks passed", len(text))
