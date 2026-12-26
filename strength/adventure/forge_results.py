"""Same L13 slot and same three allies. Diagnose a mapped character without reissuing past rankings."""

import json
import lzma
import sys
from collections import Counter, defaultdict
from functools import lru_cache
from itertools import product
from pathlib import Path

from strength.adventure import stages_report as prior
from strength.adventure.captive_report import data
from strength.adventure.chain_catalog import require
from strength.adventure.chapter_trials import save
from strength.adventure.live_pilot import ROOT, sha
from strength.adventure.validation import digest, encode

if __package__:
    from . import forge_defense as plan
    from . import forge_profiles as profiles
else:
    import forge_defense as plan
    import forge_profiles as profiles

PUBLIC = ROOT / "docs/work-notes/forge-20261225"
TAPE = "rescue.jsonl.xz"
COMPARISONS = (
    ("archived", "paid"),
    ("unarmored", "paid"),
    ("paid", "resist"),
    ("resist", "ally"),
    ("archived", "ally"),
)


def methods():
    files = [
        plan,
        profiles,
        prior,
        plan.day,
        plan.fort_attack,
        plan.fort_field,
        plan.relay_rescue,
        plan.relay_station,
        plan.kits,
        plan.files.crew.named,
    ]
    paths = [
        Path(__file__),
        *(Path(m.__file__) for m in files),
        ROOT / "docs/work-notes/published-coverage/characters.py",
        ROOT / "docs/work-notes/official-subclass-trial/divine_rules.py",
        ROOT / "docs/work-notes/base-class-trial/gear.py",
    ]
    return {p.name: sha(p.read_bytes()) for p in paths}


def roster(inputs):
    hands, opt, _, _ = plan.setup(inputs)
    cards = [
        {
            "hand": i,
            "weight": mass,
            "dex": h.stats[1],
            "source": h.kit.apply().hand.armor,
            "prepared": plan.MAGIC in h.spells,
            "armored": plan.value(h, "paid").kit.apply().hand.armor,
        }
        for i, (h, mass) in enumerate(hands)
    ]
    selection = []
    for case in plan.day.play.model.fresh():
        team, slot = plan.base.groups.crew(case, opt)
        hero = plan.base.timing.base.Stream(case[0]).hand(hands, slot)
        team[slot] = hero
        target, suit = plan.pick(team, slot)
        selection.append(
            {
                "seed": case[0],
                "slot": slot,
                "target": target,
                "suit": suit,
                "identity": team[target].kit.apply().hand.cls if target >= 0 else "",
            }
        )
    return cards, selection


def ticket(hand, seed, slot):
    draw = plan.base.timing.base.Stream(seed).number(f"opening/{slot}", 10**12)
    for i, c in enumerate(hand):
        require(
            c["hand"] == i
            and c["source"] == 22
            and c["prepared"]
            and c["armored"] == 13 + c["dex"],
            "changed source",
        )
        draw -= c["weight"]
        if draw <= 0:
            return i
    raise ValueError("no growth")


