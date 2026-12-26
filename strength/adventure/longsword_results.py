"""A paid close-weapon switch and its incremental benefit. Do not conflate the two."""

import json
import lzma
from collections import Counter, defaultdict

from strength.adventure import ability_outcomes as study
from strength.adventure import ability_summary as evaluation
from strength.adventure import longsword_control as sword
from strength.adventure.chain_catalog import require

FIRST = "weapons.jsonl.xz"
SECOND = "weapon-station.jsonl.xz"
PHASES = ("short", "long", "mastery")
COMPARE = (("short", "long"), ("long", "mastery"), ("short", "mastery"))


def events(arm, evidence):
    require(
        {"trail", "den"} <= evidence.keys() <= set(study.trial.SITES[:5]),
        "missing paid front",
    )
    for room, seen in evidence.items():
        z = Counter(seen)
        require(
            seen.keys() <= {"hits", "fresh", "consumed", "proficiency"}
            and all(type(k) is int and k >= 0 for k in seen.values())
            and z["fresh"] <= z["consumed"] <= z["hits"]
            and z["proficiency"] <= z["hits"]
            and (arm == "mastery" or not z["proficiency"]),
            "mastery timing",
        )
        yield room, z


def read_items(grid, items, slot, repeats, used, seed):
    require(
        len(items) == 4 and items[1] == items[2], "parent differs from disabled card"
    )
    stats = {}
    for arm, (z, paths, counts) in zip(sword.ARMS, items, strict=True):
        if arm == "control":
            continue
        _, scored, _ = study.episodes(
            "reserve", "off", z, {}, slot, repeats.pop((grid, arm), [])
        )
        require(("station" in counts) == bool(scored[0]["arrived"]), "changed contact")
        for room, v in events(arm, counts):
            t = used[grid, arm, room]
            t.update(v)
            t["starts"] += 1
            t["activated"] += int(bool(v["proficiency"]))
        for n in evaluation.REPEATS:
            stats["road", n, arm] = study.field(scored, n)
        people = study.exit_confirm.identities(
            "blades", seed, slot, arm, "", grid, paths
        )
        for k, item, who in zip(
            study.AREAS[1:], study.paired.validate_modes(paths), people, strict=True
        ):
            stats[k, 1, arm] = study.colossus(item, who)
    return stats


def total(folder):
    values = defaultdict(Counter)
    hits = defaultdict(Counter)
    with (
        lzma.open(folder / FIRST) as raw,
        lzma.open(folder / SECOND) as reruns,
        lzma.open(folder / study.OPEN) as main,
    ):
        for j, (seed, order, _crew) in enumerate(sword.pilot.draws()):
            first, who, mass, rows = json.loads(next(raw))
            check, member, obs = json.loads(next(reruns))
            old, seat, base = json.loads(next(main))
            prior = next(v[3] for v in base if v[0] == "viking")
            require(
                seed == first == check == old
                and member == who == order.index(0) == seat
                and mass[0] >= 0
                and mass[1] == prior[1] - sword.LOAD
                and mass[2:] == prior[2:]
                and [x[0] for x in rows] == list(study.GRIDS),
                "changed opening or load",
            )
            repeats = {(g, a): p for g, a, p in obs}
            require(len(repeats) == len(obs), "duplicate sword arm")
            for grid, items in rows:
                stats = read_items(grid, items, seat, repeats, hits, seed)
                for (area, n, arm), left in stats.items():
                    for group in ("all", "a" if j < 286 else "b"):
                        t = values[grid, area, n, arm, group]
                        t.update(left)
                        for before, after in COMPARE:
                            if arm != after:
                                continue
                            right = stats[area, n, before]
                            for k in (
                                "lower",
                                "first",
                                "arrived",
                                "finish",
                                *study.FIELDS,
                            ):
                                t[before + "Plus" + k] += max(0, left[k] - right[k])
                                t[before + "Minus" + k] += max(0, right[k] - left[k])
            require(not repeats, "unpaired station")
        require(
            not raw.read(1) and not reruns.read(1) and not main.read(1), "extra record"
        )
    rows = []
    for (g, area, n, arm, group), t in sorted(values.items()):
        for before, after in COMPARE:
            if arm != after:
                continue
            base = values[g, area, n, before, group]
            size = t["starts"]
            require(
                size == base["starts"] == (572 if group == "all" else 286), "lost party"
            )
            row = {
                "grid": g,
                "mission": area,
                "repeat": n,
                "batch": group,
                "before": before,
                "after": after,
                "starts": size,
                "scale": (12 if area == "road" else 1) * n * size,
                "rankEligible": False,
            }
            for k in ("lower", "first", "arrived", "finish", *study.FIELDS):
                more, less = t[before + "Plus" + k], t[before + "Minus" + k]
                require(t[k] - base[k] == more - less, "unpaired result")
                for suffix, x in (
                    ("Before", base[k]),
                    ("After", t[k]),
                    ("Plus", more),
                    ("Minus", less),
                ):
                    row[k + suffix] = x if k in t else ""
            rows.append(row)
    contacts = [
        {
            "grid": g,
            "arm": arm,
            "room": room,
            **{
                k: t[k]
                for k in (
                    "starts",
                    "hits",
                    "consumed",
                    "fresh",
                    "proficiency",
                    "activated",
                )
            },
            "rankEligible": False,
        }
        for (g, arm, room), t in sorted(hits.items())
    ]
    return {"weapons": rows, "contacts": contacts}
