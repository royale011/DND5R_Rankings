"""Reproducible local contrasts. No assignment of adventure day points."""

import csv
import json
import sys
from collections import Counter, defaultdict
from fractions import Fraction as F
from itertools import product
from pathlib import Path

from strength.storage import ROOT

from . import chapter_trials as tab
from . import station_attention as attention
from . import station_breach as breach
from . import station_grid as grid
from . import station_lines as lines
from . import station_link as follow
from . import station_pressure as pressure
from . import station_trials as trial
from . import trail_report as prior
from .chain_catalog import read, require
from .live_pilot import sha
from .margin_review import LABELS, classify
from .station_cards import CHOICES, WALL, load
from .station_controls import methods
from .station_party import Yard
from .validation import digest

HERE = Path(__file__).parent
PINS = HERE / "station_sources.json"
HISTORY = ROOT / "docs/work-notes/trail-20261219/history.csv"
MAIN = (
    "sight",
    "blind",
    "holdReaction",
    "waitOnce",
    "noWall",
    "noGrantedWall",
    "nearLimit",
    "forward",
    "step",
    "stepNeed",
)
RATES = {
    "open",
    "untouched",
    "selfDown",
    "none",
    "maintained",
    "interrupted",
    "wall",
    "hold",
    "pattern",
    "stoppedHall",
    "norUp",
    "norDead",
    "allDown",
    "neutralized",
    "anyFall",
    "ownTurn",
    "stunAtHero",
    "priorTell",
    "firstFiend",
    "aimedWithoutTell",
    "secondAfterTell",
    "heroOnlyHere",
    "heroOnlyBefore",
}
VALUES = (
    "open",
    "interrupted",
    "maintained",
    "tried",
    "wall",
    "hold",
    "pattern",
    "lost",
    "stripped",
    "uses",
    "stoppedHall",
    "ownTurn",
    "otherTurns",
    "partyDown",
    "selfDown",
    "othersDown",
    "none",
)
CONTROL = (
    "open",
    "partyDown",
    "selfDown",
    "othersDown",
    "ownTurn",
    "otherTurns",
    "maintained",
    "stunAtHero",
    "priorTell",
    "firstFiend",
    "aimedWithoutTell",
    "secondAfterTell",
    "afterCasting",
    "shotsAtHero",
    "heroOnlyHere",
    "heroOnlyBefore",
)


def verify():
    prior.verify()
    manifest = json.loads(PINS.read_bytes())
    require(
        manifest["source"] == sha(prior.PINS.read_bytes())
        and manifest["history"] == sha(HISTORY.read_bytes()),
        "changed baseline",
    )
    require(
        len(manifest["refs"]) == len({(f, p) for f, p, _ in manifest["refs"]}) == 88, "check source selection"
    )
    for f, p, d in manifest["refs"]:
        require(digest(read(f, p)) == d, "inspect " + f + p)
    for file, d in manifest["producers"].items():
        require(sha((ROOT / file).read_bytes()) == d, "rebuild choice history")
    return manifest


def opened(path, h):
    data = json.loads((path / "sums.json").read_bytes())
    require(digest(data) == h, "confirm changed observation " + path.name)
    return data


def check(r, n):
    require(all(type(a) is int and a >= 0 for a in r.values()), "invalid count")
    require(r["open"] == r["destroyed"] and r["open"] + r["interrupted"] + r["deferred"] <= n, "early breach")
    require(
        r["interrupted"] == r["wall"] + r["pattern"] + r["hold"]
        and r["tried"] == r["effect"] + r["shrug"]
        and r["effect"] == r["lost"] + r["stripped"] + r["endSave"] + r["maintained"],
        "stale control",
    )
    require(
        r["counter"] >= r["prevented"] >= r["stoppedHall"]
        and r["counterHall"] <= r["counter"]
        and r["counterHall"] + r["interrupted"] <= n
        and r["stoppedHall"] <= r["counterHall"],
        "extra reaction",
    )
    require(
        r["retreat"] == 3 * n
        and r["blades"] <= 6 * n
        and r["constrict"] <= n
        and r["pincers"] <= 4 * n
        and r["stuns"] + r["dispel"] + r["pummels"] <= 2 * n,
        "incorrect turns",
    )
    require(
        r["partyDown"] == r["selfDown"] + r["othersDown"] <= 4 * n
        and r["acted"] == r["ownTurn"] + r["otherTurns"] <= 4 * n,
        "unmatched person",
    )
    require(
        r["moved"] == 5 * (r["stepProtected"] + r["stepSpent"] + r["stepDisabled"] + r["stepTried"])
        and r["disengage"] * 5 <= r["moved"] <= 5 * n,
        "unaudited approach",
    )


