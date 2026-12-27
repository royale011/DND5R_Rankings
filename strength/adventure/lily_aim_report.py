"""Trace conditional damage options without merging incompatible kitchen layouts."""

import json
import sys
from collections import Counter
from fractions import Fraction as F
from itertools import product
from pathlib import Path

from strength.adventure import benefit_review as ledger
from strength.adventure import grid_policy as grid
from strength.adventure import lily_shares as prior
from strength.adventure.captive_report import data
from strength.adventure.chain_catalog import require
from strength.adventure.chapter_trials import save
from strength.adventure.live_pilot import ROOT, sha
from strength.adventure.validation import encode

if __package__:
    from . import lily_aim as trial
    from . import lily_kitchen as room
else:
    import lily_aim as trial
    import lily_kitchen as room
HERE = Path(__file__).parent
PUBLIC = ROOT / "docs/work-notes/lily-aim-20261227"
COMPARE = (
    ("previous", "public"),
    ("public", "one"),
    ("public", "protect"),
    ("protect", "stove"),
    ("stove", "edge"),
    ("edge", "oneDie"),
    ("edge", "twoDice"),
    ("oneDie", "twoDice"),
)
RULES = trial.TREATMENTS


def read_table(folder):
    choices = {}
    for path in folder.glob("*.part"):
        for r in json.loads(path.read_bytes()):
            k = r["i"], r["mode"], r["wave"]
            require(k not in choices, "duplicate team")
            choices[k] = r
    require(
        set(choices) == set(product(trial.CASES, grid.MODES, (1, 2))), "missing setting"
    )
    return choices


def paid(name, i, q):
    u = q["usage"]
    require(all(type(v) is int and v >= 0 for v in u.values()), "unverified result")
    require(
        u["wide"] <= u["zone"] <= u["cast"]
        and u["fireball"] + u["shatter"] <= u["zone"]
        and u["shatterSelf"] <= u["actor"] <= u["zone"]
        and u["zone"] + u["splash"] == u["focus"],
        "invalid targets",
    )
    if name in ("stove", "edge", *trial.FUEL):
        require(
            u["zone"] == u["shatter"] and u["splash"] == u["wide"],
            "wrong radius assumed",
        )
    if name in ("one", "stove"):
        require(u["wide"] == 0, "extra target")
    if name == "protect":
        require(u["zone"] == 0, "no safe origin")
    require(
        0 <= u["selfBoosts"] <= u["boosts"] <= u["shatter"]
        and u["fuel"] == u["boosts"] * trial.FUEL.get(name, 0)
        and u["arrived"] <= u["fuel"] <= u["bonus"] <= 8 * u["fuel"],
        "unpaid dice",
    )
    if i != 0 or q["key"] != CARD:
        require(not u["selfBoosts"], "unwitnessed funding")
    require(u["healingDice"] + u["fuel"] <= 286 * 20, "too many Hit Dice")


CARD = "8700614707cdbc2aa7a51ec18f6890be03991b62b7a02a0b2a4b183a3280dbdf"


def proof():
    prior.verify()
    require(trial.checked_card() == CARD, "different advancement")
    return {
        "rankEligible": False,
        "previous": sha((prior.PUBLIC / "evidence.json").read_bytes()),
        "source": room.sources(),
        "native": trial.SOURCE,
        "granted": CARD,
        "files": {
            p.name: sha(p.read_bytes())
            for p in (
                Path(__file__),
                Path(room.__file__),
                Path(trial.__file__),
                HERE / "lily_kitchen.mjs",
                HERE / "lily_aim.mjs",
                HERE / "damage_policy.mjs",
                HERE / "triboar_templates.mjs",
            )
        },
    }


