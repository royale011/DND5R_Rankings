"""Use each adventure's own receipts. No imported deadlines, enemy intent or rescue rates."""

import gzip
import itertools
import json
import sys
from collections import Counter
from math import ceil
from pathlib import Path

from strength.adventure import raiders_recovery as town
from strength.adventure import refuge_report as ward
from strength.adventure import rescue_goals as goals
from strength.adventure import seagrow_blackout_report as cave
from strength.adventure.captive_report import data
from strength.adventure.chain_catalog import require
from strength.adventure.chapter_trials import save
from strength.adventure.live_pilot import ROOT, sha
from strength.adventure.rescue_window import Checkpoint, Rescue
from strength.adventure.validation import encode

if __package__:
    from .rescue_episode import Channel, Check, Episode, State, Verdict, assess, task
else:
    from rescue_episode import Channel, Check, Episode, State, Verdict, assess, task

PUBLIC = ROOT / "docs/work-notes/episode-examples-20261226"
CAVE = PUBLIC.parent / "seagrow-aftercare-20261218"


def absent():
    # Specific to the closed original-party controls below, not a grant of
    # failure when an implementation simply lacks the relevant actor.
    return tuple(
        Check(c, State.EXHAUSTED, why)
        for c, why in (
            (Channel.SELF, "no living original operator"),
            (Channel.TEAM, "all four deaths confirmed"),
            (Channel.ALLY, "no independently acting original helper in this control"),
            (Channel.EFFECT, "no paid restoration waiting to fire"),
            (Channel.INCOMING, "no external intervention in this control"),
            (Channel.RETURN, "no surviving original members away"),
            (Channel.RETRY, "no replacement party in this control"),
        )
    )


def village():
    goals.escorts()
    totals = Counter()
    routes = data(goals.wagon.PUBLIC / "entries.csv.gz")
    for row in routes:
        if row["arm"] == "two":
            continue
        key = "/".join(row[s] for s in ("arm", "side", "grid", "level", "seed"))
        freed = int(row["release"] or 0)
        arrived = int(row["atHome"] or 0)
        signed = int(row["escort"])
        wiped = int(row["dead"]) == 4
        # Rescue in a cave alone cannot supply the promised village witness.
        first = Checkpoint(key, freed, ("guide",), 0, 0, 0, 0, 0)
        last = Checkpoint(key, arrived, first.roster, 1, 0, 0, 0, 1) if signed else None
        details = Rescue(first, last)
        if wiped:
            checks = absent()
        else:
            checks = (Check(Channel.TEAM, State.GAP, "village escort unverified"),)
        plan = Episode(
            key,
            "guide",
            (last or first).tick,
            checks,
            bool(signed or wiped),
            "original escort lost" if wiped else None,
        )
        flag = assess(details, (plan,), escort=(signed, signed))
        verdict = task(flag)["guide"]
        if row["open"] == "1":
            # Even a character recorded dead away from the guide is not
            # itself a certificate of a failed escort.
            require(verdict is None, "closed unknown escort")
        else:
            require(
                verdict is bool(signed) and (signed or wiped), "no proof of failure"
            )
        totals[flag["guide"].value] += 1
    require(sum(totals.values()) == 26624, "incomplete escort")
    return totals


def morning():
    with gzip.open(CAVE / "events.json.gz") as f:
        raw = json.load(f)
    meta = json.loads((CAVE / "report.json").read_bytes())
    require(
        meta["data"] == cave.sha(cave.encode(raw))
        and meta["driver"] == sha(Path(cave.__file__).read_bytes())
        and not meta["rankEligible"],
        "changed aftercare",
    )
    out = []
    for arm in ("wait", "fuel"):
        totals = Counter()
        seen = set()
        for item in raw["results"]:
            if arm not in item:
                continue
            z = item[arm]
            cave.validate(z, item["baseline"])
            require(
                z["mode"] == arm and item["index"] not in seen and not z["cutoff"],
                "different scenario",
            )
            seen.add(item["index"])
            key = str(item["index"]) + "/" + arm
            wiped = z["states"] == "DDDD"
            if wiped:
                require(
                    z["received"] is None, "observed prior receipt must survive death"
                )
            decision = Episode(
                key,
                "gift",
                z["clock"],
                absent()
                if wiped
                else (Check(Channel.RETURN, State.GAP, "no later handoff observed"),),
                True,
                "all original claimants dead" if wiped else None,
            )
            answer = decision.decide(achieved_at=z["received"])
            require(
                (answer == Verdict.UNKNOWN)
                == (z["deliveryStatus"] == "late-receipt-unbound"),
                "an observed waking is not a hard deadline",
            )
            totals[answer.value] += 1
            totals["returnedToAction"] += int(bool(z["arrivals"]))
            totals["afterRecovery"] += int(
                bool(z["arrivals"]) and answer == Verdict.RESCUED
            )
        require(len(seen) == meta["executions"][arm], "missing second chance")
        out.append(present("1B", arm, totals))
    return out


