"""Use confirmed credit, not an oracle. Three routes include both signs of every switch."""

from __future__ import annotations

import csv
import gzip
import json
import sys
from collections import Counter, defaultdict
from pathlib import Path
from time import perf_counter_ns as tick

from strength.adventure import volunteer_exit as room
from strength.adventure.chain_catalog import require
from strength.adventure.grid_policy import MODES, choose
from strength.adventure.live_pilot import sha
from strength.adventure.validation import digest, encode

from custody import Ready, decide
from decisions import FOCUS, proof
from witness import EXIT, OLDER, PANEL, read, rows, table, verify

PAIRS = (
    ("field", "same"),
    ("field", "fast"),
    ("fast", "same"),
    ("key", "same"),
    ("touch", "same"),
    ("fast", "key"),
    ("fast", "touch"),
)
ARMS = ("same", "fast", "field", "key", "touch")
MEASURES = (
    "delivered",
    "acquired",
    "pieceOut",
    "missingSecond",
    "crossed",
    "dead",
    "open",
    "aliveOutside",
    "deadOutside",
    "selfSafe",
    "friends",
    "heroDead",
    "exchangeTime",
    "totalSlots",
    "paid",
    "arrived",
    "endedDead",
    "noDecision",
    "fallbackHand",
)
REASONS = ("same-person", "same-pace", "transport", "wound", "switch")


def terminal(x):
    z = dict(x)
    z["endedDead"] = int(not z["delivered"] and z["dead"] == 4)
    z["noDecision"] = 1 - z["delivered"] - z["endedDead"]
    return z


def read_policy(view):
    if not view:
        return "not-available"
    a, b = view["base"][0], view["quick"]
    profiles = view["view"]
    return (
        "same-person"
        if a == b
        else decide(Ready(*profiles[a]), Ready(*profiles[b]), bool(view["teleport"]))
    )


def observe(context, states):
    # The assignment has already been made at the common decision point.
    reason = read_policy(context)
    require(not context or reason == context["reason"], "different decision")
    legal = bool(context and context["base"][0] != context["quick"])
    fast = reason == "switch"
    values = {
        k: terminal(states.get(k, states["same"]))
        for k in ("same", "key", "touch", "fast")
    }
    for k, v in values.items():
        v["fallbackHand"] = int(
            bool(
                context
                and v["acquired"]
                and v["takenBy"] - 1
                != (context["quick"] if k in ("touch", "fast") else context["base"][0])
            )
        )
    values["field"] = values["fast" if fast else "same"]
    note = Counter(
        n=1,
        atEngine=values["same"]["engine"],
        full=int(bool(context)),
        eligible=int(legal),
        switched=int(fast),
    )
    note[reason] += 1
    if legal:
        note["twoKeepers"] += int(
            states["same"]["secondHeld"] != states["fast"]["secondHeld"]
        )
        note["sameFirstOutcome"] += int(
            values["same"]["takenBy"] == values["fast"]["takenBy"]
        )
    for tag, x in values.items():
        for field in MEASURES:
            note[tag + "." + field] = x[field]
    for a, b in PAIRS:
        key = a + "-" + b
        for f in ("delivered", "acquired"):
            after, before = values[a][f], values[b][f]
            note[key + "." + f + ".more"] = int(after > before)
            note[key + "." + f + ".less"] = int(after < before)
    return reason, values, note


def mix(base, piece):
    for name, value in piece.items():
        base[name] += value


def view_case(j, case, row, method):
    i, m, num, src, before, pin, v, actions = row
    return dict(
        index=j,
        role=i,
        grid=m,
        slot=case[1].index(0),
        profile=num,
        opening=case,
        entrance=src,
        time=before,
        decision=pin,
        context=v,
        actions=actions,
        method=method,
    )


