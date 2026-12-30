"""Pair like-for-like 1B routes. No grade from an unresolved casualty or a treatment arm."""

import csv
import json
import sys
from collections import Counter, defaultdict
from pathlib import Path
from statistics import fmean

from strength.adventure import seagrow_rescue as trial
from strength.adventure import survival_score as life
from strength.adventure.departure.routine_runner import load, save
from strength.adventure.field_profiles import require
from strength.adventure.live_pilot import sha
from strength.storage import ROOT

HERE = Path(__file__).parent
NAMES = ("seat", "cleric", "warlock", "rogue")
FACES = ("self", "allies", "survival", "together")
FILES = (
    "seagrow_rescue.py",
    "seagrow_response.mjs",
    "fungi_retreat.mjs",
    "fungi_retreat.inc",
    "fungi_rescue_rules.json",
    "burden_move.mjs",
    "ordinary_seat.mjs",
    "survival_score.py",
    "burden_sheets.py",
)
FROZEN = "c29b58efeda1c0fe2f4363886ef78e9e336ccfb94c080787982ce761abcb403d"


EXPECTED = {
    "reference": "63aa7cef00f78c8c206a06dbdeb3273b8ea5e4551f0b2c69bc39e9686a7c8d78",
    "regular": "c49d2108140b82cf5a77dd7e0b41a7ac2fe2571a594d4fcbf4803727a12322ea",
    "translation": "82e6f2151b49e95e21e5ecad028ffffac9f4ab92689d56c333ef9ef045e8111b",
}


def key(x):
    return (x["index"], x["key"], x["condition"], x["response"])


def control_key(x):
    return (x["seed"], x["part"], x["geometry"], x["policy"], x["response"], x["condition"])


def gift(row):
    """The gift belongs to its own exchange, before the party's trip home."""
    return row["received"] is not None


def check(r):
    require(not r.get("error") and r["verified"] and 0 < r["rounds"] <= 96, "execution incomplete")
    require(len(r["hp"]) == len(r["positions"]) == len(r["points"]) == 4, "wrong roster")
    s, b = r["status"], r["endState"]
    require(len(s) == len(b) == 4 and not set(b) - set("ASD") and not set(s) - set("ASDU"), "unknown states")
    require(r["vent"] == (r["opened"] is not None), "do not conflate arrival and work")
    require(all((x == "D") == (y == "D") for x, y in zip(s, b)), "postcombat death without event")
    require(r["first"] is None or r["opened"] is not None and r["first"] >= r["opened"], "early exit")
    require(bool(r["moves"]) or not r["tows"], "missing movement")
    require(not r["tows"] or r["held"], "no grapple")
    require(
        r["refBow"] <= 20
        and r["arrows"] <= 20
        and (r["key"] == "reference" or not (r["refBlade"] or r["refBow"])),
        "invalid weapons",
    )
    require(r["key"] == "regular" or r["missiles"] == 0, "day prep")
    require(r["key"] != "reference" or not r["armor"] and r["charge"][0] == 0, "control borrowed a spell")
    require(
        r["response"] != "clear"
        or not (r["first"] or r["moves"] or r["held"] or r["disengage"] or r["dash"]),
        "changed control",
    )
    require(type(r["safe"]) is bool, "invalid home record")
    if gift(r):
        require(
            r["opened"] is not None
            and r["received"] == 64800
            and r["pressure"] == 0
            and r["clock"] >= r["received"],
            "unconfirmed gift",
        )
    if r["safe"]:
        require(
            r["opened"] is not None
            and r["received"] == 64800
            and r["pressure"] == 0
            and type(r["delivered"]) is int
            and r["delivered"] > r["received"]
            and r["delivered"] == r["clock"]
            and "A" in s
            and all(
                (m == "D" or m == "A" and pos == "dragons-rest" and hp > 0)
                for m, pos, hp in zip(s, r["positions"], r["hp"])
            ),
            "unbound return",
        )
        require(
            not r["active"] or r["released"] and (r["snakeStops"] or "fire-snake" not in r["active"]),
            "pursuer still active",
        )
    else:
        require(r["delivered"] is None and "A" not in s, "unclassified partial delivery")
    if r["released"]:
        require(
            all(state == "D" or p[0] <= -20 + 1e-7 for state, p in zip(s, r["points"])), "left patient behind"
        )
    require(not r["snakeStops"] or not r["snake"], "snake followed beyond room")
    require(r["moves"] >= len(r["tows"]) == r["payments"]["towSegments"], "lost movement")
    require(r["payments"]["spent"] == r["dash"] + r["disengage"] + len(r["held"]), "lost action cost")
    require(len(r["payments"]["touchedBy"]) == r["heals"], "lost spell target")
    require(r["key"] == "reference" or not r["refBow"], "weapon transfer")
    if r["bladeMoves"]:
        require(r["arrows"] == 20 or r["refBow"] == 20, "early blade fallback")
    for actor, patient in r["payments"]["carryPast"]:
        require(
            actor != patient
            and patient in r["hauled"]
            and any(a == actor and b == patient for a, b, _ in r["held"]),
            "not the original carrier",
        )
    require(not r["tows"] or r["payments"]["towFeet"] > 0, "empty tow")
    return r


