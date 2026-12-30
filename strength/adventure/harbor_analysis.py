"""Independent comparison of matched attempts, route assumptions and unknown outcomes."""

import math
from collections import Counter, defaultdict
from fractions import Fraction as F

from . import course_report
from . import harbor_matching as match
from . import harbor_range as ranges
from . import harbor_receipts as audit
from .field_profiles import require
from .validation import digest

POINTS = {
    "B13-entry": (160, 90, 0),
    "B13-foot": (145, 65, 0),
    "B13-stairs": (135, 60, 20),
    "B13-rim": (125, 55, 40),
}
POSITION = {
    "original": ((155, 100, 0), (150, 110, 0)),
    "slope": ((145, 80, 0), (145, 65, 0)),
    "raised": ((145, 80, 0), (120, 50, 40)),
}


def distances(place, zone, mode):
    cover, treasure = POSITION[place]
    p = {**POINTS, "B13-cover": cover, "B13-hoard": treasure}[zone]
    steps = [abs(a - b) for a, b in zip(p, (100, 50, 40), strict=True)]
    center = math.hypot(*steps)
    if mode == "center":
        return center, center
    edge = [max(0, steps[0] - 5), max(0, steps[1] - 5), steps[2]]
    if mode == "edge":
        return center, math.hypot(*edge)
    require(
        mode in ("square", "square-screened", "alternating")
        and not any(c % 5 for c in edge),
        "grid drift",
    )
    count = max(edge) // 5
    if mode == "alternating":
        count += sorted(edge)[1] // 10
    return center, 5 * count


def contact(row, placement, mode):
    obs = row["observations"]
    hit = obs["contact"]
    result = []
    for sample in obs["lair"]:
        t, zone, d, cover, inside, stealth, found, *extra = sample
        center, computed = distances(placement, zone, mode)
        require(
            math.isclose(d, center)
            and (
                not extra
                if mode == "center"
                else len(extra) == 1 and math.isclose(extra[0], computed)
            ),
            "incorrect measured range",
        )
        require(
            inside is (computed <= 60)
            and cover
            == (
                "total"
                if mode == "square-screened" or zone == "B13-entry"
                else "three-quarters"
            ),
            "wrong exposure",
        )
        # A visual obstruction does not remove a separately admitted sound.
        # In this fixture the observer can hear ordinary footsteps up to
        # 30 ft outside the entry. This channel always uses the old distance.
        visual = cover != "total" and (inside or stealth is None)
        hearing = (
            zone != "B13-entry" and center <= 30 and (stealth is None or stealth <= 21)
        )
        require(found is (visual or hearing), "unexplained contact or missed signal")
        if found:
            result.append((zone, t, stealth))

    if result:
        require(
            hit
            and hit[0] == result[0][0]
            and hit[1] == "Sablewing"
            and hit[2:] == [21, result[0][2]]
            and row["vane"] is None
            and row["port"]["items"][1]["taken"] is None,
            "ended combat without proof",
        )
    if hit and hit[1] == "Sablewing":
        require(result, "no recorded basis")
    return None if not hit else hit[0]


def guide_key(row):
    return row["seed"], row["team"]["subject"], row["team"]["partner"], row["label"]


def replay_guide(row):
    counters = Counter()
    for _, act, die, passed in row["team"]["rolls"]:
        counters[act] += 1
        place = {"hide": "cove", "pick-passage": "B5-lock", "unlock": "B6-door"}[act]
        skill = "Stealth" if act == "hide" else "Tools"
        require(
            die == match.face(row["seed"], place, skill, counters[act]),
            "guide sequence shifted",
        )
    if row["label"] in ("regular", "position"):
        first = next(v[2] + 7 for v in row["team"]["rolls"] if v[1] == "hide" and v[3])
        hit = row["observations"]["contact"]
        require(
            (first <= 16)
            == bool(
                hit
                and hit[0].startswith("B6")
                and hit[1] == "assassin"
                and hit[2:] == [16, first]
            ),
            "unexpected first visible outcome",
        )


def old_difference(rows):
    freq = Counter()
    controls = {
        (x["seed"], x["team"]["partner"]): x
        for x in rows
        if x["label"] == "regular" and x["team"]["subject"] == course_report.CONTROL
    }
    for x in rows:
        if x["label"] != "regular" or x["team"]["subject"] == course_report.CONTROL:
            continue
        y = controls[x["seed"], x["team"]["partner"]]
        freq["pairs"] += 1
        a, b = [[(t[1], t[2]) for t in v["team"]["rolls"]] for v in (x, y)]
        freq["differentRolls"] += int(a != b)
        freq["differentPending"] += int((x["vane"] is None) != (y["vane"] is None))
    return dict(freq)


