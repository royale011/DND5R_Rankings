"""Only archived public observations. No game code, new openings or rerolls."""

import csv
import gzip
import hashlib
import json
import lzma
from collections import Counter, defaultdict
from itertools import combinations, product
from pathlib import Path

DOC = Path(__file__).resolve().parents[2] / "docs/work-notes"
BASE = "volunteers-20261225"
FOLLOW = "volunteer-confirm-20261225"
EXIT = "volunteer-exit-20261225"
RELIEF = "volunteer-rescue-20261225"
DIST = ("square", "alternating")
TASKS = ("station", "colossus")
SIDES = ("range", "confirmation")
ROLE = (25, 14)
PHASES = {
    "station": ("patrol", "arrived", "clear", "reach", "attempt", "back"),
    "colossus": ("den", "mouth", "ready", "acquired", "departed"),
}
COSTS = ("open", "dead", "slots", "paid")
SEEDS = (947531, 947561, 362041, 362057)


def need(value, msg):
    if not value:
        raise ValueError(msg)


def sha(f):
    return hashlib.sha256(f.read_bytes()).hexdigest()


def read(f):
    return json.loads(f.read_bytes())


def raw_csv(p):
    with (gzip.open if p.suffix == ".gz" else open)(
        p, "rt", encoding="utf-8-sig", newline=""
    ) as h:
        return list(csv.DictReader(h))


def packed(p):
    with lzma.open(p) as f:
        for s in f:
            yield json.loads(s)


def checked(root, files, p, n):
    folder = root / p
    v = folder / "evidence.json"
    a = read(v)
    data = folder / n
    expected = next((h for k, _, h in a["files"] if k == n), a.get(n, a.get("tape")))
    need(
        expected and sha(data) == expected and not a.get("rankEligible"), "archive " + n
    )
    files[str(v.relative_to(root))] = sha(v)
    files[str(data.relative_to(root))] = expected
    return data


def outcome(raw, fields, t, pre=False, tail=None):
    if pre:
        core = raw[-1][: len(fields)]
        marks = None
    else:
        core, marks, tail = raw
    z = dict(zip(fields, core, strict=True))
    need(
        z["safe"] + z["open"] + z["dead"] == 4
        and z["confirmed"].bit_count() == z["safe"]
        and z["loss"].bit_count() == z["dead"]
        and not z["confirmed"] & z["loss"],
        "preliminary masks",
    )
    z.update(finish=z["task"], attempt=0, back=0)
    if t == "station":
        need(
            0 <= z["patrol"] <= 3
            and z["task"] <= z["reach"] <= z["clear"] <= z["arrived"] <= 1
            and bool(tail) == bool(z["arrived"] and not z["task"]),
            "station",
        )
        if tail and tail[2]:
            options = tail[2]
            ans = options.get("fork", options["wait"])
            need(
                not ans["dead"] & ans["safe"] and (ans["dead"] | ans["safe"]) <= 15,
                "observer",
            )
            z.update(
                finish=ans["met"],
                attempt=int("fork" in options),
                back=ans["back"],
                dead=ans["dead"].bit_count(),
                safe=ans["safe"].bit_count(),
            )
            z["open"] = 4 - z["dead"] - z["safe"]
        z["first"] = z["patrol"]
    else:
        need(
            not tail
            and 0
            <= z["task"]
            <= z["reach"]
            <= z["departed"]
            <= z["acquired"]
            <= z["ready"]
            <= z["mouth"]
            <= z["den"]
            <= 1,
            "colossus",
        )
        z["first"] = 3 * z["acquired"]
    if marks is not None:
        need(z["finish"] == marks[5], "late handoff")
    z["saved"] = z["safe"]
    z["spent"] = z["slots"]
    return z


