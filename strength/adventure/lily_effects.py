"""Keep corrected permissions and optional strength buffs separate on identical starts."""

import json
import sys
from collections import Counter
from fractions import Fraction as F
from itertools import product
from pathlib import Path

from strength.adventure import benefit_review as ledger
from strength.adventure import grid_policy as grid
from strength.adventure import lily_crossing as previous
from strength.adventure import lily_gifts, lily_roles
from strength.adventure.captive_report import data
from strength.adventure.chain_catalog import require
from strength.adventure.chapter_trials import save
from strength.adventure.live_pilot import ROOT, sha
from strength.adventure.validation import encode

if __package__:
    from . import lily_rights as tactics
else:
    import lily_rights as tactics

HERE = Path(__file__).parent
PUBLIC = ROOT / "docs/work-notes/lily-effects-20261227"
POLICIES = ("restored", "cooperate", "proactive", "noMaterial", "otherOnly")
PAIRS = (
    ("before", "restored"),
    ("restored", "cooperate"),
    ("cooperate", "proactive"),
    ("cooperate", "noMaterial"),
    ("cooperate", "otherOnly"),
)
STYLES = previous.STYLES
REF = previous.REF


def metadata():
    from strength.adventure.chain_catalog import read
    from strength.adventure.validation import digest

    owner = (
        ROOT
        / "5etools-homebrew/collection/Mage Hand Press; Valda's Spire of Secrets - Player Pack.json"
    )
    grant = digest(json.loads(owner.read_bytes())["subclassFeature"][32])
    rest = digest(read("class/class-warlock.json", "/classFeature/20"))
    require(
        grant == "430f73cb1fffa6c90e8805418f1d8a5f68f2c0ca4879bcab3fa296acaf147503"
        and rest == "84224b3efbc94e1060cc137dff7032a26d15a6b6ef646eba916800ab3b686f7e",
        "check renewed pact slot and grant",
    )
    return {
        "recovery": [grant, rest],
        "rankEligible": False,
        "primary": previous.verify(),
        "prior": sha((previous.PUBLIC / "evidence.json").read_bytes()),
        "checked": tactics.rules()[0],
        "program": {
            p.name: sha(p.read_bytes())
            for p in (
                Path(__file__),
                Path(tactics.__file__),
                HERE / "lily_skills.mjs",
                HERE / "lily_augment.mjs",
            )
        },
    }


def check(z, style, role):
    require(
        all(type(t) is int and t >= 0 for t in z.values())
        and z["n"] == 4576
        and z["freed"]
        <= z["fourth"]
        <= z["third"]
        <= z["second"]
        <= z["first"]
        <= z["local"]
        <= z["entered"]
        <= z["n"]
        and z["fiveMinutes"] <= z["freed"],
        "unverified crossing",
    )
    count = sum(z[k] for k in ("first", "second", "third", "fourth"))
    require(
        z["personal"] <= z["advanced"] <= z["uses"]
        and z["broken"] <= z["checked"] <= z["uses"]
        and z["advanced"] <= z["magic"]
        and z["word"] + z["cure"] + z["pulse"] + z["advanced"] <= z["magic"]
        and z["advanced"] * 2 <= z["spells"]
        and (style != "restored" or not z["advanced"])
        and (
            style != "noMaterial"
            or role.startswith(("Psion/", "base:Psion/"))
            or not z["advanced"]
        ),
        "unearned buff",
    )
    require(
        z["dayLost"] == 4 * (8 * z["first"] + count)
        and z["dayEqual"] == 12 * count
        and z["dayLost"] - z["lost"] == 3 * (z["fourth"] - z["freed"])
        and z["dayEqual"] - z["equal"] == 9 * (z["fourth"] - z["freed"])
        and count <= z["attempts"]
        and 4 * (z["attempts"] - count) <= z["injury"] <= 24 * (z["attempts"] - count),
        "changed person or backlash",
    )


def read_trials(root, ids):
    waves = {}
    for path in sorted(root.glob("*.part")):
        for t in json.loads(path.read_bytes()):
            key = t["index"], t["mode"], t["wave"]
            require(
                key not in waves and tuple(t["totals"]) == STYLES, "repeated encounter"
            )
            waves[key] = t
    require(set(waves) == set(product(ids, grid.MODES, (1, 2))), "missing openings")
    return waves