def matched(index, series):
    prior = index["pairs"]
    current = index["aligned"]
    require(
        current["teams"] == digest(prior) and not current["rankEligible"],
        "different benchmark",
    )
    originals = {s["edition"]: s for s in prior["groups"]}
    expected = {
        (k, p)
        for k, s in originals.items()
        for p in match.PLACES
        if match.schedule(s["subjects"], p)
    }
    declared = set()
    specs = []
    aligned = {}
    positions = defaultdict(dict)
    unchanged = 0
    for g in current["groups"]:
        k, p = g["parent"], g["placement"]
        require(
            (k, p) in expected and (k, p) not in declared, "unexpected matching cell"
        )
        declared.add((k, p))
        base = originals[k]
        full = match.schedule(base["subjects"], p)
        rows = series[g["edition"]]
        require(
            len(full) == len(rows)
            and digest(rows) == g["records"]
            and digest(full) == g["plan"],
            "missing comparison",
        )
        for q, r in zip(full, rows, strict=True):
            require(
                guide_key(r)
                == (
                    q["world"]["seed"],
                    q["world"]["subject"],
                    q["world"]["partner"],
                    q["label"],
                ),
                "roster mismatch",
            )
            replay_guide(r)
            if r["label"] == "position":
                positions[p][guide_key(r)] = (r, q)
        if p != "original":
            continue
        batch = rows[: len(series[k])]
        for a, b in zip(batch, series[k], strict=True):
            require(
                guide_key(a) == guide_key(b)
                and all(
                    a[f] == b[f]
                    for f in (
                        "arrived",
                        "saved",
                        "flow",
                        "handover",
                        "fireOut",
                        "state",
                        "brief",
                    )
                )
                and a["witness"]["book"] == b["witness"]["book"]
                and a["witness"]["rest"] == b["witness"]["rest"],
                "matching changed an earlier decision",
            )
            unchanged += 1
        specs.append(dict(base, records=digest(batch)))
        aligned[k] = batch
    require(
        declared == expected and len(declared) == len(current["groups"]),
        "incomplete variants",
    )
    before = old_difference([x for k in originals for x in series[k]])
    after = old_difference([x for k in originals for x in aligned[k]])
    require(
        after["pairs"] == before["pairs"] == 3576
        and after["differentRolls"] == after["differentPending"] == 0,
        "unpaired guide",
    )
    return (
        dict(prior, groups=specs),
        aligned,
        positions,
        {"before": before, "after": after, "prelude": unchanged},
    )


def phases(index, series, positions, choices):
    require(set(positions) == set(match.PLACES), "missing position")
    stats = defaultdict(Counter)
    details = []

    def note(key, mode, p, row, job):
        seed, subject, support, _ = key
        base = positions["original"][key][0]
        audit.team(row, job, choices)
        replay_guide(row)
        require(
            guide_key(row) == key
            and row["team"]["rolls"] == base["team"]["rolls"]
            and row["observations"]["prefix"] == base["observations"]["prefix"]
            and row["route"]["log"] == base["route"]["log"]
            and row["witness"]["book"] == base["witness"]["book"],
            "unobserved change affected a choice",
        )
        stop = contact(row, p, mode)
        marker = next(x[2] + 7 for x in row["team"]["rolls"] if x[1] == "hide" and x[3])
        require((marker - 7, seed) in match.face_controls(), "wrong stratification")
        who = "mixed" if support == course_report.CONTROL else "bard"
        area = (
            "B6"
            if stop and stop.startswith("B6")
            else "B13" if stop else "delivered" if row["vane"] else "one"
        )
        stats[(subject, who, p, mode)][area] += 1
        details.append(
            (
                seed,
                subject,
                who,
                p,
                mode,
                marker,
                area,
                stop or "",
                row["saved"],
                len(row["route"]["transits"]),
            )
        )

    for p, samples in positions.items():
        require(
            len(samples) == len(match.FOCUS) * 2 * 13, "incomplete position controls"
        )
        for k, (r, q) in samples.items():
            note(k, "center", p, r, q)
    register = index["ranges"]
    require(
        not register["rankEligible"] and register["evidence"] == ranges.sources(),
        "unbound map",
    )
    rows = register["entries"]
    focus = next(
        b["edition"]
        for b in index["pairs"]["groups"]
        if ranges.SUBJECT in b["subjects"]
    )
    anchors = {
        x["placement"]: x["edition"]
        for x in index["aligned"]["groups"]
        if x["parent"] == focus
    }
    require(
        [(v["placement"], v["mode"]) for v in rows]
        == [(p, m) for p in match.PLACES for m in ranges.MODES],
        "missing range study",
    )
    for record in rows:
        mode, p = record["mode"], record["placement"]
        jobs = ranges.jobs(mode)
        data = series[p + "-" + mode]
        require(
            record["parent"] == anchors[p]
            and digest(jobs) == record["plan"]
            and digest(data) == record["records"],
            "unpaired range results",
        )
        for q, r in zip(jobs, data, strict=True):
            k = (q["world"]["seed"], ranges.SUBJECT, q["world"]["partner"], "position")
            note(k, mode, p, r, q)
    for counter in stats.values():
        require(counter.total() == 13 and counter["B6"] == 2, "changed guide entrance")
    # Exact conditional check for the two known thresholds. The shielded
    # approach only; an unbound encounter is never valued as a failed rescue.
    p = F(7, 20) ** 32
    law = {
        "notHidden": str(p),
        "contactGivenHidden": "2/13",
        "clearGivenHidden": "11/13",
        "bothLocksGivenTime": str((1 - F(12, 20) ** 32) ** 2),
    }
    return stats, details, law