def table(root, deck, selection):
    require(len(deck) == 8 and sum(c["weight"] for c in deck) == 10**12, "partial deck")
    totals = defaultdict(Counter)
    paired = defaultdict(Counter)
    rows = []
    with lzma.open(root / TAPE) as f:
        for j, (case, priorChoice) in enumerate(
            zip(plan.day.play.model.fresh(), selection, strict=True)
        ):
            seed, slot, i, chosen, gear, cases = json.loads(next(f))
            require(
                seed == case[0]
                and slot == case[1].index(0)
                and i == ticket(deck, seed, slot)
                and [seed, slot, chosen, gear]
                == [priorChoice[k] for k in ("seed", "slot", "target", "suit")]
                and chosen != slot
                and (chosen == -1) == (gear == "")
                and (
                    chosen == -1
                    or case[2][case[1][chosen] - 1]
                    == priorChoice["identity"]
                    in plan.PREFERRED
                ),
                "different selection or grant",
            )
            observed = {}
            for (grid, arm, count, record), expected in zip(
                cases, product(plan.day.MODES, plan.ARMS), strict=True
            ):
                ac, paid, attacks, hits, lapsed, resisted, prevented = count
                require(
                    expected == (grid, arm)
                    and all(type(k) is int and k >= 0 for k in count)
                    and paid == int(arm in ("paid", "resist", "ally"))
                    and ac
                    == (22 if arm == "archived" else 10 + deck[i]["dex"] + 3 * paid)
                    and hits <= attacks
                    and resisted <= prevented
                    and (resisted or not prevented)
                    and (arm in ("ally", "resist") or not prevented)
                    and (arm == "ally" and chosen >= 0 or not attacks + lapsed),
                    "unpaid or unexplained protection",
                )
                observation = prior.assess(*record[:2], slot)
                if record[1] is not None:
                    prior.contact(record, observation, "respond")
                else:
                    require(record[2:] == [None, [], [], []], "arrival after departure")
                observed[grid, arm] = record, observation
                if arm == "ally" and chosen < 0:
                    require(observed[grid, "resist"][0] == record, "gratuitous grant")
                for batch in ("all", "ab"[j // 286]):
                    values = totals[grid, batch, arm]
                    values.update(observation)
                    values.update(
                        spell=paid,
                        protected=int(arm == "ally" and chosen >= 0),
                        targets=attacks,
                        defendedHits=hits,
                        expired=lapsed,
                        flames=resisted,
                        reduced=prevented,
                    )
                rows.append(
                    {
                        "seed": seed,
                        "grid": grid,
                        "arm": arm,
                        "hand": i,
                        "slot": slot,
                        "ac": ac,
                        "paid": paid,
                        "beneficiary": priorChoice["identity"] if arm == "ally" else "",
                        "attacks": attacks,
                        "expired": lapsed,
                        "flames": resisted,
                        "prevented": prevented,
                        "first": observation["first"],
                        "joined": observation["finish"],
                        "rescued": observation["saved"],
                        "selfSafe": observation["selfSafe"],
                        "dead": observation["dead"],
                        "pending": observation["open"],
                    }
                )
            for grid, (a, b) in product(plan.day.MODES, COMPARISONS):
                x = observed[grid, a][1]
                y = observed[grid, b][1]
                for batch in ("all", "ab"[j // 286]):
                    p = paired[grid, batch, a, b]
                    p["n"] += 1
                    for k in (
                        "first",
                        "saved",
                        "dead",
                        "open",
                        "finish",
                        "lower",
                        "friends",
                        "selfSafe",
                    ):
                        d = y[k] - x[k]
                        p[k + "Plus"] += max(d, 0)
                        p[k + "Minus"] += max(-d, 0)
        require(not f.read(1), "surplus")
    ref = {
        (t["grid"], t["batch"], int(t["index"])): t
        for t in data(prior.OUTPUT / "groups.csv")
        if t["arm"] == "respond" and t["index"] in ("0", "13")
    }
    cases = []
    for (grid, batch, arm), c in sorted(totals.items()):
        r, w = [ref[grid, batch, t] for t in (0, 13)]
        require(
            c["n"] == int(r["n"]) == int(w["n"])
            and c["first"] + c["losses"] + c["unresolved"] == 3 * c["n"]
            and c["saved"] + c["dead"] + c["open"] == 4 * c["n"],
            "unmatched observations",
        )
        cases.append(
            dict(
                grid=grid,
                batch=batch,
                arm=arm,
                **c,
                net12=c["lower"] - int(r["lower"]),
                versusWizard12=c["lower"] - int(w["lower"]),
                lower12=c["lower"] - int(r["upper"]),
                upper12=c["upper"] - int(r["lower"]),
            )
        )
    cols = sorted(set().union(*(v.keys() for v in cases)))
    delta = [
        dict(grid=g, batch=b, left=x, right=y, **z)
        for (g, b, x, y), z in sorted(paired.items())
    ]
    return {
        "scenarios": rows,
        "outcomes": [{k: c.get(k, 0) for k in cols} for c in cases],
        "changes": delta,
    }


@lru_cache(None)
def growth():
    paths, cells = profiles.scan()
    return digest(paths), cells


def manifest(root, deck, witness):
    return {
        "schema": "mapped-armor-1",
        "rankEligible": False,
        "line": list(plan.MAPPED),
        "rules": plan.sources(),
        "programs": methods(),
        "champions": deck,
        "mapping": growth()[0],
        "roster": digest(witness),
        "rulers": prior.measurement(),
        "parent": sha((prior.OUTPUT / "evidence.json").read_bytes()),
        "trace": sha((root / TAPE).read_bytes()),
    }


def publish(src, raw, out):
    require(
        not out.exists() and not out.resolve().is_relative_to(ROOT.resolve()),
        "external",
    )
    out.mkdir()
    deck, selection = roster(src)
    with lzma.open(out / TAPE, "wb", preset=4) as f:
        for case in plan.day.play.model.fresh():
            f.write((raw / f"{case[0]}.json").read_bytes() + b"\n")
    series = table(out, deck, selection)
    series.update(selection=selection, growth=growth()[1])
    report = manifest(out, deck, selection)
    report["files"] = [
        save(out, k, v, compress=k == "scenarios") for k, v in series.items()
    ]
    (out / "evidence.json").write_bytes(encode(report) + b"\n")


def verify(root=PUBLIC):
    h = json.loads((root / "evidence.json").read_bytes())
    files = h.pop("files")
    selection = [
        r | {k: int(r[k]) for k in ("seed", "slot", "target")}
        for r in data(root / "selection.csv")
    ]
    require(h == manifest(root, h["champions"], selection), "different mage")
    series = table(root, h["champions"], selection)
    series.update(selection=selection, growth=growth()[1])
    for (k, v), (f, n, checksum) in zip(series.items(), files, strict=True):
        require(
            f.split(".")[0] == k
            and n == len(v)
            and sha((root / f).read_bytes()) == checksum
            and [{q: str(u) for q, u in x.items()} for x in v] == data(root / f),
            "different " + k,
        )
    return len(series["scenarios"])


if __name__ == "__main__":
    args = list(map(Path, sys.argv[1:]))
    if len(args) == 3:
        publish(*args)
    else:
        print(verify(*args))
