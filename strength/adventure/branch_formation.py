"""Supplement to the sampling trial: change only the idle second H4 ordering."""

import json
import sys
from collections import Counter
from fractions import Fraction as F
from itertools import product
from pathlib import Path

from strength.storage import ROOT

from . import branch_evidence as checks
from . import branch_march as march
from . import branch_report as report
from . import branch_return as renewal
from . import branch_verify as audit
from . import captive_report
from .chain_catalog import read, require
from .chapter_trials import save
from .custody_report import read_table
from .live_pilot import sha
from .margin_review import LABELS, classify
from .ritual_trials import load
from .validation import digest

PUBLIC = report.PUBLIC / "order"
POLICIES = ("reroll", *march.MODES)


def refs():
    chapter = "/adventureData/0/data/1/entries/7/entries/4/entries/5/entries/6"
    path = "book/book-xphb.json"
    return {
        name: [file, ptr, digest(read(file, ptr))]
        for name, file, ptr in [
            ("formation", path, "/bookData/0/data/1/entries/15/entries/6/entries/2"),
            ("start", path, "/bookData/0/data/1/entries/16/entries/2/entries/2"),
            ("end", path, "/bookData/0/data/1/entries/16/entries/2/entries/4"),
            ("slope", "adventure/adventure-pabtso.json", chapter),
        ]
    }


def basis():
    return {
        f.name: sha(f.read_bytes())
        for f in [
            *(
                Path(__file__).parent / ("branch_" + name + ".py")
                for name in ("return", "march", "formation")
            ),
            report.PUBLIC / "evidence.json",
        ]
    }


def rows(home, root, meta):
    current = march.bind(home, root / "march")
    meta["formed"] = current
    candidates = iter(renewal.combine(home, root, meta))
    for tag, base in renewal.targets(home, root):
        data = load(root / "march", tag)
        require(
            [x["q"] for x in data]
            == [dict(x["q"], walkBack=mode) for x in base for mode in march.MODES],
            "unpaired",
        )
        for j, mode in enumerate(march.MODES):
            checks.batch(
                mode + "/" + tag, data[j::2], current[tag], root / "march", meta
            )
        for i, x in enumerate(base):
            current0 = next(candidates)
            who = x["withdraw"]["target"]
            gap = x["west"]["at"] - x["firstWest"]["at"]
            require(
                current0["old"] == digest(x)
                and gap > 3600
                and not current0["enemy"]
                and x["firstWest"]["remainingSnake"] == 0
                and not any(
                    t["kind"] in ("relay", "bite", "attack", "loosen", "flood")
                    for t in x["west"]["log"]
                ),
                "new threat",
            )
            prev = current0 | {
                "strategy": "reroll",
                "patient": who,
                "first": "",
                "last": "",
                "roster": "",
            }
            yield prev
            nominal = None
            for mode, y in zip(march.MODES, data[i * 2 : i * 2 + 2], strict=True):
                area = y["west"]
                order = area["returnOrder"]
                require(
                    y["rankEligible"] is False
                    and all(
                        x[k] == y[k]
                        for k in ("road", "exit", "contact", "firstWest", "withdraw")
                    )
                    and area["at"] == x["west"]["at"]
                    and not any(
                        t["kind"] in ("relay", "bite", "attack", "loosen", "flood")
                        for t in area["log"]
                    ),
                    "earlier move or new combat",
                )
                require(
                    len(order) == 4
                    and set(order) == set(audit.day.PEOPLE)
                    and area["lead"] == order[0],
                    "missing member",
                )
                if nominal is None:
                    nominal = order
                    require(order[0] == x["firstWest"]["lead"], "changed point")
                else:
                    require(
                        order == [k for k in nominal if k != who] + [who],
                        "incorrect escort",
                    )
                if x["cargo"] and x["cargo"] < area["at"]:
                    require(x["cargo"] == y["cargo"], "rewrote signature")
                # The first round preserves gaps left by turns spent on aid.
                actual = [
                    r["id"]
                    for r in area["log"]
                    if r["kind"] in ("held", "cross") and r["round"] == 1
                ]
                require(
                    actual == sorted(set(actual), key=order.index),
                    "wrong order on the slope",
                )
                yield (
                    prev
                    | audit.measure(y, tag)
                    | {
                        "strategy": mode,
                        "first": order[0],
                        "last": order[-1],
                        "roster": " ".join(order),
                        "cross": int(bool(area["done"])),
                    }
                )
    require(next(candidates, None) is None, "unmatched initiative")