def verify(rows, repeat=False):
    require(sha(trial.RAW.read_bytes()) == FROZEN, "changed upstream evidence")
    ids = {key(r): r for r in (trial.fresh() if repeat else trial.scenarios())}
    require(
        len(rows) == len(ids) == len(set(map(key, rows))) and set(ids) == set(map(key, rows)),
        "missing or duplicate participant",
    )
    old = {r["index"]: r["outcome"] for r in load(trial.RAW)["results"]}
    prefixes = {}
    for r in rows:
        require(all(r.get(k) == v for k, v in ids[key(r)].items()), "unmatched setting")
        check(r)
        if r["condition"] != "untrained":
            v = (r["prefix"], r["opened"], r["openedHp"], r["slotsAtOpen"], r["deathAtOpen"])
            require(prefixes.setdefault(key(r)[:2], v) == v, "different prefix before vent")
        if not repeat and r["response"] == "clear" and r["key"] != "reference":
            prev = old[r["index"]]
            require(
                all(
                    r[k] == prev[k]
                    for k in ("rounds", "verified", "opened", "active", "received", "delivered")
                )
                and r["hp"] == [a["hp"] for a in prev["hp"]]
                and [k == "D" for k in r["status"]] == [a["dead"] for a in prev["hp"]]
                and r["arrows"] == prev["shots"]
                and r["clock"] == prev["at"],
                "failed historical control",
            )
    return prefixes


def observations(x):
    # At the moment the fight stops a stable, unconscious party member is
    # living. Their later survival is still an interval, not a confirmed exit.
    now = life.facts(NAMES, x["endState"].replace("S", "A"), [None] * 4, NAMES[0])
    last = life.facts(
        NAMES, x["status"], [True if c == "A" else False if c == "D" else None for c in x["status"]], NAMES[0]
    )
    values = dict(
        gift=int(gift(x)),
        allHome=int(x["status"] == "AAAA"),
        exited=x["status"].count("A") / 4,
        allDead=int(x["status"] == "DDDD"),
        uncertain=int("S" in x["status"] or "U" in x["status"]),
        downAtOpen=int(already_down(x)),
        withDrag=int(bool(x["tows"])),
        movedPatient=int(bool(x["hauled"])),
        crossedWithPatientAndGift=int(gift(x) and bool(x["hauled"])),
        wokeOnRoute=int(x["safe"] and x["woke"] > 0),
        returnedForAlly=int(x["safe"] and x["returned"] > 0),
        multiCarrierHome=int(x["safe"] and len({z[0] for z in x["tows"]}) > 1),
        stableAway=int(not x["safe"] and any(x["escapedBefore"])),
        clearAir=int(x["opened"] is not None),
        peersHome=x["status"][1:].count("A") / 3,
        seatHome=int(x["status"][0] == "A"),
    )
    scores = {k: 100 * v for k, v in values.items()}
    for k in FACES:
        scores[k] = float(now[k][0])
        scores[k + "Low"], scores[k + "High"] = map(float, last[k])
    return scores


def already_down(r):
    return r["openedHp"] is not None and any(
        not dead and hp == 0 for hp, dead in zip(r["openedHp"], r["deathAtOpen"])
    )