def trials(name, roster, raw, grids):
    n = trial.SIZES[name]
    arms = trial.conditions(name)
    tags = {g + "/" + label for g, label in product(grids, arms)}
    expected = {t[0] for t in trial.jobs(roster, name)}
    out = defaultdict(dict)
    for key, b, records in raw:
        key = tuple(key)
        require(
            records.keys() == tags and b in trial.SEEDS[name] and b not in out[key], "changed cases or seed"
        )
        for tag, r in records.items():
            check(r, n)
            mode, label = tag.split("/")
            ref = "nearLimit" if label in ("step", "stepNeed", "forward") else "sight"
            require(
                r["preventedBreach"] - r["newBreach"] == records[mode + "/" + ref]["open"] - r["open"],
                "unpaired breach",
            )
        out[key][b] = records
    require(expected == out.keys() and len(raw) == 2 * len(expected), "incomplete submission")
    return dict(out)


def other(raw, series, grids, *, cues):
    out = defaultdict(dict)
    expected = {k for k in series if not cues or k[0] in attention.SEATS}
    tags = (
        {g + "/" + label for g, label in product(attention.CUES, attention.STRATEGIES)}
        if cues
        else set(follow.CASES)
    )
    for key, b, m, records in raw:
        key = tuple(key)
        require(key in expected and m in grids and records.keys() == tags, "wrong roster")
        group = out[key].setdefault(b, {})
        for tag, r in records.items():
            label = m + "/" + tag
            require(label not in group, "duplicate trial")
            arm = tag.split("/")[-1]
            first = series[key][b][m + "/" + arm]
            if not cues or tag.startswith("spell/"):
                require(
                    all(
                        first[q] == r[q]
                        for q in ("open", "interrupted", "maintained", "counterHall", "partyDown", "uses")
                    ),
                    "lost state across turns",
                )
            if cues:
                ref = "nearLimit" if arm in ("nearLimit", "step", "stepNeed", "forward") else "sight"
                control = records[tag.split("/")[0] + "/" + ref]
                require(
                    r["priorTell"] + r["aimedWithoutTell"] == r["stunAtHero"] <= trial.SIZES["fresh"]
                    and r["secondAfterTell"] <= r["priorTell"],
                    "unmatched visible cue",
                )
                require(
                    r["helpedDoor"] - r["hurtDoor"] == control["open"] - r["open"]
                    and r["heroOnlyHere"] - r["heroOnlyBefore"] == r["selfDown"] - control["selfDown"],
                    "unpaired attention",
                )
            else:
                for x, y in product(("keep", "release"), follow.WINDOWS):
                    prefix = x + str(y) + "_"
                    require(
                        r[prefix + "gain"] - r[prefix + "loss"]
                        == r[prefix + "norUp"] - records["blind"][prefix + "norUp"],
                        "unmatched sequence",
                    )
            group[label] = r
    require(expected == out.keys() and len(raw) == len(expected) * len(grids) * 2, "incomplete confirmation")
    return dict(out)


def room(raw, grids):
    expected = set(product(grids, pressure.PLANS, pressure.SEEDS))
    n = pressure.SIZE
    sums = defaultdict(Counter)
    counts = []
    for m, tag, b, turns in raw:
        require((m, tag, b) in expected and tuple(map(int, turns)) == pressure.TURNS, "unverified siege")
        expected.remove((m, tag, b))
        last = 0
        for j, events in turns.items():
            require(
                events["norDead"] + events["norUp"] <= n
                and events["up"] + events["dying"] + events["dead"] <= 5 * n
                and last <= events["open"] <= n
                and events["destroyed"] + events["alreadyThrough"] == events["open"],
                "unmatched room status",
            )
            last = events["open"]
            counts.append({"grid": m, "plan": tag, "batch": b, "turn": j, "count": n, **events})
            sums[m, tag, int(j)].update(events)
    require(not expected, "missing room")
    rows = []
    for (m, tag, j), x in sorted(sums.items()):
        h = pressure.PLANS[tag]
        link = "hammers" if h.attack == "hammers" else "full"
        if j in (1, 2) and h.attack != "passage":
            p = 1 - breach.survival(h.hp, j, link)
            require(
                (F(x["open"], 2 * n) - p) ** 2 <= 36 * p * (1 - p) / (2 * n) + F(1, (2 * n) ** 2),
                "unexpected door timing",
            )
        rows.append({"grid": m, "plan": tag, "turn": j, "count": 2 * n, **dict(x)})
    return counts, rows


