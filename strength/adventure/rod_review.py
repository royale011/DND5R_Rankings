"""Accept only whole trajectories. A successful extraction does not itself imply a successful return."""

import json
import lzma
import sys
from collections import Counter, defaultdict
from pathlib import Path

from strength.adventure import (
    assignment_entry,
    exit_confirm,
    exit_masks,
    origin_results,
    style_report,
)
from strength.adventure import linked_rod as rod
from strength.adventure.captive_report import data
from strength.adventure.chain_catalog import require
from strength.adventure.chapter_trials import save
from strength.adventure.ironrot_grid import gap
from strength.adventure.live_pilot import ROOT, sha
from strength.adventure.validation import digest, encode

PUBLIC = ROOT / "docs/work-notes/rod-bearer-20261226"
TAPE = "objects.jsonl.xz"
PLANS = ("prior", *rod.POSITIONS)
FIELDS = (
    "n",
    "engine",
    "acquired",
    "pieceOut",
    "missingSecond",
    "missingStores",
    "atDoor",
    "delivered",
    "dead",
    "selfSafe",
    "friends",
    "open",
    "crossed",
    "selected",
    "combine",
    "exposed",
    "response",
    "blocked",
    "disengage",
    "wind",
    "risk",
    "recover",
    "relay",
    "won",
    "lost",
)


def event_checks(items, grid, policy):
    counts = Counter()
    used = set()
    for t, actor, reason, *data_ in items:
        require(1 <= t <= 9 and actor in range(4), "unverified turn")
        counts[reason] += 1
        if reason == "combine":
            require(
                policy != "relay"
                and data_[0][2] == 85
                and counts[reason] == 1
                and not (policy == "clear" and data_[1]),
                "second combination or no action",
            )
            counts["exposed"] += data_[1]
        elif reason == "relay":
            require(policy == "relay" and data_[0][2] == 85, "not available")
        elif reason == "recover":
            require(counts["combine"] == 1 and data_[1] in range(4), "loose fragment")
        elif reason == "response":
            i, at, old, new, face, before, damage, after = data_
            require(
                i not in used
                and counts["risk"]
                and 1 <= face <= 20
                and before > 0
                and damage >= 0
                and after >= 0
                and gap(grid, at, old) <= 10 < gap(grid, at, new)
                and gap(grid, old, new) == 5
                and at[2] == old[2] == 85,
                "unpaid opportunity",
            )
            used.add(i)
            counts["blocked"] += int(not after)
        else:
            start, end, limit, spent, source, final, stop = data_
            require(
                policy in ("press", "nimble")
                and counts["combine"] == 1
                and reason in ("wind", "risk", "disengage")
                and (policy == "nimble" or reason == "risk")
                and start - end == int(reason == "wind")
                and end >= 0
                and 0 <= spent <= final <= limit
                and source <= stop,
                "invalid motion",
            )
    require(
        counts["risk"] + counts["disengage"] + counts["wind"]
        == (counts["exposed"] if policy in ("press", "nimble") else 0),
        "double action",
    )
    return counts


def result(values, who, slot):
    x = dict(zip(rod.FIELDS, values, strict=True))
    require(
        0
        <= x["delivered"]
        == bool(x["crossed"])
        <= x["atDoor"]
        <= x["pieceOut"]
        <= x["acquired"]
        <= x["engine"]
        <= 1
        and x["atDoor"] + x["missingSecond"] + x["missingStores"] == x["pieceOut"]
        and x["arrived"] <= x["paid"],
        "impossible gate",
    )
    life = exit_masks.verify(
        who,
        slot,
        x
        | {
            "heroOut": bool(who[0] & (1 << slot)),
            "heroDead": bool(who[3] & (1 << slot)),
        },
    )
    return Counter(x) | life


def evaluate(expected, part, g, slot, mode, cell, policy):
    entry, _pin, baseline, masks, extra = part
    require(
        mode == entry
        and expected["engine"] == len(extra) // len(rod.POSITIONS)
        and len(extra) == expected["engine"] * len(rod.POSITIONS)
        and masks == cell,
        "earlier mode",
    )
    if policy == "prior" or not extra:
        values, who, notes = baseline, masks, []
    else:
        values, who, notes = extra[rod.POSITIONS.index(policy)]
    require(
        values[:2] == baseline[:2] and (notes or (values == baseline and who == masks)),
        "altered earlier acquisition",
    )
    stats = result(values, who, slot)
    stats.update(event_checks(notes, g, policy))
    stats.update(
        n=1,
        selected=int(bool(notes)),
        won=int(stats["delivered"] > expected["delivered"]),
        lost=int(stats["delivered"] < expected["delivered"]),
    )
    return stats