def rescue(archive, unpatched, audit, index, form, mode, fields):
    f, g, (road, panel) = archive
    need((form, mode) == (f, g) and unpatched[1] == "station", "changed milestone")
    (
        saved,
        loss,
        passengers,
        members,
        gone,
        cast,
        scroll,
        spent,
        actor,
        signal,
        cleared,
        _,
        bills,
    ) = road
    need(saved | loss <= 7 and not saved & loss, "militia")
    if panel is None:
        need(
            members | gone == 15
            and not members & gone
            and cast + scroll == len(bills) == 1,
            "unverified travel",
        )
        z = Counter(
            finish=0,
            saved=members.bit_count(),
            dead=gone.bit_count(),
            open=0,
            slots=spent,
        )
    else:
        if panel[0][1]:
            change = audit.pop(("respond", index, mode))
            need(
                change["known"] == panel[1][5]
                and change["same"] == (change["changed"] is None),
                "garrison",
            )
            panel = change["changed"] or panel
            need(panel[1][5] == change["now"], "shelter")
        z = Counter(outcome(panel, fields, "station"))
        need(z["first"] == saved.bit_count(), "not the same patrol")
    dict.update(
        z,
        first=saved.bit_count(),
        roadDead=loss.bit_count(),
        roadOpen=3 - (saved | loss).bit_count(),
        trip=cast + scroll,
        clear=cleared,
    )
    z["spent"] = z["slots"]
    z["value"] = (z["first"] + 9 * z["finish"]) / 12
    return z


