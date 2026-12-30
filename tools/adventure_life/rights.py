import json
import os
from collections import Counter
from pathlib import Path

from strength.adventure import feat_evidence
from strength.adventure.access_evidence import PublicSources
from strength.adventure.validation import digest, encode

p = Path(os.environ["LC"])
mapping = PublicSources()
key = os.environ["LKEY"]
logs = []
touch = Counter()
for level in range(3, 21):
    source = json.loads(
        (p / "spellcards" / f"{level:02}-Life Domain.json").read_bytes()
    )
    d = feat_evidence.review(key, level, index=os.environ["ACCOUNT"])
    assert source["input"] == d["input_sha256"]
    options = {(v["family"], v["alternative"]): v for v in d["options"]}
    details = []
    for i, q in enumerate(source["access"]["profiles"]):
        for j, a in enumerate(q["alternatives"]):
            v = options.pop((i, j))
            assert a["profile_sha256"] == v["profile_sha256"]
            matched = {}
            for row in a["gaps"]:
                m = row["resource"]
                rec = v["accepted"].get(m, {})
                if not rec or rec["basis"] != "evocation-adept-always":
                    print(level, i, j, m, v["unresolved"], flush=True)
                    raise ValueError("unpaid spell")
                assert set(rec["firstLevels"]) and max(rec["firstLevels"]) <= level
                ref = rec["spellRef"]
                data, actual = mapping.at(ref["path"], ref["pointer"])
                assert data["name"] == m and actual == ref
                touch[m] += 1
                matched[m] = dict(
                    timeline=rec["firstLevels"],
                    proof=digest(rec),
                    source=ref["sourceId"],
                )
            details.append([i, j, str(q["weight"]), matched, len(v["unresolved"])])
    assert not options
    logs.append([level, d["status"], digest(d), details])
    print(
        level,
        len(details),
        d["status"],
        touch.total(),
        sum(z[-1] for z in details),
        flush=True,
    )
assert touch.total() == 390
(p / "entitlements.json").write_bytes(encode(dict(sources=logs, counts=touch)))