def observations(folder):
    with (
        lzma.open(style_report.PUBLIC / style_report.read.TAPE) as before,
        lzma.open(origin_results.PUBLIC / origin_results.TAPE) as other,
        lzma.open(folder / TAPE) as f,
    ):
        for j, (case, line, alternate, trial) in enumerate(
            zip(rod.trial.cases(), before, other, f, strict=True)
        ):
            seed, slot, panels = json.loads(trial)
            require(seed == case[0] and slot == case[1].index(0), "wrong seat")
            queue = iter(panels)
            for label, name, source in (
                ("original", "rotations", line),
                ("farmer", "archers", alternate),
            ):
                n, p, teams = json.loads(source)
                require(n == seed and p == slot, "wrong trial")
                for style, tag, _, _, rolls in teams:
                    for g, _, paths, _, _, proof in rolls:
                        a, b, c, d, h, sides = next(queue)
                        require(
                            (a, b, c, d, h) == (label, style, tag, g, digest(paths))
                            and [v[:2] for v in sides] == [t[:2] for t in proof],
                            "changed decision",
                        )
                        pin, record = exit_confirm.saved()[
                            name, seed, slot, style, tag, g
                        ]
                        require(pin == h, "different exits")
                        baseline = assignment_entry.outcomes(paths)
                        for mode, x, part, cell in zip(
                            ("same", "fast"), baseline, sides, record, strict=True
                        ):
                            require(
                                all(
                                    x[k] == v
                                    for k, v in zip(rod.FIELDS, part[2], strict=True)
                                ),
                                "changed metrics",
                            )
                            yield (
                                j,
                                label,
                                style,
                                tag,
                                g,
                                mode,
                                {
                                    key: evaluate(x, part, g, slot, mode, cell, key)
                                    for key in PLANS
                                },
                            )
            require(next(queue, None) is None, "unscored assignment")


def summarize(folder):
    tables = defaultdict(Counter)
    checks = defaultdict(Counter)
    for j, origin, style, tag, g, mode, arms in observations(folder):
        for policy, t in arms.items():
            for batch in ("all", "a" if j < 286 else "b"):
                tables[origin, style, tag, g, mode, batch, policy].update(t)
            checks[policy].update(t)
    rows = []
    for k, t in sorted(tables.items()):
        source, role, tag, g, mode, batch, policy = k
        n = t["n"]
        old = tables[*k[:-1], "prior"]
        require(
            n == (572 if batch == "all" else 286)
            and t["delivered"] - old["delivered"] == t["won"] - t["lost"]
            and t["selfSafe"] + t["friends"] + t["dead"] + t["open"] == 4 * n,
            "lost observations",
        )
        rows.append(
            {
                "input": source,
                "style": role,
                "name": tag,
                "grid": g,
                "exit": mode,
                "batch": batch,
                "policy": policy,
                **{name: t[name] for name in FIELDS},
                "rankEligible": False,
            }
        )
    return {
        "movement": rows,
        "totals": [
            {"policy": p, **{k: t[k] for k in FIELDS}, "rankEligible": False}
            for p, t in checks.items()
        ],
    }


def meta(out):
    return {
        "rankEligible": False,
        "trial": rod.stamp(),
        "reader": sha(Path(__file__).read_bytes()),
        "prior": [
            sha((m.PUBLIC / "evidence.json").read_bytes())
            for m in (style_report, origin_results, exit_confirm)
        ],
        "data": sha((out / TAPE).read_bytes()),
    }


def publish(src, out):
    require(
        (src / "inputs.txt").read_bytes() == encode(rod.stamp())
        and not out.exists()
        and not out.resolve().is_relative_to(ROOT.resolve()),
        "verified source only",
    )
    out.mkdir()
    with lzma.open(out / TAPE, "wb", preset=4) as f:
        for j in range(572):
            f.write((src / f"{j}.json").read_bytes() + b"\n")
    results = [save(out, k, z) for k, z in summarize(out).items()]
    (out / "evidence.json").write_bytes(encode(meta(out) | {"tables": results}) + b"\n")


def verify(out=PUBLIC):
    expected = json.loads((out / "evidence.json").read_bytes())
    tables = expected.pop("tables")
    require(encode(expected) == encode(meta(out)), "misbound proof")
    for (k, rows), (name, n, h) in zip(summarize(out).items(), tables, strict=True):
        require(
            k + ".csv" == name
            and len(rows) == n
            and sha((out / name).read_bytes()) == h
            and data(out / name)
            == [{key: str(v) for key, v in row.items()} for row in rows],
            "incorrect movement",
        )
    return sum(s[1] for s in tables)


if __name__ == "__main__":
    args = list(map(Path, sys.argv[1:]))
    if len(args) == 2:
        publish(*args)
    else:
        print(verify(*args))