def record(people, volume, full, sample):
    roster, _ = lily_roles.identities()
    picks, subset = tactics.grants(people, volume)
    focused = sorted(set(subset) | set(lily_gifts.group()))
    trials = read_trials(full, range(570))
    repeat = read_trials(sample, focused)
    require(
        all(trials[key] == s for key, s in repeat.items())
        and all(
            (folder / "grants").read_bytes() == encode(picks)
            for folder in (sample, full)
        ),
        "mismatched repeat",
    )
    original = {
        (s["identity"], s["variant"], s["mode"], int(s["batch"]), s["entry"]): s
        for s in data(previous.PUBLIC / "passage.csv.gz")
        if s["policy"] == "steady"
    }
    cases = {}
    for (i, mode, b), row in sorted(trials.items()):
        item = roster[i]
        actor = item["identity"], item["variant"]
        require(row["id"] == [*actor, item["role"]], "wrong team")
        for kind, runs in row["totals"].items():
            require(tuple(runs) == POLICIES, "missing control")
            prior = original[*actor, mode, b, kind]
            past = {
                "n": int(prior["n"]),
                "entered": int(prior["entered"]),
                "fourth": int(prior["cured"]),
                "freed": int(prior["secure"]),
                "equal": int(prior["equalKnown"]),
                "lost": int(prior["lostKnown"]),
            }
            first = runs["restored"]
            require(
                first["entered"] == past["entered"]
                and (i in subset or all(first[k] == a for k, a in past.items())),
                "altered preconditions",
            )
            for key, rec in runs.items():
                check(rec, key, actor[0])
                require(
                    all(
                        rec[t] == first[t]
                        for t in ("n", "entered", "local", "dead", "assist")
                    ),
                    "later action changed combat",
                )
            for key, v in ({"before": past} | runs).items():
                cases[*actor, mode, b, kind, key] = v
                cases.setdefault((*actor, mode, 0, kind, key), Counter()).update(v)
    return roster, picks["proofs"], cases


def tables(people, volume, full, sample):
    roster, proofs, records = record(people, volume, full, sample)
    receipts = []
    changes = []
    history = data(previous.PUBLIC / "history.csv")
    require(len(history) == 2533, "missing earlier contrasts")
    for (n, v, mode, w, k, label), r in sorted(records.items()):
        if label == "before":
            continue
        ref = records[*REF, mode, w, k, label]
        z = dict(
            identity=n,
            variant=v,
            mode=mode,
            batch=w,
            entry=k,
            policy=label,
            **r,
            rankEligible=False,
        )
        for policy in ("equal", "lost"):
            d = 48 * r["n"]
            field = "day" + policy.title()
            z[policy + "Net"] = F(r[policy] - ref[policy], d)
            z[policy + "Low"] = F(r[policy] - ref[field], d) if (n, v) != REF else F()
            z[policy + "High"] = F(r[field] - ref[policy], d) if (n, v) != REF else F()
        receipts.append(z)
    for mode, k, (a, b), p in product(grid.MODES, STYLES, PAIRS, ("equal", "lost")):
        code = f"5/aid/{mode}/{k}/{a}/{b}/{p}"
        counts = Counter()
        for t in roster:
            name = t["identity"], t["variant"]
            if name == REF:
                continue
            q = [records[*s, mode, 0, k, w] for s in (name, REF) for w in (a, b)]
            values = [
                (
                    F(i[p], 48 * i["n"]),
                    F(
                        i[p] + (9 if p == "equal" else 3) * (i["fourth"] - i["freed"]),
                        48 * i["n"],
                    ),
                )
                for i in q
            ]
            item = ledger.flow(code, *name, t["role"], p, "Ref", values, lambda u: u)
            for field in ("fourth", "freed"):
                item[field + "Shift"] = q[1][field] - q[0][field]
                item[field + "RefShift"] = q[3][field] - q[2][field]
            item["crossed"] = (values[0][0] - values[2][0]) * (
                values[1][0] - values[3][0]
            ) < 0
            counts[item["known"]] += 1
            changes.append(item)
        history.append(dict(scope=code, n=569, **{x: counts[x] for x in ledger.LABELS}))
    return {
        "permissions": proofs,
        "rescue": receipts,
        "changes": changes,
        "history": history,
    }


SIZES = {
    "permissions.csv": 45,
    "rescue.csv.gz": 34200,
    "changes.csv.gz": 22760,
    "history.csv": 2573,
}


def save_all(people, volume, full, sample, out):
    require(
        not out.exists()
        and full.resolve() != sample.resolve()
        and all(
            not p.resolve().is_relative_to(ROOT.resolve())
            for p in (people, volume, full, sample, out)
        ),
        "external files",
    )
    groups = tables(people, volume, full, sample)
    m = metadata()
    out.mkdir()
    m["tables"] = [
        save(out, k, x, compress=k in ("rescue", "changes")) for k, x in groups.items()
    ]
    require({k: n for k, n, h in m["tables"]} == SIZES, "changed measurements")
    (out / "evidence.json").write_bytes(encode(m))
    print(m["primary"], SIZES)


def verify():
    m = json.loads((PUBLIC / "evidence.json").read_bytes())
    files = m.pop("tables")
    require(
        len(files) == 4 and {k: n for k, n, h in files} == SIZES and m == metadata(),
        "unverified continuation",
    )
    for k, n, h in files:
        require(
            n == len(data(PUBLIC / k)) and sha((PUBLIC / k).read_bytes()) == h,
            "stale result",
        )


if __name__ == "__main__":
    if len(sys.argv) == 1:
        verify()
    else:
        people, volume, doses, full, sample, out = map(Path, sys.argv[1:7])
        n = int(sys.argv[7])
        tactics.trial(people, volume, doses, full, n, selected=list(range(570)))
        tactics.trial(people, volume, doses, sample, max(1, n - 1))
        save_all(people, volume, full, sample, out)