def summarize(xs, fields):
    rows = [observations(x) for x in xs]
    metrics = {k: fmean(x[k] for x in rows) for k in rows[0]}
    totals = dict(
        gifts=sum(gift(x) for x in xs),
        handedToTarak=sum(x["delivered"] is not None for x in xs),
        returnedAll=sum(x["status"] == "AAAA" for x in xs),
        lost=sum(x["status"].count("D") for x in xs),
        pending=sum(int(bool(set(x["status"]) & set("SU"))) for x in xs),
        drags=sum(bool(x["tows"]) for x in xs),
        crossed=sum(bool(x["hauled"]) for x in xs),
        wentBack=sum(bool(x["returned"]) for x in xs),
        dashes=sum(x["dash"] for x in xs),
        disengages=sum(x["disengage"] for x in xs),
        cunningUses=sum(x["cunning"] for x in xs),
        words=sum(x["heals"] for x in xs),
        pursued=sum(bool(x["snake"]) for x in xs),
    )
    return dict(**fields, n=len(xs), **totals, **metrics)


def splits(rows):
    for r in rows:
        for tag in ("both", "batch" + str(r["part"]), r["geometry"], r["policy"]):
            yield (r["key"], r["condition"], r["response"], tag), r


def absolute(rows):
    out = defaultdict(list)
    for k, r in splits(rows):
        out[k].append(r)
    return [
        summarize(group, dict(role=a, condition=b, mode=c, slice=d))
        for (a, b, c, d), group in sorted(out.items())
    ]


def compare(rows):
    refs = {control_key(x): x for x in rows if x["key"] == "reference"}
    require(len(refs) == sum(x["key"] == "reference" for x in rows), "duplicate control")
    groups = defaultdict(list)
    for k, r in splits(rows):
        if r["key"] == "reference":
            continue
        reference = refs[control_key(r)]
        require(reference["part"] == r["part"] and not reference["armor"], "wrong control")
        groups[k].append((r, reference))
    output = []
    for (role, condition, mode, tag), pairs in sorted(groups.items()):
        a, b = [summarize(list(g), {}) for g in zip(*pairs)]
        require(
            len({key(y) for _, y in pairs}) * 2 == len(pairs),
            "reference must be shared only between the armor arms",
        )
        row = dict(
            role=role, condition=condition, mode=mode, slice=tag, n=len(pairs), uniqueRef=len(pairs) // 2
        )
        for f in (*FACES, "gift", "seatHome", "peersHome", "exited", "allHome", "clearAir"):
            row[f + "Party"] = a[f]
            row[f + "Ref"] = b[f]
            row[f + "Gain"] = a[f] - b[f]
            if f in FACES:
                row[f + "Floor"] = a[f + "Low"] - b[f + "High"]
                row[f + "Ceiling"] = a[f + "High"] - b[f + "Low"]
        output.append(row)
    return output


def choices(rows):
    # Compare predetermined policies, never the best outcome per seed. Stratify
    # on what was true at shattering, not on post-policy casualties.
    initial = {(x["index"], x["key"]): x for x in rows if x["response"] == "clear"}
    groups = defaultdict(list)
    for r in rows:
        if r["condition"] != "primary" or r["response"] == "clear":
            continue
        earlier = initial[r["index"], r["key"]]
        strata = ["all", "batch" + str(r["part"]), r["policy"], r["geometry"]]
        strata.append("not-open" if r["opened"] is None else "down" if already_down(r) else "others")
        for tag in strata:
            groups[r["key"], r["response"], tag].append((earlier, r))
    out = []
    for (role, mode, tag), pairs in sorted(groups.items()):

        def diff(p):
            a, b = p
            return (int(gift(b)) - int(gift(a)), a["status"].count("D") - b["status"].count("D"))

        delta = [diff(p) for p in pairs]
        out.append(
            dict(
                role=role,
                mode=mode,
                slice=tag,
                n=len(pairs),
                moreGifts=sum(x == 1 for x, _ in delta),
                fewerGifts=sum(x == -1 for x, _ in delta),
                moreLiving=sum(y > 0 for _, y in delta),
                fewerLiving=sum(y < 0 for _, y in delta),
                netLiving=sum(y for _, y in delta),
                giftAtCost=sum(x > 0 and y < 0 for x, y in delta),
                lostGiftMoreLiving=sum(x < 0 and y > 0 for x, y in delta),
                moreReturned=sum(b["status"].count("A") > a["status"].count("A") for a, b in pairs),
                fewerReturned=sum(b["status"].count("A") < a["status"].count("A") for a, b in pairs),
                allBefore=sum(a["status"] == "AAAA" for a, b in pairs),
                allAfter=sum(b["status"] == "AAAA" for a, b in pairs),
                retained=sum(gift(a) and gift(b) for a, b in pairs),
                firstBefore=sum(gift(a) for a, b in pairs),
                after=sum(gift(b) for a, b in pairs),
            )
        )
    return out


