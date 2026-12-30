"""Follow a real held tool, a selected skill, and the earlier gift into the tower."""

import json
import sys
from collections import Counter
from fractions import Fraction as F
from pathlib import Path

from strength.adventure import benefit_review as ledger
from strength.adventure import grid_policy as policy
from strength.adventure import lily_timing as stage
from strength.adventure.captive_report import data
from strength.adventure.chain_catalog import read, require
from strength.adventure.chapter_trials import save
from strength.adventure.live_pilot import ROOT, sha
from strength.adventure.validation import digest, encode

if __package__:
    from . import lily_gifts as gifts
    from . import lily_roles as prior
else:
    import lily_gifts as gifts
    import lily_roles as prior

HERE = Path(__file__).parent
PUBLIC = ROOT / "docs/work-notes/lily-gifts-20261227"
REF = ("Ref", "")
EXTRA = [
    "spell",
    "forceGuide",
    "lockGuide",
    "guideHit",
    "guideRoll",
    "song",
    "spentSong",
    "songHit",
    "carried",
    "psiCheck",
    "psiRoll",
    "psiHit",
    "prep",
    "enteredPsi",
    "enteredSong",
    "expired",
    "received",
]
PAIRS = (
    ("plain", "force"),
    ("force", "skill"),
    ("plain", "psi"),
    ("plain", "song"),
    ("skill", "pool"),
    ("plain", "pool"),
    ("pool", "repeat"),
)


def sources():
    prior.verify()
    key = "book/book-xphb.json#/bookData/0/data/6/entries/6/entries/3/entries/48"
    h = digest(read(*key.split("#")))
    require(
        h == "dd116fa32ca74b1bac21012c0f2e1f6af3ef90d7f49f73912b2045197fa869d0",
        "lock changed",
    )
    return {
        "rankEligible": False,
        "prior": sha((prior.PUBLIC / "evidence.json").read_bytes()),
        "check": gifts.sources(),
        "lock": {key: h},
        "sources": {
            f.name: sha(f.read_bytes())
            for f in (Path(__file__), Path(gifts.__file__), HERE / "lily_gifts.mjs")
        },
    }


def check(q, k, soul):
    require(
        set(q) == set(prior.ADMISSION + prior.RESULT) | set(EXTRA)
        and all(type(x) is int and x >= 0 for x in q.values()),
        "unknown record",
    )
    prior.check(
        {key: q[key] for key in (*prior.ADMISSION, *prior.RESULT)},
        "team3" if k == "repeat" else "team",
    )
    require(
        q["spell"] == q["forceGuide"] + q["lockGuide"]
        and q["prep"] == 6 * (q["spell"] + q["song"])
        and q["forceGuide"] <= q["forced"]
        and q["lockGuide"] <= q["tools"]
        and q["spell"] <= q["onlyCover"] + q["identity"]
        and q["spell"]
        <= q["guideRoll"]
        <= min(q["checks"], q["spell"] * (3 if k == "repeat" else 1))
        and q["guideHit"] <= q["spell"],
        "unavailable or repeated guidance",
    )
    require(
        q["songHit"] <= q["spentSong"] <= q["song"] <= q["door"]
        and q["enteredSong"] <= min(q["entered"], q["song"])
        and q["enteredSong"] <= q["carried"] + q["spentSong"] <= q["song"]
        and q["expired"] + q["received"] == q["carried"] <= q["enteredSong"],
        "double gift",
    )
    require(
        q["enteredPsi"] == q["psiHit"] <= min(q["psiCheck"], q["psiRoll"])
        and q["psiRoll"] <= q["checks"]
        and (soul or not q["psiCheck"])
        and q["psiHit"] + q["guideHit"] + q["doorSpent"] + q["songHit"] <= q["entered"],
        "impossible conversions",
    )
    require(
        (k in ("force", "skill", "pool", "repeat") or not q["spell"])
        and (k in ("skill", "pool", "repeat") or not q["lockGuide"])
        and (k in ("song", "pool", "repeat") or not q["song"])
        and (k in ("psi", "pool", "repeat") or not q["psiCheck"]),
        "mixed conditions",
    )