def means(name, series, grid, labels, values):
    n = trial.SIZES[name] * 2
    out = []
    for k, g in sorted(series.items()):
        ref = series[tab.REF + (k[3],)]
        for label in labels:
            tag = grid + "/" + label
            a = prior.total(g, tag)
            z = prior.total(ref, tag)
            row = tab.delta(
                {v: F(a[v], n) for v in values}, {v: F(z[v], n) for v in values}, set(values) - RATES
            )
            out.append({**tab.named(k), "study": name, "case": label, **row})
    return out


def linkage(group, grid):
    out = []
    n = trial.SIZES["fresh"] * 2
    for k, series in sorted(group.items()):
        for tag in follow.CASES:
            a = prior.total(series, grid + "/" + tag)
            z = prior.total(group[tab.REF + (k[3],)], grid + "/" + tag)
            for policy, turn in product(("keep", "release"), follow.WINDOWS):
                pref = policy + str(turn) + "_"
                info = tab.delta(
                    {v: F(a[pref + v], n) for v in follow.READ},
                    {v: F(z[pref + v], n) for v in follow.READ},
                    set(follow.READ) - RATES,
                )
                out.append(
                    {
                        **tab.named(k),
                        "case": tag,
                        "focus": policy,
                        "turn": turn,
                        **info,
                        "betterThanBlind": a[pref + "gain"],
                        "worseThanBlind": a[pref + "loss"],
                    }
                )
    return out


def clock_contrast(group, grids):
    """Same time of arrival at the hall in both alternatives.
    The no-warning late-start scenario has no attacker turn yet. Replaying
    the attack only for the informed party introduces an artificial cost.
    """
    rows = []
    size = trial.SIZES["fresh"]
    for k, seq in sorted(group.items()):
        for m, turn, limit in product(grids, follow.WINDOWS, ("keep", "release")):
            prefix = f"{limit}{turn}_"
            batches = []
            for b in trial.SEEDS["fresh"]:
                unseen = seq[b][m + "/blind"]
                seen = seq[b][m + "/sight"]
                before = unseen[prefix + "norUp"]
                after = seen[prefix + "norUp"]
                gain = seen[prefix + "gain"]
                loss = seen[prefix + "loss"]
                require(gain - loss == after - before, "mismatched windows")
                require(
                    before == group[tab.REF + (k[3],)][b][m + "/blind"][prefix + "norUp"],
                    "blind control should have identical defenders",
                )
                batches.append((before, after, gain, loss))
            baseline, aware, benefit, harm = map(sum, zip(*batches, strict=True))
            n = size * 2
            rows.append(
                {
                    **tab.named(k),
                    "grid": m,
                    "focus": limit,
                    "turn": turn,
                    "count": n,
                    "noAttackYet": n,
                    "parallelWithoutIntervention": baseline,
                    "parallelWithOption": aware,
                    "startOnDetection": aware - n,
                    "sharedStart": aware - baseline,
                    "clockOnly": baseline - n,
                    "improved": benefit,
                    "worsened": harm,
                    "directionFlipBoth": all(before < after < size for before, after, _, _ in batches),
                }
            )
    return rows


