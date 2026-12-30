"""F2 paid Wish controls and a complete check of the pre-existing town replays."""

import argparse
import json
from collections import Counter, defaultdict
from pathlib import Path

from . import aftermath_evidence as old
from . import draw_report as archive
from . import frontier_crown_report as crown
from . import frontier_follow as study
from . import frontier_town_report as town
from . import grid_policy as grid
from .decision_trials import table
from .field_profiles import require
from .live_pilot import HERE, ROOT, sha, write
from .validation import digest, encode, verify_bundle

PUBLIC = ROOT / "docs/work-notes/adventure-policy-evidence/frontier-follow-20261215"


def raw(work, day):
    root = work / day
    label = study.label(day, False)
    marker = json.loads((root / "complete.json").read_bytes())
    require(
        (root / "design.json").read_bytes() == encode(label)
        and marker["label"] == digest(label)
        and all(
            (root / name).read_bytes() == b for name, b in study.scripts(day).items()
        ),
        "different extension",
    )
    versions = json.loads((root / "programs.json").read_bytes())
    for *_, key in versions:
        verify_bundle(work / "bases" / study.native.BASES[day][0] / key, key)
    rows = []
    for q, pin in zip(study.inputs(day, False), marker["records"], strict=True):
        row = study.draws.old.load(root / (digest(q) + ".json.gz"))
        require(digest(row) == pin, "broken history")
        rows.append(row)
    return versions, old.condense(day, rows), rows