def records(folder):
    sample = gifts.group()
    roster, _ = prior.identities()
    old = {
        (q["mode"], q["identity"], q["variant"], int(q["batch"])): q
        for q in data(prior.PUBLIC / "dispatch.csv.gz")
        if q["style"] == "team"
    }
    by = {}
    for mode in policy.MODES:
        rounds = stage.read_trials(folder / mode, sample, gifts.ARMS)
        t = by[mode] = {}
        for (i, w), item in sorted(rounds.items()):
            person = roster[i]
            name = person["identity"], person["variant"]
            require(item["id"] == [*name, person["role"]], "new team")
            base = item["totals"]["plain"]
            compare = old[mode, *name, w]
            require(
                all(
                    base[k] == int(compare[prior.column(k)])
                    for k in prior.ADMISSION + prior.RESULT
                ),
                "lost earlier party",
            )
            for k, q in item["totals"].items():
                check(q, k, name[0] == "Rogue/Soulknife/XPHB")
                require(
                    all(
                        q[p] == base[p]
                        for p in (
                            "n",
                            "door",
                            "found",
                            "identity",
                            "onlyCover",
                            "tools",
                            "forced",
                        )
                    ),
                    "assignment changed",
                )
                t[*name, w, k] = q
                t.setdefault((*name, 0, k), Counter()).update(q)
            if name[0] != "Rogue/Soulknife/XPHB":
                require(base == item["totals"]["psi"], "unearned subclass")
            x = item["totals"]["pool"]
            y = item["totals"]["repeat"]
            require(
                x["firstTry"] == y["firstTry"] and x["entered"] <= y["entered"],
                "extra tries changed first check",
            )
    for key, q in by["square"].items():
        require(
            all(
                q[p] == by["alternating"][key][p]
                for p in (*prior.ADMISSION, *EXTRA)
                if p not in ("received", "expired")
            ),
            "early benefit changed with late grid",
        )
    return roster, sample, by


def rows(folder):
    roster, sample, by = records(folder)
    series = []
    effects = []
    history = data(prior.PUBLIC / "history.csv")
    require(len(history) == 2449, "history mismatch")
    for mode, tab in by.items():
        for (n, v, w, k), q in sorted(tab.items()):
            t = dict(
                mode=mode,
                identity=n,
                variant=v,
                batch=w,
                support=k,
                **prior.counters(q),
                rankEligible=False,
            )
            z = tab[*REF, w, k]
            for p in ("lost", "equal"):
                t[p + "Net"] = F(q[p] - z[p], 48 * q["n"])
            series.append(t)
        for a, b in PAIRS:
            for p in ("lost", "equal"):
                tag = f"5/check/{mode}/{a}/{b}/{p}"
                labels = Counter()
                for i in sample:
                    t = roster[i]
                    who = t["identity"], t["variant"]
                    if who == REF:
                        continue
                    subs = [tab[*n, 0, k] for n in (who, REF) for k in (a, b)]
                    delta = [F(x[p], 48 * x["n"]) for x in subs]
                    record = ledger.flow(
                        tag, *who, t["role"], p, "Ref", delta, lambda z: (z, z)
                    )
                    record["switched"] = (delta[0] - delta[2]) * (
                        delta[1] - delta[3]
                    ) < 0
                    for key in (
                        "dead",
                        "first",
                        "fourth",
                        "entered",
                        "prepaid",
                        "enteredPsi",
                        "enteredSong",
                        "hitDice",
                    ):
                        record[key + "Change"] = subs[1][key] - subs[0][key]
                        record[key + "RefChange"] = subs[3][key] - subs[2][key]
                    effects.append(record)
                    labels[record["known"]] += 1
                history.append(
                    dict(
                        scope=tag,
                        n=len(sample) - 1,
                        **{k: labels[k] for k in ledger.LABELS},
                    )
                )
    return {"account": series, "changes": effects, "history": history}


SIZES = {"account.csv.gz": 588, "changes.csv.gz": 364, "history.csv": 2477}


def publish(work, out):
    require(
        not out.exists()
        and not any(p.resolve().is_relative_to(ROOT.resolve()) for p in (work, out)),
        "external work only",
    )
    files = rows(work)
    meta = sources()
    out.mkdir()
    meta["tables"] = [
        save(out, k, v, compress=k != "history") for k, v in files.items()
    ]
    require({k: n for k, n, h in meta["tables"]} == SIZES, "missing teams")
    (out / "evidence.json").write_bytes(encode(meta))
    print(SIZES)


def verify():
    meta = json.loads((PUBLIC / "evidence.json").read_bytes())
    tables = meta.pop("tables")
    require(
        meta == sources()
        and len(tables) == 3
        and {k: n for k, n, h in tables} == SIZES,
        "changed assignments",
    )
    for k, n, h in tables:
        require(
            len(data(PUBLIC / k)) == n and sha((PUBLIC / k).read_bytes()) == h,
            "unexpected result",
        )


if __name__ == "__main__":
    if len(sys.argv) == 1:
        verify()
    else:
        people, volume, doses, work, out = map(Path, sys.argv[1:6])
        gifts.run(people, volume, doses, work, int(sys.argv[6]))
        publish(work, out)