def pairs(group, scope, comparisons):
    counted = Counter()
    flips = []
    for k, series in group.items():
        if k[1] == "replacement":
            continue
        other = group[tab.REF + (k[3],)]
        for a, b, fields in comparisons:
            for u, v in fields:
                obs = []
                for batch, records in series.items():
                    ref = other[batch]
                    obs.append((records[b][v] - records[a][u], ref[b][v] - ref[a][u]))
                x, y = map(sum, zip(*obs, strict=True))
                label = classify((x, x), (y, y))
                metric = u if u == v else u + " -> " + v
                counted[k[3], metric, a + " -> " + b, label] += 1
                if label.startswith("opposite"):
                    flips.append(
                        {
                            **tab.named(k),
                            "study": scope,
                            "start": a,
                            "end": b,
                            "metric": metric,
                            "own": x,
                            "substitute": y,
                            "net": x - y,
                            "bothBatches": all(classify((d, d), (e, e)) == label for d, e in obs),
                        }
                    )
    rows = tab.summarize(counted, "station-" + scope)
    require(len(flips) == sum(r["opposite-up"] + r["opposite-down"] for r in rows), "missed flip")
    return rows, flips


def compare(group, name, grids, primary):
    fields = {
        "all": ("open", "partyDown", "selfDown", "othersDown", "acted", "maintained"),
        "fresh": ("open", "partyDown", "selfDown", "othersDown", "acted", "maintained"),
        "attention": ("open", "partyDown", "selfDown", "othersDown", "ownTurn"),
        "link": ("keep5_norUp", "keep8_norUp", "keep8_norDead", "release5_norUp", "release8_norUp"),
    }[name]
    columns = [(k, k) for k in fields]
    comparisons = []
    choices = sorted(next(iter(next(iter(group.values())).values())))
    for tag in choices:
        m, case = tag.split("/", 1)
        if m != primary:
            comparisons.append((primary + "/" + case, tag, columns))
            continue
        if name == "attention":
            cue, arm = case.split("/")
            base = cue + ("/nearLimit" if arm in ("step", "stepNeed", "forward") else "/sight")
            if cue != "spell":
                comparisons.append((m + "/spell/" + arm, tag, columns))
        elif name == "link":
            base = "blind"
            comparisons.append((tag, tag, [(f"release{i}_norUp", f"keep{i}_norUp") for i in (5, 8)]))
        else:
            base = "nearLimit" if case in ("step", "stepNeed", "forward") else "sight"
        if case != base and case != "staged":
            comparisons.append((m + "/" + base, tag, columns))
    return pairs(group, name, comparisons)


def history(trends):
    with HISTORY.open(encoding="utf-8-sig") as f:
        rows = list(csv.DictReader(f))
    for tag, a in product(sorted({r["study"] for r in trends}), ("Bard", "Ref")):
        picked = [r for r in trends if r["study"] == tag and r["anchor"] == a]
        c = {q: sum(r[q] for r in picked) for q in LABELS}
        rows.append({"scope": tag + "-" + a, "n": sum(c.values()), **c})
    return rows


def availability(roster):
    result = []
    for key, g in sorted(roster.items()):
        r = {**tab.named(key), "configurations": len(g)}
        for name in CHOICES:
            r[name] = tab.percent(sum(w for h, w in g.items() if name in dict(h.controls)))
        r["adeptWithWall"] = tab.percent(sum(w for h, w in g.items() if h.adept and WALL in dict(h.controls)))
        r["nonAdeptWall"] = tab.percent(
            sum(w for h, w in g.items() if not h.adept and WALL in dict(h.controls))
        )
        r["counterSource"] = tab.percent(sum(w for h, w in g.items() if h.origin.aid.counter is not None))
        result.append(r)
    return result


def witnesses(roster, grid, rooms):
    t = next(t for t in trial.jobs(roster, "fresh") if t[0][0] == "Wizard" and t[0][3] == "Ref")
    items = {}
    for i in range(trial.SIZES["fresh"]):
        if len(items) == 4:
            break
        seed = trial.SEEDS["fresh"][0] * 10000 + i
        party = trial.lineup(trial.draw(t, seed))
        results = {}
        for label in ("sight", "holdReaction", "blind", "nearLimit", "step", "forward"):
            setting = methods()[label]
            game = Yard(grid[setting.span], party, trial.tape(seed), setting, trace=True)
            story = follow.continuation(game, rooms, keep=True)
            results[label] = {
                "order": game.order,
                "uses": [p.uses for p in game.s.people],
                "events": game.log,
                "reason": game.hall_attempt,
                "party": [p.hp for p in game.s.people],
                "turns": story,
                "interior": game.room.log,
            }
        for name, left, right, field in (
            ("first", "blind", "sight", "open"),
            ("reserve", "sight", "holdReaction", "open"),
            ("change", "step", "nearLimit", "selfDown"),
            ("position", "forward", "nearLimit", "selfDown"),
        ):
            if (
                name not in items
                and results[left]["turns"][1][field]
                and not results[right]["turns"][1][field]
            ):
                items[name] = {"seed": seed, "a": left, "b": right, "panels": [results[left], results[right]]}
    require(len(items) == 4, "inspect sample")
    return items