def invocations(index, series):
    """An optional, fully enumerated build branch, outside the weighted population."""
    from . import harbor_invocations as trial

    controls = index["invocations"]
    party = next(r for r in index["pairs"]["groups"] if trial.PICK in r["subjects"])
    (parent,) = [
        r["edition"]
        for r in index["aligned"]["groups"]
        if r["parent"] == party["edition"] and r["placement"] == "original"
    ]
    jobs = trial.inputs()
    require(
        controls["parent"] == parent
        and not controls["rankEligible"]
        and controls["plan"] == digest(jobs)
        and controls["arms"].keys() == trial.VERSIONS.keys(),
        "unbound invocation plan",
    )
    counts = defaultdict(Counter)
    for feature, metadata in controls["arms"].items():
        rows = series[metadata["edition"]]
        require(
            metadata["journal"] == trial.history(feature)
            and metadata["original"] == trial.VERSIONS[feature]
            and digest(rows) == metadata["records"],
            "paid branch drift",
        )
        for r, q in zip(rows, jobs, strict=True):
            t, w = r["team"], r["witness"]
            require(
                r["feature"] == feature
                and t["identity"] == "Warlock"
                and t["subject"] == trial.PICK
                and t["partner"] == q["world"]["partner"]
                and t["ready"] == t["original"] == [audit.aid.DOOR]
                and t["slots"] == [0, 0, 0, 0, 2],
                "inferred invocation or slot",
            )
            audit.regular(r, q)
            audit.course.inspect_route(r, q, "wizard")
            audit.course.journey(r, q, "wizard")
            replay_guide(r)
            group = counts[feature + "/" + r["label"] + "/" + w["kind"]]
            group["cases"] += 1
            group["pending"] += int(r["vane"] is None)
            group["complete"] += int(r["vane"] is True)
            sensor = [
                (payer, rank)
                for payer, spell, rank, _ in w["spells"]
                if spell == audit.aid.EYE
            ]
            used = [
                (payer, rank)
                for payer, spell, rank, _ in w["spells"]
                if spell == audit.aid.DOOR
            ]
            require(
                len(sensor) + len(used) == len(w["spells"])
                and (
                    not sensor
                    or (
                        sensor == [("wizard", None)]
                        and feature == trial.VISION
                        and q["world"].get("pouches", True)
                    )
                ),
                "unguarded invocation",
            )
            require(
                not used or (sensor and used == [("wizard", 5)] * 2),
                "spell slots or unacquired endpoint",
            )
            require(
                w["stocks"]
                == {
                    "wizard": [0, 0, 0, 0, 2 - len(used)],
                    "warlock": t["spare"],
                    "cleric": [],
                    "rogue": [],
                },
                "untracked cost",
            )
            require(
                (w["rest"] is not None)
                == (q["policy"]["rest"] and r["brief"] is not None),
                "wrong rest",
            )
            group["cast"] += len(sensor)
            group["pactSlots"] += len(used)
    a, b = (series[controls["arms"][name]["edition"]] for name in trial.VERSIONS)
    for x, y in zip(a, b, strict=True):
        require(
            all(
                x[key] == y[key]
                for key in ("arrived", "flow", "state", "team", "handover")
            ),
            "invocation changed unrelated checks or preparation",
        )
    return dict(counts)