def sensitive(rows):
    primary = {
        (x["index"], x["key"]): x for x in rows if x["response"] == "normal" and x["condition"] == "primary"
    }
    groups = defaultdict(list)
    for x in rows:
        if x["condition"] == "primary":
            continue
        p = primary[x["index"], x["key"]]
        for tag in ("both", "batch" + str(x["part"])):
            groups[x["key"], x["condition"], tag].append((p, x))
    out = []
    for (role, cond, tag), pairs in sorted(groups.items()):
        out.append(
            dict(
                role=role,
                condition=cond,
                slice=tag,
                n=len(pairs),
                giftsBefore=sum(gift(p) for p, _ in pairs),
                giftsAfter=sum(gift(t) for _, t in pairs),
                allBefore=sum(p["status"] == "AAAA" for p, _ in pairs),
                allAfter=sum(t["status"] == "AAAA" for _, t in pairs),
                deathsBefore=sum(p["status"].count("D") for p, _ in pairs),
                deathsAfter=sum(t["status"].count("D") for _, t in pairs),
                towedBefore=sum(bool(p["tows"]) for p, _ in pairs),
                towedAfter=sum(bool(t["tows"]) for _, t in pairs),
                pastBefore=sum(bool(p["hauled"]) for p, _ in pairs),
                pastAfter=sum(bool(t["hauled"]) for _, t in pairs),
            )
        )
    return out


def direction(paired, rows):
    """Change policy OR one condition. Always compare the identical openings."""
    out = []

    def add(a, b, src, dst):
        require((a["role"], a["slice"], a["n"]) == (b["role"], b["slice"], b["n"]), "incomplete contrast")
        for f in ("gift", "seatHome", "peersHome", "exited", "allHome", *FACES):
            d, e, g = (b[f + k] - a[f + k] for k in ("Party", "Ref", "Gain"))
            require(abs(d - e - g) < 1e-8, "wrong matched baseline")
            out.append(
                dict(
                    role=a["role"],
                    start=src,
                    mode=dst,
                    slice=a["slice"],
                    measure=f,
                    n=a["n"],
                    partyBefore=a[f + "Party"],
                    partyAfter=b[f + "Party"],
                    controlBefore=a[f + "Ref"],
                    controlAfter=b[f + "Ref"],
                    marginBefore=a[f + "Gain"],
                    marginAfter=b[f + "Gain"],
                    partyChange=d,
                    controlChange=e,
                    marginChange=g,
                    opposed=d * g < 0 and min(abs(d), abs(g)) > 1e-8,
                )
            )

    normal = {
        (r["index"], r["key"]): r for r in rows if r["condition"] == "primary" and r["response"] == "normal"
    }

    def index(rs):
        return {(x["role"], x["slice"]): x for x in rs}

    modes = {
        m: index([p for p in paired if p["condition"] == "primary" and p["mode"] == m])
        for m in ("clear", "cover", "normal", "pull")
    }
    for i, (m, left) in enumerate(modes.items()):
        for other in list(modes)[i + 1 :]:
            for k, a in left.items():
                add(a, modes[other][k], m, other)
    for label in ("limit", "room", "untrained"):
        arm = [r for r in rows if r["condition"] == label]
        if not arm:
            continue
        if label == "untrained":
            # A different weapon qualification changes only the substitute.
            left = modes["normal"]
            right = index(
                compare(
                    [{**x, "condition": "primary"} for x in arm]
                    + [r for r in normal.values() if r["key"] != "reference"]
                )
            )
        else:
            left = index(compare([normal[x["index"], x["key"]] for x in arm]))
            right = index([p for p in paired if p["condition"] == label])
        for k, a in left.items():
            add(a, right[k], "normal", label)
    return out


