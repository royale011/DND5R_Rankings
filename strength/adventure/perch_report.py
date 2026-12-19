"""A continuation, a support comparison, and a separate common-information control."""

import argparse
import json
from collections import Counter, defaultdict
from pathlib import Path

from . import grid_policy as grid
from . import perch_audit as audit
from . import perch_dice as dice
from . import perch_ledger as ledger
from .field_profiles import require
from .live_pilot import HERE, ROOT, sha, write
from .receipt_report import csv
from .validation import digest, encode

PUBLIC = ledger.PUBLIC


def sources():
    observed = {}
    for book in ("src", "cn"):
        root = ROOT / f"5etools-{book}" / "data"

        def get(p, tag, root=root):
            return json.loads((root / (p + ".json")).read_bytes())[tag]

        monsters = get("bestiary/bestiary-xmm", "monster")
        spells = get("spells/spells-xphb", "spell")
        states = get("conditionsdiseases", "condition")
        rooms = get("adventure/adventure-drde-bts", "adventureData")[0]["data"][1][
            "entries"
        ]
        conditions = [states[i] for i in (13, 15, 23, 29)]
        if book == "src":
            require(
                all(x["source"] == "XPHB" for x in conditions)
                and "whatever you're holding" in str(states[29])
                and "half your" in str(states[23])
                and "Initiative" in str(states[15])
                and monsters[5]["hp"]["average"] == 195
                and monsters[114]["speed"]["fly"] == 30
                and spells[99]["range"]["distance"]["amount"] == 500,
                "revisit the rules",
            )
        observed[book] = [
            digest(s)
            for s in (
                *conditions,
                monsters[5],
                monsters[114],
                spells[99],
                spells[200],
                spells[217],
                rooms[7]["entries"][6]["entries"][13],
                rooms[8],
            )
        ]
    return observed


def read(work):
    index, rows = ledger.read(work)
    supplemental, extra = ledger.pickup_data(work / "floor")
    roll, series = dice.read(work / "repeat")
    return {
        "index": index,
        "supplement": supplemental,
        "rules": sources(),
        "pairing": roll,
    }, dict(rows, floor=extra, repeat=series)


def parse(path):
    return (
        json.loads((path / "inputs.json").read_bytes()),
        {
            k: list(map(json.loads, (path / (k + ".jsonl")).read_bytes().splitlines()))
            for k in (*ledger.PHASES, "floor", "repeat")
        },
    )


def datasets(meta, rows):
    require(meta["rules"] == sources(), "different sources")
    pre = {phase: rows[phase] for phase in ledger.PHASES}
    extras = ledger.replacement(meta["index"], pre, (meta["supplement"], rows["floor"]))
    result = {m: {} for m in grid.MODES}
    for mode, key, q, row in ledger.unpack(meta["index"], pre):
        require(key not in result[mode], "different worlds share an identifier")
        result[mode][key] = (q, row, extras.pop((mode, *key), None))
    require(not extras, "missing first attempt")
    return result


def review(mode, key, data):
    if data is None:
        return
    q, earlier, again = data
    audit.check(mode, key, q, earlier)
    if again is None:
        return
    audit.check(mode, key, q, again)
    a, b = earlier["after"], again["after"]
    if a == b:
        return
    token = next(
        (
            i
            for i, t in enumerate(b["actions"])
            if t[0] == audit.W and t[2] == "take" and t[6] == audit.D
        ),
        None,
    )
    require(
        token is not None
        and a["actions"][:token] == b["actions"][:token]
        and a["initial"] == b["initial"],
        "changed before pickup",
    )
    move = b["actions"][token]
    require(
        move[3] == "free"
        and any(
            v[0] <= move[4] and v[3] == audit.SPOT and audit.D in v[4]
            for v in b["falls"]
        )
        and move[-1] == [[audit.D, audit.SPOT, audit.SPOT, None, audit.W]],
        "no recoverable sapphire",
    )


def case(mode, key, entry):
    arm, policy, ref, seed = key
    q, initial, additional = entry
    state = additional or initial
    before = state["prior"]
    obs = before["last"]
    z = state["after"]
    status = z["stage"] if z else obs["stage"]
    contact = bool(z)
    boarding = (z or {}).get("assistance", {})
    mission = boarding.get("rejoin", {}).get("mission") or {}
    tracked = (z or {}).get("record", {})
    battle = tracked.get("combat", {})
    calls = boarding.get("rejoin", {}).get("ledger", [])
    trips = [t for t in calls if t["key"] == "jump"]
    placements = (z or {}).get("end", {}).get("people", [])
    alerts = status == "shore-alert"
    dead = sum(v[3] for v in placements)
    pending = sum(v[1] not in audit.HOME and not v[3] for v in placements)
    expires = before["log"]["veil"]["until"]
    events = z["actions"] if z else obs["completed"]
    actions = [e[2] for e in events]
    leave = [
        t[4]
        for t in events
        if t[2] == "journey" and (t[0] in (audit.H, audit.W, audit.G, audit.B))
    ]
    paid = 0
    if z:
        for _, _, _, _, b, a in z["debits"]:
            for x, y in zip(b, a, strict=True):
                paid += x - y
        paid += len(tracked["shields"])
    stats = {
        "cases": 1,
        "engaged": int(contact),
        "shore": int(alerts),
        "installed": int(status == "installed"),
        "withdrawn": int(status == "withdrawn"),
        "incomplete": int(status in ("lair", "split", "couriers", "night")),
        "taken": int("take" in actions),
        "fallen": int(any(audit.D in v[4] for v in z["falls"]) if z else 0),
        "rose": int("perch-rise" in actions),
        "retrieved": int(any(v[0] == audit.W and v[2] == "take" for v in events)),
        "safe": 0 if alerts else 4 - dead - pending,
        "dead": dead,
        "unconfirmed": 4 if alerts else pending,
        "wizardEntered": int(bool(trips)),
        "secondTrip": int(bool(mission.get("again"))),
        "wizardDoors": len(trips),
        "wizardFourth": sum(t["rank"] == 4 for t in trips),
        "wizardFifth": sum(t["rank"] == 5 for t in trips),
        "shield": len(tracked.get("shields", [])),
        "bardDoors": actions.count("cast:Dimension Door"),
        "afterContactSlots": paid,
        "dragon": int(battle.get("slain", False)),
        "cleared": int(battle.get("victory", False)),
    }
    require(
        stats["installed"] + stats["incomplete"] + stats["withdrawn"] + stats["shore"]
        == 1,
        "unreported ending",
    )
    outcome = {
        "mode": mode,
        "arm": arm,
        "order": policy,
        "seat": "substitute" if ref else "wizard",
        "seed": seed,
        "stage": status,
        "start": obs["stage"],
        "perch": q["world"]["situation"]["ledge"][0] // 5,
        "beforePickupRule": (initial["after"] or {}).get("stage", status),
        "offered": int(additional is not None),
        "rounds": battle.get("round", 0),
        "trigger": obs["at"] if contact else None,
        "backupCue": mission.get("reason"),
        "latestDeparture": max(leave) if leave else None,
        "installedAt": (
            (z["end"]["at"] if z else obs["at"]) if stats["installed"] else None
        ),
        "night": before["night"],
        "veilExpires": expires,
        "proof": digest(state),
        **stats,
    }
    return outcome, stats


