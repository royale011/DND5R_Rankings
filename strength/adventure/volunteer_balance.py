"""Independent confirmation. Hold each trio, all four positions and every starting cost fixed."""

import json
import lzma
import sys
from collections import Counter, defaultdict
from contextlib import nullcontext
from itertools import product
from pathlib import Path

from strength.adventure.captive_report import data
from strength.adventure.chain_catalog import require
from strength.adventure.chapter_trials import save
from strength.adventure.live_pilot import ROOT, sha
from strength.adventure.validation import encode

if __package__:
    from . import volunteer_confirm as draw
    from . import volunteer_panel as panel
else:
    import volunteer_confirm as draw
    import volunteer_panel as panel

led = panel.ledger
terms = led.checks
TAPE = "confirm.jsonl.xz"
FARM = "recheck.json"
HERE = Path(__file__).parent
PUBLIC = ROOT / "docs/work-notes/volunteers-20261225"
SITE = PUBLIC.parent / "volunteer-confirm-20261225"


def code():
    return {
        p.name: sha(p.read_bytes())
        for p in (
            HERE / "volunteer_confirm.py",
            HERE / "volunteer_range.py",
            Path(__file__),
        )
    }


def extra(shot, result):
    if shot:
        require(
            shot["possible"] == shot.get("held", 0) + shot.get("aim", 0),
            "unpaid movement",
        )
        result["choice"] = 1
    else:
        result["choice"] = 0


def load_file(p, seed):
    s, r = json.loads((p / (str(seed) + ".json")).read_bytes())
    require(s == seed, "wrong opening")
    return r