def summary(before, alternates):
    index = {r["receipt"]: r for r in before}
    require(len(index) == len(before), "duplicate evidence")
    cases = {s: {} for s in POLICIES}
    for r in alternates:
        table = cases[r["strategy"]]
        key = r["old"]
        prior = index[key]
        require(
            key not in table
            and prior["life"] == r["oldLife"]
            and all(
                str(prior[k]) == str(r[k])
                for k in ("level", "seed", "side", "grid", "face", "arm")
            )
            and all(
                int(prior[k]) == int(r[j])
                for k, j in (("cargo", "oldCargo"), ("hostage", "oldHostage"))
            ),
            "wrong base",
        )
        table[key] = r
    require(
        len(cases["march"]) == 901
        and all(t.keys() == cases["march"].keys() for t in cases.values()),
        "different return cohorts",
    )
    results = []
    history = Counter()
    for level, grid, method in product((1, 2), checks.trial.GRIDS, POLICIES):
        for name, seeds in (
            ("all", checks.trial.seeds(0, 128)),
            ("pilot", checks.trial.seeds(0, 16)),
            ("validation", checks.trial.seeds(16, 128)),
            (
                "A",
                checks.trial.seeds(16, 128)[0::4] + checks.trial.seeds(16, 128)[1::4],
            ),
            (
                "B",
                checks.trial.seeds(16, 128)[2::4] + checks.trial.seeds(16, 128)[3::4],
            ),
        ):
            ids = set(seeds)
            n = len(ids)
            teams = []
            for s in checks.trial.SIDES:
                values = Counter()
                for x in before:
                    if (int(x["level"]), x["grid"], x["side"]) != (
                        level,
                        grid,
                        s,
                    ) or int(x["seed"]) not in ids:
                        continue
                    w = F(1, 4 if int(x["face"]) else 1)
                    r = cases[method].get(x["receipt"], x)
                    values["weight"] += w
                    values["opportunities"] += w * int(r is not x)
                    for k in ("cargo", "hostage"):
                        values[k] += w * int(r[k])
                        values[k + "Delta"] += w * (int(r[k]) - int(x[k]))
                    for label, c in (("dead", "D"), ("safe", "V"), ("unknown", "?")):
                        values[label] += w * r["life"].count(c)
                        values[label + "Delta"] += w * (
                            r["life"].count(c) - x["life"].count(c)
                        )
                require(
                    values["weight"] == n
                    and sum(values[k] for k in ("dead", "safe", "unknown")) == 4 * n,
                    "censored",
                )
                values["pp"] = (values["cargo"] * 75 + values["hostage"] * 25) / n
                values["delta"] = (
                    values["cargoDelta"] * 75 + values["hostageDelta"] * 25
                ) / n
                teams.append(values)
            full, ref = teams
            a, b = full["delta"], ref["delta"]
            direction = classify((a, a), (b, b))
            if name in ("A", "B"):
                history[direction] += 1
            results.append(
                {
                    "level": level,
                    "grid": grid,
                    "strategy": method,
                    "group": name,
                    "n": n,
                    "gap": full["pp"] - ref["pp"],
                    "change": a - b,
                    "direction": direction,
                }
                | {
                    s + "_" + k: t
                    for s, o in zip(checks.trial.SIDES, teams, strict=True)
                    for k, t in o.items()
                }
            )
    addition = {
        "scope": "return-order-A-B",
        "n": sum(history.values()),
        **{k: history[k] for k in LABELS},
    }
    return results, report.read("history") + [addition]


def build(home, root, folder):
    require(not folder.resolve().is_relative_to(ROOT.resolve()), "external run")
    prior = report.public()
    header = {"blocks": {}, "geometry": {}}
    outcomes = list(rows(home, root, header))
    table, all_history = summary(report.read("baseline"), outcomes)
    folder.mkdir(parents=True, exist_ok=True)
    header.update(
        sources=refs(),
        basis=basis(),
        primary=captive_report.primary(prior, header["geometry"]),
        scoresWritten=False,
        rankEligible=False,
        files=[
            save(folder, "routes", outcomes, compress=True),
            save(folder, "result", table),
            save(folder, "history", all_history),
        ],
    )
    (folder / "evidence.json").write_text(
        json.dumps(header, sort_keys=True, indent=2) + "\n"
    )
    print(len(outcomes), len(table), header["primary"])
    public(folder)


def public(folder=PUBLIC):
    header = json.loads((folder / "evidence.json").read_bytes())
    require(
        header["sources"] == refs()
        and header["basis"] == basis()
        and header["scoresWritten"] is False
        and header["rankEligible"] is False
        and set(header["blocks"]) == set(header["geometry"])
        and all(
            m["primary"] == ("alternating" if m["quarantined"] else "square")
            and "alternating" not in m["quarantined"]
            for m in header["geometry"].values()
        )
        and header["primary"]
        == captive_report.primary(report.public(), header["geometry"])
        and {f: n for f, n, _ in header["files"]}
        == {"routes.csv.gz": 2703, "result.csv": 60, "history.csv": 260},
        "changed bounds",
    )
    for f, n, h in header["files"]:
        require(
            sha((folder / f).read_bytes()) == h and len(read_table(folder / f)) == n,
            "changed order results",
        )
    return header


if __name__ == "__main__":
    build(*(Path(a) for a in sys.argv[1:4]))