def archive(root=DOC):
    evidence = {}

    def get(tag, k):
        return checked(root, evidence, tag, k)

    seats = raw_csv(get(BASE, "parties.csv"))
    need(
        [int(z["index"]) for z in seats] == list(range(41))
        and seats[0]["identity"] == "Ref"
        and [seats[r]["identity"] for r in ROLE]
        == ["Paladin/Oath of Devotion/XPHB", "Barbarian/Path of the Berserker/XPHB"],
        "wrong roles",
    )
    names = [z["identity"] for z in seats[1:14]]
    trios = tuple(combinations(sorted(names), 3))
    fields = read(root / BASE / "evidence.json")["outcome"]
    early = packed(get(BASE, "trials.jsonl.xz"))
    later = packed(get(FOLLOW, "confirm.jsonl.xz"))
    alternate = packed(get(EXIT, "movements.jsonl.xz"))
    arrival = packed(get(RELIEF, "departure.jsonl.xz"))
    move_columns = read(root / EXIT / "evidence.json")["fields"]
    waves = (raw_csv(get(BASE, "roster.csv")), raw_csv(get(FOLLOW, "rotation.csv")))
    counts = defaultdict(Counter)
    teamsets = defaultdict(dict)
    methods = defaultdict(dict)
    relief = defaultdict(dict)
    assigned = Counter()
    ids = set()

    def update(task, m, wave, index, j, x):
        for batch in ("all", "ab"[wave % 2]):
            a = counts[task, m, index, j, batch]
            for k in ("finish", "dead", "open", "first", "saved", "spent"):
                a[k] += x[k]
            a["n"] += 1

    for pop, rows in enumerate(waves):
        need(len(rows) == 572, "incomplete block")
        for j, frame in enumerate(rows):
            wave = 2 * pop + j // 286
            seed = int(frame["seed"])
            trio = tuple(sorted(frame["party"].split("/")))
            need(
                int(frame["ordinal"]) == j
                and seed == SEEDS[wave] * 10000 + j % 286
                and seed not in ids
                and trio in trios
                and sorted(frame["order"]) == list("0123")
                and frame["order"][int(frame["seat"])] == "0",
                "bad key",
            )
            ids.add(seed)
            phase, s, items = next(later)
            need(s == seed and phase == SIDES[pop], "wrong phase")
            if pop == 0:
                y, base, post, profiles = next(early)
                need(
                    y == s
                    and len(items) == 8
                    and len(base) == 56
                    and len(profiles) == 108,
                    "earlier",
                )
                changes = {(tuple(k), t, m): value for k, t, m, stat, value in items}
                extra = {(k, m): h for k, m, h in post}
                items = base + profiles
                for u in range(2):
                    next(alternate)
            else:
                y, movement = next(alternate)
                zz, a, preserved, d = next(arrival)
                need(y == zz == s and len(movement) == len(a) == 82, "confirmed")
                amendments = {
                    (name, i, m): c for name, i, m, c in d if name == "respond"
                }
                need(len(items) == 164, "incomplete panel")
            for task, mode in product(TASKS, DIST):
                mi = DIST.index(mode)
                xg = teamsets[task, mode, wave]
                need(trio not in xg, "duplicate class triplet")
                points = []
                controls = []
                late_scores = []
                for index, person in enumerate(seats):
                    row = items[4 * index + 2 * TASKS.index(task) + mi]
                    if pop == 0:
                        name, form, t, g, raw, *_ = row
                        if index < 14:
                            need(name == person["identity"], "ordinary")
                            z = outcome(
                                raw,
                                fields,
                                task,
                                True,
                                extra.pop((name, g), None) if t == "station" else None,
                            )
                        else:
                            need(
                                name
                                == [
                                    person["identity"],
                                    person["role"],
                                    person["variant"],
                                ],
                                "full identity",
                            )
                            z = outcome(
                                changes.pop((tuple(name), t, g), raw), fields, task
                            )
                    else:
                        form, t, g, raw, _, _ = row
                        z = outcome(raw, fields, task)
                        if t == "colossus" and index in ROLE:
                            h, grid, (began, fast) = movement[index * 2 + mi]
                            intro, other = [
                                dict(zip(move_columns, u, strict=True))
                                for u in (began, fast)
                            ]
                            need(
                                h == index
                                and grid == g
                                and intro["delivered"] == z["finish"]
                                and intro["engine"] == other["engine"] == z["ready"],
                                "first contact",
                            )
                            controls.append((index, other["delivered"]))
                        if t == "station":
                            r = rescue(
                                a[index * 2 + 1 - mi],
                                row,
                                amendments,
                                index,
                                form,
                                g,
                                fields,
                            )
                            update("mission", g, wave, "response", index, r)
                            late_scores.append(r)
                    need((t, g) == (task, mode), "day mismatch")
                    update(t, g, wave, phase, index, z)
                    points.append(z)
                if pop:
                    if task == "colossus":
                        methods[mode, wave][trio] = dict(controls)
                    else:
                        relief[mode, wave][trio] = late_scores
                xg[trio] = points
            if pop:
                need(not amendments, "unmatched shelter")
            else:
                need(not changes and not extra, "unmatched continuation")
    for gen in [early, later, alternate, arrival]:
        need(next(gen, None) is None, "trailing data")
    for key, cells in [*teamsets.items(), *relief.items()]:
        need(
            set(cells) == set(trios) and all(len(z) == 41 for z in cells.values()),
            "partial observations",
        )
    for area, ts in [(FOLLOW, "validation.csv"), (RELIEF, "rescue.csv")]:
        for row in raw_csv(get(area, ts)):
            if row.get("arm", "live") != "live":
                continue
            k = (
                row.get("day", "mission"),
                row["grid"],
                row.get("trial", "response"),
                int(row["index"]),
                row["batch"],
            )
            z = counts.pop(k)
            need(
                z["n"] == int(row["count"])
                and all(
                    z[h] == int(row[h])
                    for h in ["first", "finish", "saved", "dead", "open", "spent"]
                ),
                ("official totals", k, z),
            )
            assigned[area] += 1
    need(not counts and len(ids) == 1144 and len(teamsets) == 16, "missing intervals")
    return (
        trios,
        teamsets,
        methods,
        relief,
        dict(
            files=evidence,
            verified=assigned,
            identities=[[s["identity"], s["variant"]] for s in seats],
        ),
    )


if __name__ == "__main__":
    import sys

    q, r, h, p, v = archive(Path(sys.argv[1]))
    print(len(q), len(r), len(h), len(p), v["verified"])
