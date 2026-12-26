"""Which contribution can still change after an observed interruption?
Keep every branch, including a party that paid for an early evacuation.
"""

import json
import lzma
import sys
from collections import Counter, defaultdict
from fractions import Fraction as F
from itertools import product
from pathlib import Path

from strength.adventure import ability_outcomes as work
from strength.adventure import continuation_audit as replay
from strength.adventure import (
    patrol_episode,
    remaining_report,
    rescue_episode,
    upper_overlap,
)
from strength.adventure.captive_report import data
from strength.adventure.chain_catalog import require
from strength.adventure.chapter_trials import save
from strength.adventure.live_pilot import ROOT, sha
from strength.adventure.validation import digest, encode

PUBLIC = ROOT / "docs/work-notes/remaining-actions-20261226"
TAPE = "stop.jsonl.xz"
TAGS = (
    "earned",
    "summit",
    "ground",
    "departed",
    "halted",
    "station",
    "returned",
    "unseen",
    "courtyard",
    "after",
    "cap",
)
FUND = ("lower", "original", "plusSupport", "deployed", "stayAway")
N = work.N
OWNER = replay.trial.NAMES
SITES = replay.trial.STYLES
SLOTS = replay.trial.CLASSES


def proof(snap, status, stats):
    # No living combatant on this controlled side can still act.
    # An out-of-contact companion, dispatched messenger or active spell
    # requires a different assessment. A stable actor is not dead.
    require(
        not any(
            (
                status[0],
                status[2],
                status[5],
                status[6],
                status[10],
                stats["arrived"],
                stats["saved"],
            )
        )
        and snap
        and snap[2] >> 4 == status[1]
        and (snap[2] & 15).bit_count() == stats["dead"],
        "different group at trail",
    )
    tail = (snap[0], 0, snap[1] >> 4, snap[2] >> 4)
    why = patrol_episode.shut(snap, tail, None, "ground", None, broader=False)
    evidence = patrol_episode.choices(why)
    return rescue_episode.Episode(
        "trail",
        "delivery",
        snap[0],
        evidence,
        True,
        "enemies still in control" if evidence else None,
    ).decide()


def classify(raw, final, report, seat, extra):
    end, snap = final
    arrival, fallen, suffix = report
    status = raw[0]
    z = work.proof(raw, seat)
    require(
        (snap is not None) == (end == "incapacitated")
        and (raw[1] is None) == (end == "away")
        and (arrival is not None) == bool(fallen),
        "wrong observation",
    )
    where, last = suffix or (None, None)
    if last:
        require(
            z["arrived"]
            and z["finish"] == last["met"]
            and (last["safe"] & last["dead"]) == 0
            and last["safe"].bit_count() == z["saved"]
            and last["dead"].bit_count() == z["dead"],
            "changed payment, handoff or life",
        )
    t = Counter(
        lower=z["lower"],
        original=z["upper"],
        first=z["first"],
        arrived=z["arrived"],
        finish=z["finish"],
        selfSafe=z["selfSafe"],
        friends=z["friends"],
        dead=z["dead"],
        open=z["open"],
        partyOpen=z["unresolved"],
    )
    if z["finish"]:
        require(raw[3] and not fallen and z["arrived"], "not an actual receipt")
        state = "earned"
    elif snap:
        if proof(snap, status, z) == rescue_episode.Verdict.ENDED:
            state = "ground"
            t.update(
                allPatrolDead=int(status[1] == 7),
                stableOnRoad=(snap[1] & 15).bit_count(),
                unknownMilitia=z["unresolved"],
            )
            if extra:
                t["potentialSupport"] += 1
        else:
            state = "summit"
    elif end == "away":
        state = "departed"
    elif not z["arrived"]:
        require(end == "cleared" or end == "window", "verify prior engagement")
        state = "halted" if end == "cleared" else "cap"
    elif fallen and len(fallen[0][2]) != 3:
        # This is not the same stop: someone outside the seven combatants
        # is still on the map. Do not assume the absent garrison condition.
        left = fallen[0][2]
        require(
            len(fallen) == 1
            and set(left) < set(replay.st.book.COURT)
            and len(set(left)) == len(left)
            and last
            and last["stop"] == "fallen"
            and not last["up"],
            "invalid yard",
        )
        state = "courtyard"
    elif fallen:
        require(where in ("offsite", "window") and last, "unsupported fallback")
        confirmed = remaining_report.stage(fallen, arrival, last)
        require(
            remaining_report.verdict("contact", return_possible=False)
            == rescue_episode.Verdict.ENDED
            and remaining_report.verdict("contact", return_possible=True)
            == rescue_episode.Verdict.UNKNOWN,
            "wrong deployment",
        )
        t.update(confirmed)
        state = "station"
    elif last and last["stop"] == "window":
        state = "cap"
    elif where == "home":
        state = "returned"
    elif where == "cleared" or last and last["stop"] == "cleared":
        state = "after"
    else:
        state = "unseen"
    t[state] += 1
    if last:
        if last["stop"] == "cleared":
            require(not last["remaining"], "enemy not ruled out")
            t["over"] += 1
            if last["norDead"]:
                t["clearedLeaderLost"] += 1
            elif not last["met"]:
                t["clearedNoHandoff"] += 1
                t["clearedNoAgent"] += int(not last["up"])
                t["clearedHasMover"] += int(last["up"] > 0)
        if where == "home":
            t["withdrawLeaderLost"] += int(last["norDead"])
    # Non-class allies have no advance instruction to conclude the
    # alliance on behalf of four dead characters in these controls.
    closed = state == "ground" or z["dead"] == 4 and not z["finish"]
    upper = z["upper"]
    if closed:
        upper = z["lower"] if state == "ground" else z["upper"] - 9
    reduced = upper - 9 * int(state == "station" and not closed)
    t.update(
        fourDead=int(z["dead"] == 4),
        noStone=int(z["dead"] == 4 and not z["finish"] and state != "ground"),
        plusSupport=z["upper"] if extra else upper,
        deployed=upper,
        stayAway=reduced,
    )
    require(
        0 <= t["lower"] <= reduced <= upper <= t["plusSupport"] <= t["original"] <= 12
        and sum(t[s] for s in TAGS) == 1,
        "illegal reassignment",
    )
    return t