def collect(src, folder, first, out):
    require(
        not out.resolve().is_relative_to(ROOT.resolve()) and not out.exists(),
        "new external folder",
    )
    out.mkdir()
    deck, people, cfg = led.prepare(src)
    raw = json.loads((first / "receipts.json").read_bytes())
    require(raw["deck"] == deck and raw["inventory"] == people, "different roster")
    cards, opt, boards, cost = cfg
    menu = led.bundles(deck)
    meet = []
    with lzma.open(out / TAPE, "wb", preset=4) as dest:
        for phase, cases in (
            ("range", led.base.groups.cases("fresh")),
            ("confirmation", draw.fresh()),
        ):
            location = folder / phase
            require(
                {q.name for q in location.iterdir()}
                == {str(c[0]) + ".json" for c in cases},
                "incomplete run",
            )
            for c in cases:
                seed = c[0]
                rows = load_file(location, seed)
                current, hero = led.base.groups.crew(c, opt)
                options = {k: (j, ship) for k, j, ship in led.assigned(c, menu)}
                for j, r in enumerate(rows):
                    if phase == "range":
                        key, d, m, _stats, live = r
                        key = tuple(key)
                    else:
                        key = tuple(deck[j // 4][0])
                        _, d, m, live, _stats, _ = r
                    if (
                        d != "station"
                        or not live[1][led.crew.METRICS.index("delivery")]
                    ):
                        continue
                    ix, plan = options[key]
                    h = current[hero] = cards[key][ix][0]
                    active = h.far and h.far.name in draw.firing.FOCUS
                    with (
                        draw.firing.stop_short(hero, h, Counter())
                        if active
                        else nullcontext()
                    ):
                        trace = led.proof.station_witness(
                            key,
                            tuple(current),
                            hero,
                            seed,
                            boards[m],
                            cost,
                            m,
                            plan,
                            terms.details(live[0]),
                        )
                    meet.append(
                        {
                            "trial": phase,
                            "seed": seed,
                            "index": list(cards).index(key),
                            "grid": m,
                            **trace,
                        }
                    )
                dest.write(encode([phase, seed, rows]) + b"\n")
    (out / FARM).write_bytes(encode(meet) + b"\n")
    print("verified delivery", len(meet))


def scan(first, folder):
    packs = json.loads((first / "receipts.json").read_bytes())["deck"]
    deck = led.bundles(packs)
    order = [k for k, _ in deck.values()]
    meetings = json.loads((folder / FARM).read_bytes())
    witnesses = {(x["seed"], x["index"], x["grid"]): x for x in meetings}
    require(len(witnesses) == len(meetings), "duplicate proof")
    known = led.base.groups.cases("fresh")
    fresh = draw.fresh()
    current = panel.audit_groups(fresh)
    require({r[0] for r in known}.isdisjoint(r[0] for r in fresh), "reused dice")
    targets = [
        i
        for i, k in enumerate(order)
        if k[0].endswith(("Pistolero 中程炮手", "魔法装备武器平台"))
    ]
    require(len(targets) == 2, "check short weapons")

    def record(tape, phase, c):
        tag, seed, rows = json.loads(next(tape))
        require(tag == phase and seed == c[0], "wrong rotation")
        return rows

    reports = []
    shifts = []
    signs = []
    with (
        lzma.open(first / "trials.jsonl.xz") as old,
        lzma.open(folder / TAPE) as replay,
    ):
        for phase, cases in (("range", known), ("confirmation", fresh)):
            totals = defaultdict(Counter)
            for n, c in enumerate(cases):
                s, order_, _ = c
                slot = order_.index(0)
                extra_rows = record(replay, phase, c)
                if phase == "range":
                    seed, basic, post, special = json.loads(next(old))
                    require(seed == s, "missing previous day")
                    after = {(who, m): x for who, m, x in post}
                    shorter = {
                        (tuple(k), d, m): (x, st) for k, d, m, st, x in extra_rows
                    }
                    require(len(shorter) == len(extra_rows) == 8, "duplicate extras")
                    allrows = basic + special
                else:
                    allrows = extra_rows
                it = iter(allrows)
                for idx, (key, hand, _) in enumerate(led.assigned(c, deck)):
                    for d, m in product(terms.DAYS, terms.MODES):
                        r = next(it)
                        alt = None
                        if phase == "range":
                            label, i, day, mode = r[:4]
                            require(
                                label == key[0] if idx < 14 else tuple(label) == key,
                                "changed position",
                            )
                            if idx < 14:
                                branch = (
                                    after.pop((label, m), None)
                                    if d == "station"
                                    else None
                                )
                                y = terms.entry(
                                    d,
                                    slot,
                                    r[4][-1][: len(led.base.DETAIL)],
                                    after=branch,
                                    resolved=True,
                                )
                                st = {}
                            else:
                                x, st = shorter.pop((key, d, m), (r[4], {}))
                                if idx in targets:
                                    alt = panel.named(d, slot, r[4])
                                y = panel.named(d, slot, x)
                        else:
                            i, day, mode, x, st, peer = r
                            y = panel.named(d, slot, x)
                            if peer:
                                alt = panel.named(d, slot, peer)
                        require(
                            i == hand
                            and d == day
                            and m == mode
                            and (alt is not None) == (idx in targets),
                            "different event",
                        )
                        extra(st, y)
                        if (
                            d == "station"
                            and y["finish"]
                            and (phase == "confirmation" or idx in targets)
                        ):
                            e = witnesses.pop((s, idx, m))
                            require(
                                e["trial"] == phase
                                and e["nor"]
                                and e["opponents"] == 7
                                and (e["court"] or e["office"])
                                and (e["when"] == "late") == bool(y["late"]),
                                "wrong engagement",
                            )
                        for part in ("ab"[n // 286], "all"):
                            totals[part, m, d, key, "live"].update(y)
                            if alt is not None:
                                oldrow = totals[part, m, d, key, "close"]
                                oldrow.update(alt)
                                oldrow["gained"] += int(y["finish"] > alt["finish"])
                                oldrow["lost"] += int(y["finish"] < alt["finish"])
                require(next(it, None) is None, "extra seat")
                if phase == "range":
                    require(not after and not shorter, "unmatched supplement")
            for row in terms.report(totals, order):
                reports.append(
                    dict(
                        trial=phase,
                        **row,
                        **{
                            k: row.get(k, 0)
                            for k in ("choice", "gained", "lost")
                            if k not in row
                        },
                    )
                )
            for x in terms.sensitivity(totals, order):
                shifts.append(dict(trial=phase, **x))
            for x in terms.switches(totals, order):
                signs.append(dict(trial=phase, **x))
        require(
            not replay.read(1) and not old.read(1) and not witnesses, "missing replays"
        )
    return {
        "validation": reports,
        "meetings": meetings,
        "pairs": shifts,
        "directions": signs,
        "rotation": current,
    }


def build(first, folder, out):
    require(
        not out.resolve().is_relative_to(ROOT.resolve()) and not out.exists(),
        "new output only",
    )
    out.mkdir()
    stamps = {
        "code": code(),
        "prior": sha((first / "evidence.json").read_bytes()),
        "rankEligible": False,
    }
    for name in (TAPE, FARM):
        b = (folder / name).read_bytes()
        (out / name).write_bytes(b)
        stamps[name] = sha(b)
    tables = scan(first, out)
    stamps["files"] = [
        save(out, k, t, compress=k in ("directions", "pairs"))
        for k, t in tables.items()
    ]
    (out / "evidence.json").write_bytes(encode(stamps) + b"\n")
    print([(k, len(t)) for k, t in tables.items()])


def verify(first=PUBLIC, folder=SITE):
    meta = json.loads((folder / "evidence.json").read_bytes())
    require(
        meta["code"] == code()
        and not meta["rankEligible"]
        and meta["prior"] == sha((first / "evidence.json").read_bytes()),
        "stale study",
    )
    require(
        {p.name for p in folder.iterdir()}
        == {FARM, TAPE, "evidence.json", *(r[0] for r in meta["files"])},
        "file inventory",
    )
    for name in (FARM, TAPE):
        require(meta[name] == sha((folder / name).read_bytes()), "different tape")
    tables = scan(first, folder)
    for (file, n, h), (k, t) in zip(meta["files"], tables.items(), strict=True):
        require(
            sha((folder / file).read_bytes()) == h
            and n == len(t)
            and file.split(".")[0] == k
            and data(folder / file) == [{k: str(v) for k, v in r.items()} for r in t],
            "different " + file,
        )
    return len(tables["validation"])


if __name__ == "__main__":
    a = sys.argv[1:]
    if a and a[0] == "--collect":
        collect(*map(Path, a[1:]))
    elif a and a[0] == "--write":
        build(*map(Path, a[1:]))
    else:
        print(verify(*map(Path, a)))
