import json
import os
from collections import Counter
from pathlib import Path

from strength.adventure import party_edition, source_access
from strength.adventure.validation import digest, encode, verify_bundle

p = Path(os.environ["LC"])
r = json.loads((p / "roster.json").read_bytes())
keys = {
    f"{who}:{l}:0:0:{v['family']}:{v['alt']}": v
    for who, l, row in r["records"]
    for v in row["details"]
}
print("keys", len(keys), flush=True)
t = party_edition.build(p / "native", list(keys))

verify_bundle(t, t.name)
d = json.loads((t / "packet.json").read_bytes())
assert len(d["selections"]) == len(keys)
lines = []
for k, v in keys.items():
    q = d["selections"][k]
    choices = q.get("transactionAccess", q["access"])
    assert q["level"] == int(k.split(":")[1]) and q["identity"] == k.split(":")[0]
    assert v["source"] == source_access.stamp(q["profile"])
    active = {
        g["resource"]
        for g in choices["planner"]["grants"]
        if g["acquisition"] == "acquired"
    }
    gaps = sorted(set(v["always"]) - active)
    lines.append(
        [
            k,
            q["sourceId"],
            digest(choices),
            choices.get("status"),
            gaps,
            len(choices.get("gaps", [])),
        ]
    )
print(t.name, Counter(i[3] for i in lines), sum(len(i[4]) for i in lines), flush=True)
(p / "native.json").write_bytes(encode(dict(edition=t.name, rows=lines)))