def render(meta, rows):
    data = datasets(meta, rows)
    # Some conditions never reach initiative on one of the two rulers. Keep
    # the entire union of keys, with an explicit absence rather than a zero.
    union = set().union(*data.values())
    decision = grid.choose(
        {m: {k: p.get(k) for k in sorted(union, key=str)} for m, p in data.items()},
        review,
    )
    # No alternative-grid edge in these data ever reached a fight. A
    # broken square run invalidates this diagnostic, not the other ruler.
    extra = {}
    if "square" not in decision["quarantined"]:
        pairs, counts = dice.checked(
            meta["index"], rows["repeat"], meta["pairing"], data["square"], case
        )
        extra = {"reactions.csv": csv(pairs), "reaction_totals.csv": csv(counts)}
    details = []
    scores = defaultdict(Counter)
    pairs = []
    for mode, group in data.items():
        if mode in decision["quarantined"]:
            continue
        items = {}
        for key, entry in group.items():
            values, stat = case(mode, key, entry)
            details.append(values)
            items[key] = values
            scores[mode, *key[:3]].update(stat)
        for (arm, policy, ref, seed), x in items.items():
            if policy == "chart" and not ref:
                y = items[arm, policy, True, seed]
            elif arm == "edge" and policy in (
                "standard",
                "overdue",
                "down",
                "escape",
                "clear",
            ):
                y = items[arm, "recover", None, seed]
            else:
                continue
            require(x["shore"] == y["shore"], "unpaired opening")
            pairs.append(
                {
                    "mode": mode,
                    "arm": arm,
                    "seed": seed,
                    "policy": policy,
                    "control": "substitute" if policy == "chart" else "stay",
                    "started": x["start"],
                    "before": y["stage"],
                    "after": x["stage"],
                    "confirmedDelta": (
                        x["installed"] - y["installed"] if not x["shore"] else None
                    ),
                    "safeDelta": x["safe"] - y["safe"],
                    "deadDelta": x["dead"] - y["dead"],
                    "unknownDelta": x["unconfirmed"] - y["unconfirmed"],
                    "proof": x["proof"],
                    "controlProof": y["proof"],
                }
            )
    table = [
        dict(mode=m, arm=arm, order=policy, seat="substitute" if ref else "wizard", **v)
        for (m, arm, policy, ref), v in scores.items()
    ]
    files = {
        **extra,
        "inputs.json": encode(meta),
        "cases.csv": csv(details),
        "summary.csv": csv(table),
        "paired.csv": csv(pairs),
        **{
            k + ".jsonl": b"".join(encode(v) + b"\n" for v in values)
            for k, values in rows.items()
        },
    }
    files["summary.json"] = encode(
        {
            "scope": "B13-continuation",
            "rankEligible": False,
            "grid": decision,
            "batches": {k: len(v) for k, v in rows.items()},
            "effective": len(details),
            "checks": {
                k: sha((HERE / k).read_bytes())
                for k in (
                    "perch_ledger.py",
                    "perch_dice.py",
                    "perch_audit.py",
                    "perch_report.py",
                    "contest_audit.py",
                    "grid_audit.py",
                    "grid_policy.py",
                )
            },
            "files": {k: sha(v) for k, v in files.items()},
        }
    )
    return files


def verify(path=PUBLIC):
    bundle = render(*parse(path))
    require(
        set(bundle) == {p.name for p in path.iterdir()}
        and all((path / k).read_bytes() == v for k, v in bundle.items()),
        "changed evidence",
    )
    return json.loads(bundle["summary.json"])


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--generate", type=Path, nargs=2)
    a = p.parse_args()
    if a.generate:
        base, path = a.generate
        require(
            not path.exists() and not path.resolve().is_relative_to(ROOT),
            "new external destination required",
        )
        files = render(*read(base))
        for k, v in files.items():
            write(path / k, v)
        meta = json.loads(files["summary.json"])
    else:
        meta = verify()
    print(meta["grid"], meta["batches"], meta["effective"])