def competition(rows):
    """Compare pre-declared policies at identical starts, including ambiguous costs."""
    by_arm = defaultdict(dict)
    for r in rows:
        if r["condition"] == "primary":
            by_arm[r["key"], r["index"]][r["response"]] = r
    by_role = defaultdict(list)
    for (role, _), arms in by_arm.items():
        require(set(arms) == set(trial.MODES), "incomplete decision profile")
        start = arms["clear"]
        if start["opened"] is None:
            continue
        for split in (
            "opened",
            "down" if already_down(start) else "standing",
            "early" if start["policy"] == "rush" else "sweep",
        ):
            by_role[role, split].append(arms)
    result = []
    for (role, split), arms in sorted(by_role.items()):
        for other in ("normal", "cover", "clear"):
            outcomes = Counter()
            for a in arms:
                base, test = a["pull"], a[other]
                delta = int(gift(test)) - int(gift(base))
                lives = base["status"].count("D") - test["status"].count("D")
                outcomes[delta, (lives > 0) - (lives < 0)] += 1
            result.append(
                dict(
                    role=role,
                    slice=split,
                    other=other,
                    comparedWith="pull",
                    n=len(arms),
                    **{
                        f"gift{g}Life{h}": outcomes[i, j]
                        for i, g in enumerate(("Less", "Same", "More"), -1)
                        for j, h in enumerate(("Less", "Same", "More"), -1)
                    },
                )
            )
    return result


def opening_checks(rows):
    group = defaultdict(dict)
    for x in rows:
        if x["condition"] == "primary":
            k = (x["key"], x["part"], x["seed"], x["response"])
            uid = x["geometry"], x["policy"], x["armor"]
            require(uid not in group[k], "duplicate starting condition")
            group[k][uid] = x
    result = []
    for (role, batch, seed, mode), xs in sorted(group.items()):
        if role == "reference":
            continue
        counter = group["reference", batch, seed, mode]
        require(len(xs) == 8 and len(counter) == 4, "missing paired seed comparison")

        def values(rs):
            v = list(rs.values())
            return (
                sum(gift(x) for x in v) / len(v),
                sum(4 - x["status"].count("D") for x in v) / len(v) / 4,
                sum(x["status"][0] != "D" for x in v) / len(v),
                sum(3 - x["status"][1:].count("D") for x in v) / len(v) / 3,
                sum(x["status"] == "AAAA" for x in v) / len(v),
            )

        terms = [100 * (x - y) for x, y in zip(values(xs), values(counter))]
        require(abs(terms[1] - (terms[2] + 3 * terms[3]) / 4) < 1e-8, "survival ledger imbalance")
        result.append(
            dict(
                role=role,
                batch=batch,
                seed=seed,
                mode=mode,
                **dict(zip(("gift", "life", "seat", "peers", "allHome"), terms)),
            )
        )
    return result


def attribution(rows):
    # What happened after an actual attempt, with the original four IDs.
    # A relayed patient need not survive. Do not treat these counts as scores.
    group = defaultdict(list)
    for x in rows:
        if x["condition"] != "primary":
            continue
        for i in range(4):
            group[x["key"], x["response"], i].append(x)
    out = []
    for (role, mode, i), xs in sorted(group.items()):
        name = ("wizard", "cleric", "warlock", "rogue")[i]

        def helped(x, name=name):
            return {patient for actor, patient in x["payments"]["carryPast"] if actor == name}

        def reached(x):
            return {p for a, p in x["payments"]["carryPast"]}

        out.append(
            dict(
                role=role,
                mode=mode,
                actor=(role if not i else name),
                trials=len(xs),
                paidHolds=sum(sum(grab[0] == name for grab in x["held"]) for x in xs),
                towIn=sum(any(move[0] == name for move in x["tows"]) for x in xs),
                deliveredPatientToLine=sum(bool(helped(x)) for x in xs),
                broughtHomeWithOwnPatient=sum(
                    x["safe"]
                    and any(
                        x["status"][("wizard", "cleric", "warlock", "rogue").index(t)] == "A"
                        for t in helped(x)
                    )
                    for x in xs
                ),
                patientAtLine=sum(name in reached(x) for x in xs),
                casualtyHome=sum(x["safe"] and name in reached(x) and x["status"][i] == "A" for x in xs),
                healedAtLeastOnce=sum(name in x["payments"]["touchedBy"] for x in xs),
                openedWithSlot=sum(sum(x["slotsAtOpen"][i : i + 1]) > 0 for x in xs),
                slotsAtOpen=sum(sum(x["slotsAtOpen"][i : i + 1]) for x in xs),
                slotsAtEndSameCases=sum(x["charge"][i] for x in xs if x["opened"] is not None),
                deaths=sum(x["status"][i] == "D" for x in xs),
                home=sum(x["status"][i] == "A" for x in xs),
            )
        )
    return out


