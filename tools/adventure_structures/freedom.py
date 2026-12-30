"""A source revision drill, confined to the seven-level conditional window.

Use the existing actors and all trios. The new bonus movement is one finite
opportunity. It is not an additional per-turn Dash and grants no generic d4.
"""

import hashlib
import json
import subprocess
import sys
from fractions import Fraction as F
from pathlib import Path

from mine_input import MASS, SCALE, inputs, raw, trial
from strength.adventure.chain_catalog import require
from strength.adventure.inquiry_cards import EXTRA, full_vocabulary, options, patch
from strength.adventure.validation import digest, encode

FEATURES = {
    "2": "d5073557ed6b0b70828740e14ad5eaf32a8be2d7da3a12edd4ebc5d921f49471",
    "3": "945ff429af33fa4f19ceca3a2e20df7919af4e1ad90a0406ec2f99ba63605528",
}
IDENT = "Cleric/Freedom Domain/XUA2026UnderdarkOptions2"
MAPPED = "Wizard/Theurgy/Freedom Domain/XUA2026UnderdarkOptions2"


def audit(path):
    ua = path / "5etools-unearthed-arcana"
    for n, stamp in FEATURES.items():
        (f,) = ua.glob("*/*2026*Underdark Options " + n + ".json")
        (s,) = [
            x
            for x in json.loads(f.read_bytes())["subclassFeature"]
            if x["name"] == "Unstoppable" and x["level"] == 6
        ]
        require(digest(s) == stamp, "review new feature text")
    rows = []
    with full_vocabulary() as m:
        prep = m[2]
        try:
            with patch.dict(prep.inputs.SKILLS, EXTRA):
                for k in (IDENT, MAPPED):
                    for l in (5, 6, 7, 9, 10):
                        for w, (c,) in options(k, l, 0, 0):
                            if l == 7 and k == IDENT:
                                require(
                                    c["pb"] == 3
                                    and c["stat"][1] == 2
                                    and c["save"][1] == 2
                                    and "Guidance" in c["known"],
                                    "different old cards",
                                )
                            rows.append(
                                [
                                    k,
                                    l,
                                    w,
                                    c["stat"][1],
                                    c["save"][1],
                                    c["pb"],
                                    digest(c),
                                ]
                            )
        finally:
            prep.normal.cache_clear()
    return rows


def actual(root, path):
    records = audit(path)
    groups, names, _, teams, specs = inputs()
    pos = names.index((IDENT, "subclass", ""))
    wiz = names.index((MAPPED, "subclass", ""))
    ((base, weight),) = groups[names[pos]]
    require(
        weight == 1 and not base.swift and base.dex == 2 and base.speed == 30,
        "recheck body",
    )
    card = base._replace(dex=5)
    swift = card._replace(swift=True)

    def edition(person):
        text = raw().decode().splitlines()
        vals = text[14 + pos].split()
        require(len(vals) == 18, "multiple builds")
        vals[16] = str(int(person.swift))
        vals[17] = str(person.dex)
        text[14 + pos] = " ".join(vals)
        return ("\n".join(text) + "\n").encode("ascii")

    def replay(old, new, tag):
        first = root / "source.txt"
        second = root / "revised.txt"
        first.write_bytes(edition(old))
        second.write_bytes(edition(new))
        f = root / "updated.bin"
        g = root / "reference.bin"
        elapsed = subprocess.check_output(
            [root / "delta", first, second, f], timeout=15
        )
        subprocess.run(
            [root / "mine", "1", "1", second, g],
            check=True,
            capture_output=True,
            timeout=15,
        )
        result = f.read_bytes()
        require(result == g.read_bytes(), "independent run differs")
        return result, {
            "name": tag,
            "measurements": [json.loads(s) for s in elapsed.splitlines()],
            "proof": hashlib.sha256(result).hexdigest(),
        }

    versions = []
    runs = []
    for old, now, tag in [
        (base, base, "frozen"),
        (base, card, "existing-save"),
        (card, swift, "one-bonus-move"),
        (swift, card, "spent"),
    ]:
        block, trace = replay(old, now, tag)
        versions.append(block)
        runs.append(trace)
    require(versions[1] == versions[3], "spent resource")
    for i in range(len(names)):
        if i != pos:
            require(
                len({b[i * 5760 : (i + 1) * 5760] for b in versions}) == 1,
                "other seat changed",
            )
    require(wiz != pos and not any(c.swift for c, p in groups[names[wiz]]), "early map")
    # A third implementation. Use the original Python roles and Fraction
    # arithmetic on all three team panels, not the native deck keys.
    rows = []
    for j, (m, k, scene, feet) in enumerate(specs):
        for panel, subset in enumerate((teams[:1], teams[1:2], teams[2:])):
            states = []
            for actor, out in zip((base, card, swift), versions[:3], strict=True):
                v = [F() for _ in range(10)]
                for _, helpers in subset:
                    for crew, w in trial.weighted(helpers):
                        for a, num in enumerate(
                            trial.evidence((actor, *crew), scene, feet)
                        ):
                            v[a] += num * w
                values = [a / len(subset) for a in v]
                start = (pos * 12 + j) * 480 + panel * 160
                for t, expected in enumerate(values):
                    off = start + t * 16
                    require(
                        F(
                            int.from_bytes(out[off : off + 16], "little"),
                            SCALE * MASS * len(subset),
                        )
                        == expected,
                        "oracle mismatch",
                    )
                states.append(values)
            if not scene.bonus_free:
                require(states[1] == states[2], "double use")
            rows.append(
                {
                    "mode": m,
                    "case": k,
                    "feet": feet,
                    "panel": panel,
                    "results": [[str(x) for x in v] for v in states],
                }
            )
    return {
        "eligible": False,
        "source": FEATURES,
        "rows": rows,
        "runs": runs,
        "frozenCards": records,
        "checks": len(rows) * 30,
    }


if __name__ == "__main__":
    result = actual(Path(sys.argv[1]), Path(sys.argv[2]))
    Path(sys.argv[3]).write_bytes(encode(result))
    for v in result["rows"]:
        if v["panel"] == 2:
            print(
                v["mode"],
                v["case"],
                v["feet"],
                [
                    [round(100 * float(F(r[i])), 3) for i in (1, 2, 5)]
                    for r in v["results"]
                ],
            )