def stream(folder):
    with lzma.open(folder / TAPE) as tape:
        for (j, case, x, y), raw in zip(replay.inputs(), tape, strict=True):
            yield j, case, x, y, json.loads(raw)


def count(j, case, x, y, out, panel, details):
    seed, seat, rows = out
    require(
        seed == case[0] == x[0] == y[0] and seat == case[1].index(0) == x[1] == y[1],
        "wrong team",
    )
    base = [("original", u) for u in x[2]] + [("farmer", u) for u in y[2]]
    require(len(base) == 19, "missing lineup")
    for (kit, prior), receipt in zip(base, rows, strict=True):
        title, role, who, boards = receipt
        require(kit == title and prior[:2] == [role, who], "wrong class")
        # Additional support is a review signal, not proof of a cast.
        # On these paired Fighter hands no subclass action is assumed
        # outside the named probes. A wider operating range remains open.
        original = OWNER.get(who, "Ref")
        extra = patrol_episode.incomplete_support(original, case[2], mounted=False)
        for (g, h, point, stops), block in zip(boards, prior[4], strict=True):
            require(
                block[0] == g and h == digest([block[1], block[4]]),
                "station or roster drift",
            )
            seq = [[block[1][0], *v] for _, v, _ in block[4]] or [block[1]]
            require(
                len(stops)
                == len(seq)
                == (N if work.proof(block[1], seat)["arrived"] else 1),
                "repeated wrong branch",
            )
            for n, (z, stop) in enumerate(zip(seq, stops, strict=True)):
                try:
                    result = classify(z, point, stop, seat, extra)
                except Exception as e:
                    raise ValueError((seed, kit, role, who, g, n)) from e
                scale = N // len(seq)
                for batch in ("all", "a" if j < 286 else "b"):
                    t = panel[title, role, who, g, batch]
                    t.update({k: v * scale for k, v in result.items()})
                    t["starts"] += int(not n)
                    t["observations"] += 1
                if any(result[s] for s in ("cap", "after", "unseen", "courtyard")):
                    suffix = stop[2]
                    last = suffix[1] if suffix else None
                    details.append(
                        {
                            "opening": j,
                            "seed": seed,
                            "origin": title,
                            "style": role,
                            "name": who,
                            "grid": g,
                            "part": n,
                            "category": next(v for v in TAGS if result[v]),
                            "stage": point[0],
                            "office": last["stop"] if last else "",
                            "remaining": last["remaining"] if last else "",
                            "leaderDead": last["norDead"] if last else "",
                            "up": last["up"] if last else "",
                            "dead": result["dead"],
                            "rankEligible": False,
                        }
                    )