def walk(row):
    key = "/".join(row[k] for k in ("trial", "grid", "seed", "side", "who"))
    who = row["who"]
    at, hours, due, begin, finish, speed, stand, feet = (
        int(row[k])
        for k in ("at", "hours", "due", "begin", "finish", "speed", "stand", "feet")
    )
    path = json.loads(row["path"])
    require(
        row["couldExit"] == "1"
        and row["burning"] == "0"
        and float(row["load"]) <= float(row["capacity"])
        and hours in range(1, 5)
        and due == at + 3600 * hours
        and due <= begin
        and speed > 0
        and 0 <= stand <= speed
        and finish == begin + 6 * ceil((feet + stand) / speed)
        and finish < 4 * 86400
        and bool(path)
        and path[0] == [int(row["x"]), int(row["y"])]
        and path[-1][1] == -245
        and (len(path) - 1) * 5 == feet
        and all(
            abs(x - a) + abs(y - b) == 5 for (x, y), (a, b) in itertools.pairwise(path)
        ),
        "missing wake or walk",
    )
    # Test actually crossing the exit, not just leaving immediate danger.
    for now in (at, due):
        pending = Episode(
            key,
            who,
            now,
            (
                Check(
                    Channel.SELF,
                    State.STARTED if now == at else State.POSSIBLE,
                    "stable recovery" if now == at else "walk after waking",
                    due if now == at else begin,
                ),
            ),
            True,
        )
        require(pending.decide() == Verdict.CONTINUE, "stopped during recovery")
    receipt = Rescue(Checkpoint(key, finish, (who,), 1, 0, 0, 0, 1))
    return assess(receipt, (Episode(key, who, finish, (), True),))[who]


def triboar():
    town.verify()
    totals = {"characters": Counter(), "residents": Counter()}
    for row in data(town.PUBLIC / "patients.csv"):
        label = "residents" if row["who"].startswith("civil-") else "characters"
        tally = totals[label]
        tally[walk(row).value] += 1
        tally["returnedToAction"] += 1
        tally["afterRecovery"] += 1
    return [present("2A", k, v) for k, v in totals.items()]


def bedside():
    manifest = json.loads((ward.PUBLIC / "evidence.json").read_bytes())
    name, n, pin = next(q for q in manifest["tables"] if q[0] == "windows.csv")
    require(sha((ward.PUBLIC / name).read_bytes()) == pin, "changed event")
    totals = {k: Counter() for k in ("before", "tie", "after")}
    for row in data(ward.PUBLIC / name):
        arrive, offset, hp = map(int, (row["arrive"], row["relative"], row["hp"]))
        require(
            arrive - offset == ward.audit.WAKE and hp == int(offset >= 0),
            "wrong wake order",
        )
        key = "/".join(row[x] for x in ("lane", "retry", "delay"))
        current = Episode(
            key,
            "cleric",
            arrive,
            (Check(Channel.SELF, State.GAP, "enemy reaction still outstanding"),),
            True,
        )
        # Neither being found nor being able to get up guarantees an exit.
        view = Checkpoint(key, arrive, ("cleric",), hp, 1 - hp, 0, 0, 0)
        label = "tie" if offset == 0 else ("before" if offset < 0 else "after")
        verdict = assess(Rescue(view), (current,))["cleric"]
        require(verdict == Verdict.UNKNOWN, "invented hostile response")
        totals[label][verdict.value] += 1
        totals[label]["returnedToAction"] += hp
    require(sum(v["unknown"] for v in totals.values()) == n, "missing intervention")
    return [present("2E", k, v) for k, v in totals.items()]


def present(scene, condition, t):
    return {
        "case": scene,
        "condition": condition,
        "met": t["met"],
        "ended": t["effort-ended"],
        "open": t["unknown"],
        "woke": t["returnedToAction"],
        "afterWake": t["afterRecovery"],
        "rankEligible": False,
    }


def examples():
    return [present("1A", "original", village()), *morning(), *triboar(), *bedside()]


def stamps():
    files = [
        Path(__file__),
        Path(__file__).with_name("rescue_episode.py"),
        Path(goals.__file__),
        Path(goals.__file__).with_name("rescue_window.py"),
        goals.wagon.PUBLIC / "proof.json",
        CAVE / "report.json",
        town.PUBLIC / "evidence.json",
        ward.PUBLIC / "evidence.json",
    ]
    return {"sources": [sha(t.read_bytes()) for t in files], "rankEligible": False}


def publish(folder):
    require(
        not folder.exists() and not folder.resolve().is_relative_to(ROOT.resolve()),
        "external",
    )
    rows = examples()
    folder.mkdir()
    (folder / "evidence.json").write_bytes(
        encode(stamps() | {"table": save(folder, "cases", rows)}) + b"\n"
    )


def verify(folder=PUBLIC):
    manifest = json.loads((folder / "evidence.json").read_bytes())
    rows = examples()
    require(
        manifest
        == stamps()
        | {"table": ["cases.csv", len(rows), sha((folder / "cases.csv").read_bytes())]}
        and data(folder / "cases.csv")
        == [{k: str(x) for k, x in row.items()} for row in rows],
        "different example",
    )
    return len(rows)


if __name__ == "__main__":
    if len(sys.argv) == 2:
        publish(Path(sys.argv[1]))
    else:
        print(verify())
