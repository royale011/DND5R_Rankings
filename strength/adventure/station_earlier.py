"""Earlier actions at the same intercepted station contacts. No score-dependent policy."""

import json
import lzma
import sys
from collections import Counter
from pathlib import Path
from unittest.mock import patch

from strength.adventure import sortie_guard
from strength.adventure import station_options as door
from strength.adventure import station_shortfalls as prior
from strength.adventure.captive_report import data
from strength.adventure.chain_catalog import require
from strength.adventure.chapter_trials import save
from strength.adventure.live_pilot import ROOT, sha
from strength.adventure.validation import encode

PUBLIC = ROOT / "docs/work-notes/breach-timing-20261226"
TAPE = "actions.jsonl.xz"
METHODS = ("step", "force", "thunder", "axe")


def source():
    with lzma.open(prior.PUBLIC / prior.TAPE) as history:
        for line in history:
            job, why, records = json.loads(line)
            if why == "cap":
                require(
                    [r[0] for r in records][2:] == list(METHODS), "incomplete option"
                )
                yield job, records


def run(cfg, case, job, old):
    args = prior.make(cfg, case, job)
    baseline = old[0]
    require(
        prior.encode(prior.one(args, job, "prior")) == encode(baseline),
        "unmatched opening",
    )
    new = []
    for policy, label in ((False, "immediate"), (True, "paired")):
        # The second test changes only the *address* of the die on
        # the gate. Attack number replaces the round of the first blow.
        for immediate in (True, False):
            if not policy and not immediate:
                continue
            for method in METHODS:
                counters = Counter()

                def address(
                    g,
                    name,
                    parent=prior.trial.AREA.address,
                    counters=counters,
                    part=job[-1],
                ):
                    if name.startswith("barricade/"):
                        i = counters[name]
                        counters[name] += 1
                        return f"fort/{part}/door/{g.owner}/{name}/event/{i}"
                    return parent(g, name)

                base = prior.trial.AREA
                if policy:
                    # AREA.address is wrapped by the replay runner to append
                    # the matched repeat number. Preserve every other address.
                    scope = patch.object(base, "address", address)
                else:
                    from contextlib import nullcontext

                    scope = nullcontext()
                with (
                    scope,
                    patch.object(
                        sortie_guard.Garrison, "extension", immediate, create=True
                    ),
                ):
                    res = prior.one(args, job, method)
                require(res[1][0] == baseline[1][0], "changed earlier journey")
                new.append([label, int(immediate), res])
    return [job, new]


def compare(rows):
    output = []
    starters = prior.trial.trial.cases()
    for line, (key, old) in zip(rows, source(), strict=True):
        job, values = line
        require(
            job == key
            and [(model, active, t[0]) for model, active, t in values]
            == [
                (k, i, m)
                for k, i in (("immediate", 1), ("paired", 1), ("paired", 0))
                for m in METHODS
            ],
            "missing case",
        )
        initial = old[0][1]
        seed = starters[job[0]][0]
        both = [["immediate", 0, t] for t in old[2:]] + values
        ordered = {}
        for tag, active, (option, z, mark, events, record) in both:
            require(z[0] == initial[0] and z[1] and mark[-1], "changed patrol")
            status = mark[-1][1]
            counts = prior.ability_outcomes.proof(z, starters[job[0]][1].index(0))
            contact = [q for q in events if q[0] in ("force", "thunder", "axe")]
            if tag == "paired":
                # Check the actual shared rolls in these openings. A changed
                # advantage state in a future run would need a fresh check.
                occurrence = Counter()
                for e in contact:
                    turn = e[1]
                    index = occurrence[turn]
                    occurrence[turn] += 1
                    # On a single attack use its within-turn index and its
                    # own event count. Bloodied advantage may change a face.
                    require(
                        1 <= e[3] <= 20 and index < (1 if option == "force" else 3),
                        "unpaid action",
                    )
                if option != "step":
                    rolls = [e[3:6] for e in contact]
                    ordered[option, active] = rolls
                    if not active:
                        require(
                            all(x == y for x, y in zip(rolls, ordered[option, 1])),
                            "payment changed across clocks",
                        )
                    if option == "axe":
                        require(
                            all(
                                x[:2] == y[:2]
                                for x, y in zip(rolls, ordered["thunder", active])
                            ),
                            "changed shared thunder",
                        )
            require(
                int(status["met"]) == counts["finish"] == int(bool(z[3])),
                "missing courier",
            )
            output.append(
                {
                    "seed": seed,
                    "origin": job[1],
                    "style": job[2],
                    "name": job[3],
                    "grid": job[4],
                    "repeat": job[5],
                    "timing": "first" if active else "later",
                    "tape": "relative" if tag == "immediate" else "ordered",
                    "option": option,
                    "attempts": len(contact),
                    "first": contact[0][1] if contact else "",
                    "step": sum(x[-1] for x in events if x[0] == "advance"),
                    "end": status["stop"],
                    "norDead": status["norDead"],
                    "handed": counts["finish"],
                    "safe": counts["saved"],
                    "dead": counts["dead"],
                    "open": counts["open"],
                    "rankEligible": False,
                }
            )
    return output


def meta(folder):
    return {
        "sources": door.source(),
        "program": sha(Path(__file__).read_bytes()),
        "parent": sha((prior.PUBLIC / "evidence.json").read_bytes()),
        "tape": sha((folder / TAPE).read_bytes()),
        "rankEligible": False,
    }


def publish(src, out):
    require(
        not out.exists() and not out.resolve().is_relative_to(ROOT.resolve()),
        "external",
    )
    cases = prior.trial.trial.cases()
    cfg = prior.trial.test.bridge.setup(src)
    out.mkdir()
    with lzma.open(out / TAPE, "wb", preset=4) as f:
        for job, old in source():
            f.write(encode(run(cfg, cases[job[0]], job, old)) + b"\n")
    with lzma.open(out / TAPE) as f:
        table = save(out, "comparison", compare(map(json.loads, f)))
    (out / "evidence.json").write_bytes(encode(meta(out) | {"table": table}) + b"\n")
    print(table)


def verify(folder=PUBLIC):
    doc = json.loads((folder / "evidence.json").read_bytes())
    name, n, h = doc.pop("table")
    require(
        encode(meta(folder)) == encode(doc)
        and name == "comparison.csv"
        and sha((folder / name).read_bytes()) == h,
        "changed comparison",
    )
    with lzma.open(folder / TAPE) as f:
        matches = compare(map(json.loads, f))
    require(
        len(matches) == n
        and data(folder / name) == [{k: str(v) for k, v in t.items()} for t in matches],
        "different continuation",
    )
    return n


if __name__ == "__main__":
    params = list(map(Path, sys.argv[1:]))
    if len(params) == 2:
        publish(*params)
    else:
        print(verify(*params))