def envelope(panel, kit, g, batch, who):
    n = 572 if batch == "all" else 286
    rows = (
        panel[kit, "archer", who, g, batch],
        panel["original", "front", who, g, batch],
    )
    ref = panel["original", "reserve", "off", g, batch]
    require({x["starts"] for x in (*rows, ref)} == {n}, "unmatched arms")
    scale = 12 * N * n

    def rate(k):
        return F(sum(v[k] for v in rows), 2 * scale), F(ref[k], scale)

    a, b = rate("lower")
    for key in FUND[1:]:
        high, other = rate(key)
        yield {
            "origin": kit,
            "grid": g,
            "batch": batch,
            "name": who,
            "policy": key,
            "n": n,
            "own": a,
            "control": b,
            "confirmed": a - b,
            "actorRoom": high - a,
            "referenceRoom": other - b,
            "low": a - other,
            "high": high - b,
            "rankEligible": False,
        }


def totals(panel, details):
    fields = sorted(set(FUND) | set(TAGS) | set().union(*panel.values()))
    raw = []
    for (kit, role, who, g, b), v in sorted(panel.items()):
        require(
            v["starts"] == (572 if b == "all" else 286)
            and v["arrived"] % N == 0
            and sum(v[k] for k in TAGS) == v["starts"] * N
            and v["first"] + 9 * v["finish"] == v["lower"]
            and v["friends"] + v["selfSafe"] + v["dead"] + v["open"]
            == 4 * N * v["starts"],
            "incorrect branch mass",
        )
        raw.append(
            dict(
                origin=kit,
                style=role,
                name=who,
                grid=g,
                batch=b,
                **{k: v[k] for k in fields},
                rankEligible=False,
            )
        )
    checked = {
        (x["origin"], x["grid"], x["batch"], x["name"]): x
        for x in data(range_public() / "scenarios.csv")
        if x["style"] == "mean" and x["exit"] == "same"
    }
    bounds = []
    for keys in product(upper_overlap.SETTINGS, work.GRIDS, ("a", "b", "all"), SLOTS):
        for line in envelope(panel, *keys):
            if line["policy"] == "original":
                q = checked.pop(keys)
                require(
                    line["low"] == F(q["firstLow"])
                    and line["high"] == F(q["firstHigh"]),
                    "not original range",
                )
            bounds.append(line)
    require(
        not checked and len(raw) == 114 and len(bounds) == 288, "incomplete reanalysis"
    )
    return {"branches": raw, "intervals": bounds, "cases": details}


def range_public():
    return replay.range_exercise.PUBLIC


def meta(folder):
    return {
        "proof": sha(Path(__file__).read_bytes()),
        "program": replay.stamp(),
        "input": sha((range_public() / "scenarios.csv").read_bytes()),
        "archive": sha((folder / TAPE).read_bytes()),
        "prior": [
            sha(Path(lib.__file__).read_bytes())
            for lib in (remaining_report, patrol_episode, rescue_episode)
        ],
        "rankEligible": False,
    }


def results(folder):
    aggregate = defaultdict(Counter)
    details = []
    for args in stream(folder):
        count(*args, aggregate, details)
    tables = totals(aggregate, details)
    # Never count a failure to reach the station as eight encounters.
    all_ = [z for z in tables["branches"] if z["batch"] == "all"]
    require(
        sum(t["arrived"] for t in all_) == 49328
        and sum(t["starts"] for t in all_) == 21736
        and sum(t["observations"] for t in all_) == 21736 + 49328 * 7 // 8,
        "wrong denominator",
    )
    return tables


def publish(root, out):
    require(
        not out.exists()
        and not out.resolve().is_relative_to(ROOT.resolve())
        and (root / "inputs.txt").read_bytes() == encode(replay.stamp()),
        "bad run",
    )
    out.mkdir()
    with lzma.open(out / TAPE, "wb", preset=4) as f:
        for j in range(572):
            f.write((root / f"{j}.json").read_bytes() + b"\n")
    entries = [save(out, k, v) for k, v in results(out).items()]
    (out / "evidence.json").write_bytes(encode(meta(out) | {"tables": entries}) + b"\n")
    print(entries)


def verify(folder=PUBLIC):
    manifest = json.loads((folder / "evidence.json").read_bytes())
    stamps = manifest.pop("tables")
    require(encode(manifest) == encode(meta(folder)), "different receipt")
    tables = results(folder)
    for (f, n, checksum), (k, v) in zip(stamps, tables.items(), strict=True):
        require(
            f == k + ".csv"
            and n == len(v)
            and checksum == sha((folder / f).read_bytes())
            and data(folder / f)
            == [{a: str(b) for a, b in line.items()} for line in v],
            "not the same report",
        )
    return {k: len(v) for k, v in tables.items()}


if __name__ == "__main__":
    args = list(map(Path, sys.argv[1:]))
    if len(args) == 2:
        publish(*args)
    else:
        print(verify(*args))