def stress(e, r):
    value = e["strain"]
    (rolls,) = [
        faces
        for tag, faces in r["words"]
        if tag == ["turn", e["round"], "Wizard", 1, "other", "wish-stress", "Wizard", 0]
    ]
    d1, d2, raw = rolls
    result = 1 + raw * 100 // 2**32
    require(
        value
        == {
            "strength": 3,
            "days": [1 + d1 * 4 // 2**32, 1 + d2 * 4 // 2**32],
            "roll": result,
            "lost": result <= 33,
            "noFurtherSpells": True,
        },
        "unpaid Wish stress",
    )
    require(
        not any(
            p[3] == "Wizard" and p[0] >= e["at"] and p[4] != "Wish" for p in r["paid"]
        ),
        "cast again despite the declared rest",
    )


def cost(q, r):
    proofs = []
    paid = []
    stages = []
    cast = False
    require(q["option"] in study.REGIMES, "unregistered proposal")
    copy = q["option"] == "copy"
    deferred = False
    seen = False
    for event in r["events"]:
        k = event["kind"]
        if k not in ("reserve-Wish", "noticed-treatment"):
            continue
        require(
            q["option"] == "standby"
            and event["id"] == "Wizard"
            and "Mass Heal" in r["begin"]["prepared"][1]
            and r["begin"]["team"][1][7][8] > 0,
            "no declaration",
        )
        grid.consistent(event["feet"] <= 60, "unseen declaration")
        if k == "reserve-Wish":
            require(
                not seen
                and not deferred
                and event["owner"] == "Wizard"
                and event["slots"] == 1
                and not any(
                    p[1:4] == [event["round"], "Wizard", "Wizard"] and p[5] == 9
                    for p in r["paid"]
                ),
                "double assignment",
            )
            deferred = True
        else:
            require(
                event["owner"] == "Cleric"
                and event["from"] == "Cleric"
                and any(
                    x["round"] == event["round"]
                    and x["owner"] == "Cleric"
                    and x["kind"] in ("cast-interrupted", "heal")
                    and x["spell"] == "Mass Heal"
                    for x in r["events"]
                ),
                "unconfirmed assistance",
            )
            seen = True
    require(
        "Wish" in r["begin"]["prepared"][0] and r["begin"]["team"][0][7][8] == 1,
        "no prepared Wish",
    )
    for e in r["events"]:
        if e["kind"] != "wish-attempt":
            continue
        at, t = e["at"], e["round"]
        require(
            e["owner"] == e["id"] == "Wizard"
            and not cast
            and e["prior"] == 1
            and e["option"] == q["option"]
            and e["targets"][0] == crown.DRAGON,
            "wrong caster or target",
        )
        require(t not in stages, "double action")
        stages.append(t)
        if e["interrupted"]:
            require(
                not e["changes"] and e["remaining"] == 1 and not e["strain"],
                "interruption not honored",
            )
            continue
        cast = True
        require(
            e["remaining"] == 0
            and len(set(e["targets"])) == len(e["targets"])
            and (
                (copy and len(e["targets"]) == 1 and e["strain"] is None)
                or (not copy and "Wizard" in e["targets"] and e["strain"])
            ),
            "wrong spell choice",
        )
        for target, change in zip(e["targets"], e["changes"], strict=True):
            who, d, hp, maximum, delta, now = change
            cap = (
                222
                if who == crown.DRAGON
                else r["begin"]["team"][crown.PARTY.index(who)][2]
            )
            require(
                who == target
                and cap == maximum
                and 0 <= hp <= cap
                and delta == min(cap - hp, 70 if copy else cap)
                and hp + delta == now,
                "unearned healing",
            )
            grid.consistent(d % 5 == 0 and 0 <= d <= 60, "outside local sight")
        if not copy:
            stress(e, r)
        proofs.append(
            [
                t,
                "Wizard",
                "Wizard",
                "wish" if copy else "slot",
                "Heal" if copy else "Wish",
                6 if copy else 9,
                9,
                "main",
            ]
        )
        paid.append([at, t, "Wizard", "Wizard", "Wish", 9, "main"])
    require(
        proofs == r["wishPayments"]
        and paid == [p for p in r["paid"] if p[4] == "Wish"],
        "wrong spell ledger",
    )
    require(
        sum("wish-stress" in tag for tag, _ in r["words"]) == int(cast and not copy),
        "incorrect stress scope",
    )


def validate(day, versions, hist, rows):
    ref = {tuple(k): v for *k, v in versions}
    require(
        len(versions) == len(ref)
        and set(ref) == {study.address(q) for q in study.inputs(day, False)},
        "missing program",
    )
    pairs = {m: {} for m in grid.MODES}
    for q, row in zip(study.inputs(day, False), rows, strict=True):
        study.crown.validate(q, row, ref[study.address(q)])
        r = row["observation"]
        archive.verify_words(q, "separate", r["words"])
        k = (q["seed"], q["control"], q.get("option", q["plan"]), q.get("load", 0))
        require(k not in pairs[q["mode"]], "duplicate match")
        pairs[q["mode"]][k] = {**r, "request": q}

    def check(mode, k, r):
        if day == "2A":
            town.inspect(mode, k, r)
        else:
            crown.inspect(mode, k, r)
            if k != ("coverage",):
                cost(r["request"], r)

    return grid.choose(
        {m: {**v, ("coverage",): (hist[m], v)} for m, v in pairs.items()}, check
    )


def wish_table(rows, decision):
    baseline = archive.restore(crown.PUBLIC, "4A")[2]
    normal = [
        x
        for x in baseline
        if x["input"]["version"] == "both"
        and x["input"]["style"] == "regular"
        and x["input"]["block"] != "prior"
    ]
    require(len(normal) == 256, "missing ordinary choice")
    original = json.loads((crown.PUBLIC / "summary.json").read_bytes())["grid"]
    require(original == decision, "cannot mix grid batches")
    return paired_wish(normal, rows, decision, 32)


def paired_wish(normal, rows, decision, size):
    data = defaultdict(dict)
    starts = {}
    extra = (
        "attempts",
        "stopped",
        "paid",
        "stress",
        "lost",
        "wizardNinth",
        "clericNinth",
        "deferred",
        "noticed",
    )
    keys = (*crown.METRICS, *extra)
    journal = [
        [
            "mode",
            "block",
            "seed",
            "seat",
            "option",
            "round",
            "interrupted",
            "paid",
            "dragonHP",
            "restored",
            "endHP",
            "stress",
            "days",
            "lossRoll",
            "lost",
        ]
    ]
    trial = [["mode", "block", "seed", "seat", "option", "crew", *keys]]
    for x in normal + rows:
        q = x["input"]
        if q["mode"] in decision["quarantined"]:
            continue
        r = x["observation"]
        k = crown.key(q)
        require(starts.setdefault(k, r["begin"]) == r["begin"], "changed opening")
        seat = "Ref" if q["control"] else "Cleric"
        variant = q.get("option", "ordinary")
        code, evidence = crown.outcomes(q, r)
        choices = [e for e in r["events"] if e["kind"] == "wish-attempt"]
        for e in choices:
            price = e["strain"]
            journal.append(
                [
                    q["mode"],
                    q["block"],
                    q["seed"],
                    seat,
                    variant,
                    e["round"],
                    int(e["interrupted"]),
                    int(not e["interrupted"]),
                    *(
                        [e["changes"][0][j] for j in (2, 4, 5)]
                        if e["changes"]
                        else [None] * 3
                    ),
                    int(bool(price)),
                    *(
                        [sum(price["days"]), price["roll"], int(price["lost"])]
                        if price
                        else [None] * 3
                    ),
                ]
            )
        paid = [e for e in choices if not e["interrupted"]]
        strains = [e["strain"] for e in paid if e["strain"]]

        def ninth(id0, history=r):
            return sum(p[3] == id0 and p[5] == 9 for p in history["paid"])

        evidence.update(
            zip(
                extra,
                [
                    len(choices),
                    len(choices) - len(paid),
                    len(paid),
                    len(strains),
                    sum(e["lost"] for e in strains),
                    ninth("Wizard"),
                    ninth("Cleric"),
                    sum(e["kind"] == "reserve-Wish" for e in r["events"]),
                    sum(e["kind"] == "noticed-treatment" for e in r["events"]),
                ],
                strict=True,
            )
        )
        trial.append(
            [q["mode"], q["block"], q["seed"], seat, variant, code, *evidence.values()]
        )
        for block in (q["block"], "confirmation"):
            entry = data[q["mode"], block, seat, variant]
            require(q["seed"] not in entry, "duplicate")
            entry[q["seed"]] = evidence
    groups = [["mode", "block", "seat", "option", "n", *keys]]
    compare = [
        [
            "mode",
            "block",
            "option",
            "pairs",
            "ClericReceived",
            "RefReceived",
            "confirmedDifferencePct",
            "ClericChange",
            "RefChange",
            "taskLow",
            "taskHigh",
            "allSafeLowPct",
            "allSafeHighPct",
            "ClericStress",
            "RefStress",
        ]
    ]
    for tag, pack in sorted(data.items()):
        m, b, seat, v = tag
        n = len(pack)
        require(
            n == (2 * size if b == "confirmation" else size), "incomplete comparison"
        )
        a = sum((Counter(z) for z in pack.values()), Counter())
        groups.append([*tag, n, *[a[k] for k in keys]])
        if seat != "Cleric":
            continue
        others = [
            data[m, b, "Ref", v],
            data[m, b, seat, "ordinary"],
            data[m, b, "Ref", "ordinary"],
        ]
        require(all(p.keys() == pack.keys() for p in others), "missing counterfactual")
        other, c0, r0 = [
            sum((Counter(z) for z in p.values()), Counter()) for p in others
        ]
        compare.append(
            [
                m,
                b,
                v,
                n,
                a["received"],
                other["received"],
                100 * (a["received"] - other["received"]) / n,
                a["received"] - c0["received"],
                other["received"] - r0["received"],
                (a["taskLow"] - other["taskHigh"]) / n,
                (a["taskHigh"] - other["taskLow"]) / n,
                100 * (a["allSafeLow"] - other["allSafeHigh"]) / n,
                100 * (a["allSafeHigh"] - other["allSafeLow"]) / n,
                a["stress"],
                other["stress"],
            ]
        )
    return {
        "wish.csv": table(journal),
        "wizard.csv": table(trial),
        "groups.csv": table(groups),
        "net.csv": table(compare),
    }


def town_table(rows, decision):
    def key(q):
        return q["mode"], q["seed"], q["control"], q["plan"], q.get("load", 0)

    previous = {
        key(o["input"]): o["observation"]
        for o in archive.restore(study.street.PUBLIC, "2A")[2]
    }
    require(len(previous) == 328, "incomplete return history")

    def measures(r):
        return (
            sum(t[2] == "south-safe" and not t[4] for t in r["arriving"]),
            sum(e["action"] == "visible-return" for e in r["events"]),
            sum(e["action"] == "carried-resident" for e in r["events"]),
        )

    def outcome(t):
        return tuple(
            t[k]
            for k in (
                "end",
                "loc",
                "fragment",
                "escaped",
                "received",
                "now",
                "arriving",
                "paid",
                "gap",
                "finished",
            )
        )

    labels = ["Arrivals", "Returns", "Carried", "Party"]
    report = [
        [
            "mode",
            "seed",
            "control",
            "plan",
            "load",
            *[p + k for p in ("old", "new") for k in labels],
            "changed",
            "changedPartyRecord",
            "changedResidentRecord",
            "changedPayment",
            "changedPartyStatus",
            "residentsLow",
            "residentsHigh",
            "crewSafeLow",
            "crewSafeHigh",
        ]
    ]
    trips = [
        ["mode", "seed", "control", "plan", "load", "at", "actor", "target", "event"]
    ]
    for x in rows:
        q = x["input"]
        prior = previous.pop(key(q))
        if q["mode"] in decision["quarantined"]:
            continue
        r = x["observation"]
        require(prior["begin"] == r["begin"], "different inhabitants")
        before = town.crew.observation(q, prior)[0]
        bounds, after, _ = town.bounds(q, r)
        report.append(
            [
                *key(q),
                *measures(prior),
                before,
                *measures(r),
                after,
                int(outcome(prior) != outcome(r)),
                int(prior["end"] != r["end"]),
                int(prior["arriving"] != r["arriving"]),
                int(prior["paid"] != r["paid"]),
                int(before != after),
                *bounds["residents"],
                *bounds["together"],
            ]
        )
        for e in r["events"]:
            if e["action"] in ("visible-return", "carried-resident", "aid-set-down"):
                trips.append(
                    [
                        *key(q),
                        e["at"],
                        e.get("carrier", e.get("actorId", e.get("id"))),
                        e.get("target", e.get("id", "")),
                        e["action"],
                    ]
                )
    require(not previous, "dropped earlier route")
    return {"street.csv": table(report), "returns.csv": table(trips)}


def render(studies):
    data = {}
    decisions = {}
    counts = {}
    for day in study.DAYS:
        bundle = studies[day]
        decision = validate(day, *bundle)
        decisions[day] = decision
        counts[day] = len(bundle[2])
        data.update(archive.pack(day, *bundle))
        data[day + "-design.json"] = encode(study.label(day, False))
        data.update((wish_table if day == "4A" else town_table)(bundle[2], decision))
    summary = {
        "rankEligible": False,
        "decisions": decisions,
        "counts": counts,
        "codes": {
            k: sha((HERE / k).read_bytes())
            for k in (
                "frontier_follow_report.py",
                "frontier_crown_report.py",
                "frontier_town_report.py",
                "draw_report.py",
                "grid_policy.py",
            )
        },
        "files": {n: sha(v) for n, v in data.items()},
    }
    data["summary.json"] = encode(summary)
    return data


def verify(root=PUBLIC):
    data = render({day: archive.restore(root, day) for day in study.DAYS})
    require(
        set(data) == {p.name for p in root.iterdir()}
        and all((root / k).read_bytes() == v for k, v in data.items()),
        "supplement mismatch",
    )
    return json.loads(data["summary.json"])


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--generate", nargs=2, type=Path)
    p.add_argument("--verify", type=Path, default=PUBLIC)
    a = p.parse_args()
    if a.generate:
        work, where = a.generate
        require(
            not where.exists() and not where.resolve().is_relative_to(ROOT),
            "external path required",
        )
        data = render({day: raw(work, day) for day in study.DAYS})
        for k, v in data.items():
            write(where / k, v)
        result = json.loads(data["summary.json"])
    else:
        result = verify(a.verify)
    print(result["counts"], result["decisions"])
