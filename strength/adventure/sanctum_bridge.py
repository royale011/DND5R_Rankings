"""Audit the pairwise entrance to 19. No 19th-level objective is awarded here."""

import json
from collections import Counter, defaultdict

from strength.adventure import continuity_start as live
from strength.adventure import sanctuary_branch as target
from strength.adventure import sanctum_study as study
from strength.adventure.chain_catalog import require
from strength.adventure.field_profiles import packet_rows, stamp
from strength.adventure.validation import digest

if __package__:
    from . import sanctum_report as report
else:
    import sanctum_report as report

ROSTER = study.combat.PARTY
CONDITION = "4E.19/Ridge/breached/conditional-skirmish-v1"


def rolls(root):
    """The same independent published kit for both sides. Not a campaign recharge."""
    rev = json.loads(study.combat.FILE.read_bytes())["parents"]["reseal"]
    archived = report.route.ed.opened(root / "reseal" / rev)
    data = json.loads(archived["packet.json"])
    require(
        b"fighter.wind-=2;wizard.slots[0]--;wizard.used.add('recovery');"
        in archived["adventure/reseal.mjs"],
        "check independent entry again",
    )
    profiles = {v["profile"]["cls"]: v["profile"] for v in data["selections"].values()}
    (ref,) = packet_rows("Ref", 19, None)
    require(
        stamp(ref["profile"])
        == ref["digest"]
        == "a90242573dcdd4f73a634477095e4829976378a779a8ecd8c5cb3fad1420c6c6",
        "different reserve",
    )
    profiles["Ref"] = ref["profile"]
    sheets = {}
    for i, actor in enumerate(ROSTER):
        for name in (actor, "Ref"):
            v = profiles[name]
            require(v["level"] == 19 and v["cls"] == name, "not the 19th-level card")
            slots = list(v["slots"])
            if name == "Wizard":
                slots[0] -= 1
            sheets[i, name] = {
                "actor": name,
                "seat": i,
                "profile": digest(v),
                "edition": rev,
                "level": 19,
                "slots": slots,
                "hp": v["hp"],
                "goggles": True,
                "blade": 3 if i < 2 else 0,
                "wind": 2 if name == "Fighter" else 0,
                "recoveryUsed": name == "Wizard",
            }
    return sheets


def seats(slot):
    return tuple("Ref" if j == slot else n for j, n in enumerate(ROSTER))


def entry(sheets, slot, mode, seed):
    people = seats(slot)
    record = {
        "level": 19,
        "origin": "Carapace-Ridge",
        "condition": CONDITION,
        "seal": "breached",
        "ritualKnown": False,
        "roster": list(people),
        "grid": mode,
        "seed": seed,
        "second": 0,
        "paid": {n: digest(sheets[i, n]) for i, n in enumerate(people)},
    }
    return target.RidgeStart(
        live.Trace("4E", 19, people, mode, seed, 0, digest(record)), record, CONDITION
    )


def passage(mode, seed, slot, row, tail):
    # The direct door to the Cave after an early victory is a controlled branch.
    # If the party takes the other door, the unplayed itinerary stays open.
    status = row[0]
    unknown = target.Passage(
        target.Sanctuary(None, None, False, False, False, None), False
    )
    if status == "spoke":
        return target.Passage(
            target.Sanctuary(False, None, True, True, True, None), True
        )
    if not tail or not tail[1] or "phases" not in tail[1]:
        return unknown
    prep, out = tail
    valid = all(v[0] for v in out["phases"])
    if not valid:
        return unknown
    require(
        all(v[1:4] == out["phases"][0][1:4] for v in out["phases"]),
        "do not collapse different future states",
    )
    t, outcome = out["phases"][0][1:3]
    if status == "departed-empty":
        # Only a run with independently verified, identified tracks and the
        # same traveler actually at both checkpoints represents a bypass.
        if not all(report.witnessed(seed, prep, out, "phases", i) for i in range(5)):
            return unknown
        witness = next(c for c in out["tracks"][0] if c[-1] >= 16)
        proof = target.Trail(
            witness[0], "footprints", prep["seconds"], out["entry"], witness[1], t, True
        )
        return target.Passage(
            target.Sanctuary(False, None, False, True, False, True, proof), True
        )
    require(
        status == "theft"
        and prep["source"] == digest(row)
        and out["secret"]
        and all(outcome)
        and tuple(w["id"] for w in prep["crew"]) == seats(slot),
        "missing account",
    )
    paid = {
        "afterRescue": prep,
        "arrivals": out,
        "finalHp": outcome,
        "remainingSlots": out["remaining"],
        "flight": "theft",
        "crew": list(seats(slot)),
        "gear": "two-rapiers/four-goggles",
        "armorExpiry": 28800 - 3600,
        "wardEnded": True,
        "level": 18,
        "at": t,
    }
    # All witnessed continuous arrivals retain their own ledger, including
    # where the other crew has skipped and the independent exercise is used.
    require(t < paid["armorExpiry"], "expired before arrival")
    trace = live.Trace("4E", 18, seats(slot), mode, seed, t, digest(paid))
    return target.Passage(
        target.Sanctuary(True, True, False, False, False, True), False, trace, paid
    )


def compare(root, contacts, trail):
    sheets = rolls(root)
    _, arrivals = report.load_trail(trail)
    groups = defaultdict(Counter)
    tokens = defaultdict(list)
    for i in range(len(study.SEEDS)):
        seed, rows = report.route.source(contacts, i)
        pairs = {}
        for (policy, q), v in zip(report.route.CASES, rows, strict=True):
            if policy not in ("handoff", "escape-quarter"):
                continue
            mode, plan, sub = q.mode, q.plan, q.substitute
            key = mode, policy, plan
            leg = passage(
                mode, seed, sub, v, arrivals.get((mode, seed, policy, plan, sub, v[0]))
            )
            if sub == -1:
                pairs[key] = leg
                continue
            a = pairs[key]
            b = leg
            tag = key + (ROSTER[sub],)
            common = None
            if a.skipped or b.skipped:
                common = tuple(entry(sheets, s, mode, seed) for s in (-1, sub))
            decision = target.paired(a, b, seat=sub, common=common)
            carry = sum(o is not None for o in decision.campaign)
            require(
                (decision.route == "separate") == bool(common)
                and (decision.route != "carry" or carry == 2),
                "illegal start",
            )
            groups[tag].update(
                starts=1,
                recordsKept=carry,
                mixed=int(bool(common) and carry == 1),
                outsideSeal=int(a.state.followed or b.state.followed),
            )
            groups[tag][decision.route] += 1
            tokens[tag].append(
                [
                    seed,
                    decision.route,
                    [getattr(k, "witness", None) for k in decision.campaign],
                    [p.witness for p in decision.openings],
                ]
            )
    results = []
    for tag, v in sorted(groups.items()):
        require(
            v["carry"] + v["separate"] + v["pending"]
            == v["starts"]
            == len(study.SEEDS),
            "bad partition",
        )
        fields = (
            "starts",
            "recordsKept",
            "mixed",
            "outsideSeal",
            "carry",
            "separate",
            "pending",
        )
        results.append(
            {
                **dict(zip(("grid", "policy", "custody", "replace"), tag, strict=True)),
                **{k: v[k] for k in fields},
                "receipts": digest(tokens[tag]),
                "automaticCredit": 0,
                "rankEligible": False,
            }
        )
    return list(sheets.values()), results