def receipts(series, name):
    count = trial.SIZES[name if name in trial.SIZES else "fresh"]
    return [
        {**tab.named(key), "study": name, "batch": batch, "count": count, "condition": label, **row}
        for key, records in sorted(series.items())
        for batch, sums in sorted(records.items())
        for label, row in sorted(sums.items())
    ]


def build(args):
    *inputs, yard, fresh, room_path, link_path, cue_path, out = args
    require(len(inputs) == 7 and not out.resolve().is_relative_to(ROOT.resolve()), "external location")
    pins = verify()
    cards = load(*inputs, trial.SIGNATURE)
    frames, chosen = trial.setup()
    halls, second = pressure.templates()
    require(chosen == second, "replay all panels with the validated fallback")
    primary = chosen["primary"]
    grid_keys = sorted(frames)
    results = defaultdict(list)

    def read_case(directory, name):
        return opened(directory, pins["runs"][name])

    def emit(name, series):
        trends, flips = compare(series, name, grid_keys, primary)
        results["directions"].extend(trends)
        results["opposite"].extend(flips)

    for name, path in (("all", yard), ("fresh", fresh)):
        cohort = trials(name, cards, read_case(path, ("yard" if name == "all" else "fresh")), grid_keys)
        results["rolls"].extend(receipts(cohort, name))
        results["opening"].extend(means(name, cohort, primary, MAIN, VALUES))
        emit(name, cohort)
    links = other(read_case(link_path, "linked"), cohort, grid_keys, cues=False)
    cues = other(read_case(cue_path, "look"), cohort, grid_keys, cues=True)
    for name, series in (("attention", cues), ("link", links)):
        results[name + "-counts"] = receipts(series, name)
        emit(name, series)
    results["attention"] = means(
        "fresh",
        cues,
        primary,
        [a + "/" + b for a, b in product(attention.CUES, attention.STRATEGIES)],
        CONTROL,
    )
    results["link"] = linkage(links, primary)
    results["clock"] = clock_contrast(links, grid_keys)
    results["exact"] = breach.exact_rows()
    results["pressure-counts"], results["pressure"] = room(read_case(room_path, "room"), grid_keys)
    results["availability"] = availability(cards)
    results["history"] = history(results["directions"])
    results["confirmation"] = [r for r in results["opening"] if r["study"] == "fresh"]
    examples = witnesses(cards, frames[primary], halls[primary])
    out.mkdir()
    files = [
        tab.save(
            out,
            k,
            v,
            compress=k
            in ("rolls", "link-counts", "attention-counts", "opposite", "opening", "pressure-counts"),
        )
        for k, v in results.items()
    ]
    scripts = {
        p.name: sha(p.read_bytes()) for p in sorted(HERE.glob("station_*")) if p.suffix in (".py", ".mjs")
    }
    for k in (
        "rescue_targets.py",
        "pyarados.py",
        "militia_replay.py",
        "militia_saves.py",
        "militia_aid.py",
        "abveku.py",
        "trail_cards.py",
        "grid_geometry.mjs",
    ):
        scripts[k] = sha((HERE / k).read_bytes())
    receipt = {
        "rankEligible": False,
        "sources": sha(PINS.read_bytes()),
        "files": files,
        "script": scripts,
        "selection": chosen,
        "placement": digest(grid.build()[0]),
        "stances": digest(lines.build()[0]),
        "counts": trial.SIZES,
        "batches": trial.SEEDS,
        "pressureSeeds": pressure.SEEDS,
        "pressureCount": pressure.SIZE,
        "snapshots": examples,
    }
    (out / "audit.json").write_text(json.dumps(receipt, indent=2, sort_keys=True) + "\n", encoding="utf8")
    return [r[:2] for r in files]


if __name__ == "__main__":
    print(build(list(map(Path, sys.argv[1:]))))