def summarise(base, out):
    manifest = {}
    archive = Counter()
    summaries = defaultdict(Counter)
    examples = {}
    roster = table(OLDER / "parties.csv")
    tracks = []
    for address in base:
        v = read(address / "done.json")
        a = v["kind"]
        b = v["wave"]
        require(
            a in ("old", "current")
            and b in (0, 1)
            and (a, b) not in manifest
            and v["protocol"] == proof()
            and not v["sample"]
            and not v["eligible"],
            "data",
        )
        manifest[a, b] = (address, v)
    require(
        len(manifest) == 4 and len({x[1]["sources"] for x in manifest.values()}) == 1,
        "four aligned waves",
    )
    timing = Counter()
    for arm in ("old", "current"):
        participants = FOCUS if arm == "old" else tuple(range(41))
        r = rows(arm)
        for group in (0, 1):
            folder, certificate = manifest[arm, group]
            stamps = []
            data = {g: {} for g in MODES}
            for j, h in certificate["receipts"]:
                i, case, old = next(r)
                raw = json.loads(gzip.decompress((folder / f"{j}.gz").read_bytes()))
                require(
                    j == i
                    and i // 286 == group
                    and raw[:2] == [j, case]
                    and digest(raw) == h,
                    "changed roster",
                )
                for row in raw[2]:
                    who, m, hand, src, time, origin, window, answers = row
                    require(
                        who in participants and (i, who) not in data[m],
                        "duplicate decision",
                    )
                    states, counts = verify(case, row, old.pop((who, m)))
                    archive.update(counts)
                    data[m][i, who] = (case, row, states)
                    stamps.append((i, who, m, origin, read_policy(window)))
                require(not old, "missing matchup")
            require(
                all(len(q) == 286 * len(participants) for q in data.values()),
                "omitted opening",
            )

            def audit(g, key, item):
                require(item[1][1] == g and item[1][0] == key[1], "wrong ruler")

            verdict = choose(data, audit)
            require(not verdict["quarantined"], "do not mix distances")
            for g, batches in data.items():
                inputs = [item[1][-2] for item in batches.values()]
                # Time only an already observed decision, not a synthetic input.
                t = tick()
                guesses = [read_policy(z) for z in inputs]
                timing[arm] += tick() - t
                for ((j, who), (case, row, states)), guess in zip(
                    batches.items(), guesses, strict=True
                ):
                    window = row[-2]
                    reason, options, note = observe(window, states)
                    require(reason == guess, "unstable rule")
                    labels = ["all", "seat" + str(who)]
                    if arm == "current":
                        if who in FOCUS:
                            labels.append("five")
                        if who in (14, 25):
                            labels.append("duo")
                        if who in (14, 25) and "Bard" not in case[2]:
                            labels.append("priorGroup")
                    for wave in (str(1 + group), "both"):
                        for subject in labels:
                            mix(summaries[arm, g, wave, subject, "all"], note)
                            if note["eligible"]:
                                mix(summaries[arm, g, wave, subject, "available"], note)
                        if note["eligible"]:
                            mix(summaries[arm, g, wave, "all", reason], note)
                    if arm == "current" and g == "square" and note["eligible"]:
                        other = "same" if reason == "switch" else "fast"
                        delta = (
                            options["field"]["delivered"] - options[other]["delivered"]
                        )
                        if delta:
                            sign = "plus" if delta > 0 else "minus"
                            k = f"{group + 1}.{reason}.{sign}"
                            if k not in examples:
                                examples[k] = view_case(j, case, row, other)
                            if who in (14, 25):
                                k = f"duo.{reason}.{sign}"
                                if k not in examples:
                                    examples[k] = view_case(j, case, row, other)
                    if arm == "current" and who in (14, 25):
                        tracks.append(
                            [
                                j,
                                who,
                                g,
                                case[0],
                                case[1].index(0),
                                "/".join(case[2]),
                                reason,
                                note["eligible"],
                                *[options[k]["delivered"] for k in ARMS],
                            ]
                        )
            print(arm, group, digest(stamps), flush=True)
        require(next(r, None) is None, "pending roster")
    expected = 2 * 572 * (41 + len(FOCUS))
    require(
        archive["rows"] == expected
        and archive["archived-same"] == archive["archived-fast"] == 2 * 572 * 44
        and archive["archived-key"] == 2 * 572 * 3,
        "wrong comparison",
    )
    for key, c in summaries.items():
        require(
            0 <= c["switched"] <= c["eligible"] <= c["full"] <= c["atEngine"] <= c["n"]
            and c["full"] == sum(c[k] for k in REASONS),
            "bad ledger",
        )
        for tag in ARMS:
            require(
                c[tag + ".aliveOutside"] + c[tag + ".dead"] + c[tag + ".open"]
                == 4 * c["n"]
                and c[tag + ".aliveOutside"]
                == c[tag + ".selfSafe"] + c[tag + ".friends"]
                and c[tag + ".delivered"]
                + c[tag + ".endedDead"]
                + c[tag + ".noDecision"]
                == c["n"],
                "party",
            )
        for a, b in PAIRS:
            target = a + "-" + b + ".delivered"
            require(
                c[a + ".delivered"] - c[b + ".delivered"]
                == c[target + ".more"] - c[target + ".less"],
                "lost switch",
            )
    out.mkdir()
    sample = [
        "n",
        "atEngine",
        "full",
        "eligible",
        "switched",
        "same-person",
        "transport",
        "wound",
        "same-pace",
        "not-available",
        "sameFirstOutcome",
        "twoKeepers",
    ]
    terms = [t + "." + m for t in ARMS for m in MEASURES] + [
        a + "-" + b + "." + field + "." + change
        for a, b in PAIRS
        for field in ("delivered", "acquired")
        for change in ("more", "less")
    ]

    def save(name, header, rows):
        with (out / name).open("x", encoding="utf-8", newline="") as f:
            z = csv.writer(f, lineterminator="\n")
            z.writerow(header)
            z.writerows(rows)

    save(
        "groups.csv",
        ["cohort", "grid", "wave", "population", "sample", *sample, *terms],
        [
            [*k, *[r[col] for col in (*sample, *terms)]]
            for k, r in sorted(summaries.items())
        ],
    )
    save(
        "prior-pair.csv",
        [
            "index",
            "seat",
            "grid",
            "seed",
            "position",
            "partners",
            "choice",
            "different",
            *ARMS,
        ],
        sorted(tracks),
    )
    (out / "cases.json").write_bytes(
        encode(dict(columns=room.OUTPUT, examples=examples))
    )
    cert = dict(
        eligible=False,
        primary="square",
        protocol=proof(),
        verified=archive,
        roster=roster,
        contacts={
            k: sha((directory / "evidence.json").read_bytes())
            for k, directory in [
                ("original", OLDER),
                ("confirm", PANEL),
                ("pairs", EXIT),
            ]
        },
        hashes={
            name: sha((out / name).read_bytes())
            for name in ("groups.csv", "prior-pair.csv", "cases.json")
        },
        observedRuleNS=dict(timing),
        runs=[
            [
                a,
                b,
                digest(v["receipts"]),
                v["wall"],
                v["preparation"],
                v["workers"],
                v["counts"],
            ]
            for (a, b), (_, v) in sorted(manifest.items())
        ],
    )
    (out / "evidence.json").write_bytes(encode(cert))
    print(archive, len(summaries), len(examples))


if __name__ == "__main__":
    summarise([Path(k) for k in sys.argv[2:]], Path(sys.argv[1]))