def tables(work):
    decision, origins = room.summary()
    old = {
        (int(t["i"]), t["mode"], int(t["batch"]), t["proof"]): t
        for t in data(prior.PUBLIC / "cards.csv.gz")
    }
    prev = {}
    arms = {}
    rows = []
    for policy in RULES:
        sets = read_table(work[policy])
        for (i, m, b), t in sorted(sets.items()):
            key = i, m, b
            group = t["choices"]
            summaries = {}
            deck = set()
            for opt in group:
                require(opt["key"] not in deck, "repeated opening")
                deck.add(opt["key"])
                older = old[i, m, b, opt["key"]]
                require(
                    t["pairing"] == older["matched"]
                    and opt["p"] == older["share"]
                    and opt["used"] == int(older["draws"]),
                    "different assignment",
                )
                prior.valid(opt["all"], 286)
                prior.valid(opt["selected"], opt["used"])
                paid(policy, i, opt)
                for f in ("entered", "tries"):
                    require(int(older[f]) == opt["all"][f], "earlier decisions changed")
                if policy == "previous":
                    require(
                        all(int(older[k]) == x for k, x in opt["all"].items())
                        and all(
                            int(older["drawn" + k]) == x
                            for k, x in opt["selected"].items()
                        ),
                        "earlier sample did not replay",
                    )
                rec = {**opt["all"], **opt["usage"]}
                rows.append(
                    dict(
                        policy=policy,
                        i=i,
                        identity=older["identity"],
                        mode=m,
                        batch=b,
                        card=opt["key"],
                        weight=opt["p"],
                        **rec,
                        rankEligible=False,
                    )
                )
                for k, x in rec.items():
                    summaries[k] = summaries.get(k, F()) + F(opt["p"]) * x
            require(summaries["n"] == 286, "missing coefficient")
            require(
                F(summaries["equal"], 48 * 286)
                == prior.combine(group, 286)["declared"],
                "unequal weight",
            )
            prev[i] = older["identity"]
            arms[policy, *key] = summaries
    reports = []
    for m, name, i in product(grid.MODES, RULES, trial.CASES):
        z = [arms[name, i, m, w] for w in (1, 2)]
        arms[name, i, m, 0] = {k: z[0][k] + z[1][k] for k in z[0]}
    for (name, i, m, b), q in sorted(arms.items()):
        ref = arms[name, 337, m, b]
        n = 48 * q["n"]
        reports.append(
            dict(
                policy=name,
                identity=prev[i],
                i=i,
                mode=m,
                batch=b,
                **q,
                own=q["equal"] / n,
                net=(q["equal"] - ref["equal"]) / n,
                rankEligible=False,
            )
        )
    changes = []
    history = data(prior.PUBLIC / "history.csv")
    require(len(history) == 2801, "lost earlier checks")
    for m, (before, after) in product(grid.MODES, COMPARE):
        scope = f"5/aim/{m}/{before}/{after}"
        counts = Counter()
        for i in trial.CASES:
            if i == 337:
                continue
            pts = [arms[p, j, m, 0] for j in (i, 337) for p in (before, after)]
            effect = ledger.flow(
                scope,
                prev[i],
                "",
                "base" if i in (0, 305) else "subclass",
                "equal",
                "Ref",
                [z["equal"] / (48 * z["n"]) for z in pts],
                lambda v: (v, v),
            )
            counts[effect["known"]] += 1
            for k in ("dead", "down", "freed", "spent", "slots", "healingDice", "zone"):
                effect[k + "Change"] = pts[1][k] - pts[0][k]
                effect[k + "RefChange"] = pts[3][k] - pts[2][k]
            changes.append(effect)
        history.append(
            dict(
                scope=scope,
                n=sum(counts.values()),
                **{k: counts[k] for k in ledger.LABELS},
            )
        )
    return decision, {
        "vertices": origins,
        "cards": rows,
        "results": reports,
        "effects": changes,
        "history": history,
    }


def build(work, out):
    require(
        set(work) == set(RULES)
        and not out.exists()
        and not any(
            p.resolve().is_relative_to(ROOT.resolve()) for p in (*work.values(), out)
        ),
        "external only",
    )
    decision, parts = tables(work)
    header = proof()
    header["audit"] = decision
    out.mkdir()
    header["tables"] = [
        save(out, k, v, compress=k in ("cards", "results", "effects"))
        for k, v in parts.items()
    ]
    (out / "evidence.json").write_bytes(encode(header))
    print([len(x) for x in parts.values()], decision)


def verify():
    r = json.loads((PUBLIC / "evidence.json").read_bytes())
    decision, points = room.summary()
    items = r.pop("tables")
    require(
        r == {**proof(), "audit": decision}
        and [(k, n) for k, n, h in items]
        == [
            ("vertices.csv", 128),
            ("cards.csv.gz", 1696),
            ("results.csv.gz", 384),
            ("effects.csv.gz", 112),
            ("history.csv", 2817),
        ],
        "incomplete review",
    )
    for p, n, h in items:
        require(
            len(data(PUBLIC / p)) == n and h == sha((PUBLIC / p).read_bytes()),
            "changed output",
        )
    require(
        data(PUBLIC / "vertices.csv")
        == [{k: str(v) for k, v in point.items()} for point in points],
        "different geometry",
    )


if __name__ == "__main__":
    if len(sys.argv) == 1:
        verify()
    else:
        people, volume, doses, work, out = map(Path, sys.argv[1:6])
        paths = {k: work / k for k in RULES}
        require(
            not work.exists() and not work.resolve().is_relative_to(ROOT.resolve()),
            "new external output",
        )
        work.mkdir()
        for k, p in paths.items():
            trial.run(people, volume, doses, p, int(sys.argv[6]), k)
        build(paths, out)