def export(out, raw):
    require(not out.resolve().is_relative_to(ROOT), "new external destination only")
    out.mkdir()
    rows = raw["rows"]
    require(not raw["rankEligible"] and set(raw["paths"]) == set(trial.ROLES), "experimental records only")
    require(
        len(set(raw["paths"].values())) == 3 and all(len(k) == 64 for k in raw["paths"].values()),
        "invalid editions",
    )
    require(raw["rules"] == trial.rules(), "different rules")
    for k, h in raw["sources"].items():
        require(k in FILES and sha((HERE / k).read_bytes()) == h, "input drift: " + k)
    require(set(FILES) == raw["sources"].keys(), "partial source list")
    repeat = raw["repeat"]
    require(type(repeat) is bool, "wrong batch")
    require(raw["paths"] == EXPECTED, "unexpected runtime edition")
    n = verify(rows, repeat)
    paired = compare(rows)
    products = {
        "cohorts": absolute(rows),
        "margins": paired,
        "switches": choices(rows),
        "conditions": sensitive(rows),
        "direction": direction(paired, rows),
        "priority": competition(rows),
        "seeds": opening_checks(rows),
        "roles": attribution(rows),
    }
    if repeat:
        require(not products.pop("conditions"), "mixed scenarios")
    for name, table in products.items():
        with (out / (name + ".csv")).open("w", encoding="utf-8-sig", newline="") as f:
            writer = csv.DictWriter(f, fieldnames=list(table[0]), lineterminator="\n")
            writer.writeheader()
            for r in table:
                writer.writerow({k: round(x, 8) if type(x) is float else x for k, x in r.items()})
    report = dict(
        rankEligible=False,
        repeat=repeat,
        matchedArmInputs=len(n),
        historicalControl=FROZEN,
        driver=sha(Path(__file__).read_bytes()),
        observations=sha(trial.encode(raw)),
        subjects=dict(Counter(x["key"] for x in rows)),
        modes=dict(Counter(x["response"] for x in rows)),
        reading="confirmed gift, post-fight life, verified home and open bounds kept distinct",
        scoresWritten=False,
        rows=len(rows),
        seedCount=len({x["seed"] for x in rows}),
        files={p.name: sha(p.read_bytes()) for p in sorted(out.glob("*.csv"))},
    )
    report["upstream"] = {
        str(f.relative_to(ROOT)): sha(f.read_bytes()) for f in [trial.RAW, trial.seagrow_check.INPUT]
    }
    (out / "report.json").write_text(json.dumps(report, sort_keys=True, indent=2, ensure_ascii=False) + "\n")
    return report


def collect(folder, out):
    require(not folder.resolve().is_relative_to(ROOT), "read from an external workspace")
    paths = json.loads((folder / "folders.json").read_bytes())
    for n in paths.values():
        trial.field_edition.verify(folder / n)
    rows = sorted(
        [json.loads(s) for p in folder.glob("cases-*.jsonl") for s in p.read_text().splitlines()], key=key
    )
    raw = dict(
        repeat=len(rows) == 2560,
        rankEligible=False,
        paths=paths,
        rules=trial.rules(),
        rows=rows,
        sources={k: sha((HERE / k).read_bytes()) for k in FILES},
    )
    report = export(out, raw)
    save(out / "trials.json.gz", raw)
    return report


if __name__ == "__main__":
    root, out = (Path(s).resolve() for s in sys.argv[1:3])
    report = export(out, load(root)) if root.is_file() else collect(root, out)
    print(report["rows"], report["matchedArmInputs"])
