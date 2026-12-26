"""Continue the same actors and clock after an actually clear hall. No score or rest."""

import argparse
import csv
import json
from itertools import product
from pathlib import Path

from . import frontier_confirm as earlier
from . import rescue_repeat as repeat
from . import rescue_repeat_report as recent
from . import rescue_report as original
from . import rescue_trials as trial
from .field_profiles import require
from .live_pilot import HERE, ROOT, sha
from .validation import digest

SOURCES = ("guard", "fresh", "legacy")
CHOICES = ("wait", "accept", "refuse", "delegate")


def folder(tag):
    if tag == "guard":
        return original.folder(tag)
    if tag == "fresh":
        return recent.folder("guard")
    require(tag == "legacy", "unknown check")
    return earlier.PUBLIC


def records(tag):
    path = folder(tag) / ("wizard.csv" if tag == "legacy" else "cases.csv")
    with path.open(encoding="utf-8-sig") as stream:
        for row in csv.DictReader(stream):
            if tag == "legacy":
                if row["option"] != "ordinary":
                    continue
            elif row["policy"] != "regular":
                continue
            yield row


def cases(tag):
    return sorted(
        {
            int(x["seed"])
            for x in records(tag)
            if x["freed"] == x["cleared"] == "1" and x["received"] == "0"
        }
    )


def schedule():
    for tag in SOURCES:
        for seed, mode, ref, policy, crossing in product(
            cases(tag), trial.build.grid.MODES, (False, True), CHOICES, (False, True)
        ):
            options = trial.instructions("guard", "regular")
            if tag == "fresh":
                options.update(recovery="none", acceptReturn=True, conserve=False)
            yield {
                "day": "4A",
                "mode": mode,
                "control": ref,
                "seed": seed,
                "style": "regular",
                "plan": "care",
                "opening": "mass",
                "version": "both",
                "arm": "separate",
                "option": "restore",
                "request": options,
                "study": tag,
                "watch": policy,
                "crossing": crossing,
            }


def key(q):
    return q["study"], q["mode"], q["control"]


def stages(base, old):
    body = trial.build.earlier.native.files(base)
    trial.build.earlier.native.add(body, "rescue_epilogue.mjs")
    k = "adventure/icecrown.mjs"
    body[k] = b"import {handover} from './rescue_epilogue.mjs';\n" + body[k]
    patch = [("  let h;", "  const after=handover();let h;")]
    if old:
        patch.extend(
            [
                ("scene:{zones:", "scene:{adapters:[after.adapter],zones:"),
                ("  return h;", "  return {...h,watch:after.continueHall};"),
            ]
        )
    else:
        patch.extend(
            [
                ("adapters:[start.adapter]", "adapters:[start.adapter,after.adapter]"),
                (
                    "return {...h,camp:start.state};",
                    "return {...h,camp:start.state,watch:after.continueHall};",
                ),
            ]
        )
    trial.build.install(body, k, patch)
    trial.build.install(
        body,
        "adventure/icecrown_npcs.mjs",
        [
            (
                "return {open,attach,resume,get paused()",
                """return {endClear(){
          need(paused&&!session.nativeActive&&extra.resolution().chamber.allDefeated&&dragon.bonds==='unbound'&&dragon.hp>0&&
            ids.every(t=>unit(t).hp>0||unit(t).dead||unit(t).stable),'unsafe continuation');
          paused=false;cleared=true;
        },open,attach,resume,get paused()""",
            )
        ],
    )
    # Both controls model the same high-elf witness at the centre of
    # the old dragon's space. Only post-clearance traversal may differ.
    trial.build.install(
        body,
        "adventure/icecrown_geometry.mjs",
        [
            (
                "return {contact,walk,zone,pos",
                "return {elf(){body[real]=rect(0,11);},contact,walk,zone,pos",
            )
        ],
    )
    trial.build.install(
        body,
        "adventure/aftermath_crown.mjs",
        [
            ("let serial = 0;", "let serial = 0, rubble=()=>false;"),
            (
                "step(asCell(a), asCell(b), c, false)",
                "step(asCell(a), asCell(b), c, rubble(b))",
            ),
            (
                "initial:id=>debt.get(id)??0,price,",
                "rubble(fn){rubble=fn;},initial:id=>debt.get(id)??0,price,",
            ),
        ],
    )
    trial.build.install(
        body,
        "adventure/frontier_walk.mjs",
        [("[5, 10].includes(cost)", "[5, 10, 20].includes(cost)")],
    )
    return trial.build.earlier.native.seal(base.parent, body)


def build(root):
    result = {}
    for tag, buildset in [
        ("guard", trial.build.build(root)),
        ("fresh", repeat.build(root)),
        ("legacy", earlier.enroll(root)),
    ]:
        for (m, ref, *more), base in buildset.items():
            if more and more != ["ordinary"]:
                continue
            result[tag, m, ref] = stages(base, tag == "legacy")
    return result


def scripts():
    files = trial.scripts()
    name = "aftermath_crown_probe.mjs"
    src = files[name].decode()
    for old, new in [
        (
            "request:q.request,seed: q.seed",
            "...(q.study==='legacy'?{}:{request:q.request}),seed:q.seed",
        ),
        (
            "h.session.advanceTo(h.camp.entry+180);",
            """while(h.session.nativeActive && !h.frost.paused && h.session.now<180)h.session.advanceTo(h.session.now+1);""",
        ),
        ("camp:h.camp,", "...(h.camp?{camp:h.camp}:{}),"),
        (
            "    geo: { moves: h.frost.space.walk.records, ranges: ranges.counts() },",
            """    geo:{moves:structuredClone(h.frost.space.walk.records),ranges:structuredClone(ranges.counts())},
    later:h.watch(h,q.watch,q.crossing),""",
        ),
    ]:
        require(src.count(old) == 1, "different watch " + old)
        src = src.replace(old, new)
    files[name] = src.encode()
    return files


def label():
    refs = {}
    for d in ("src", "cn"):
        p = ROOT / f"5etools-{d}/data"
        refs[d] = [
            digest(
                json.loads((p / "book/book-xphb.json").read_bytes())["bookData"][0][
                    "data"
                ][1]["entries"][17]["entries"][9]["entries"][5]
            ),
            digest(
                json.loads((p / "spells/spells-xphb.json").read_bytes())["spell"][280]
            ),
        ]
    return {
        "rankEligible": False,
        "scenarios": {tag: cases(tag) for tag in SOURCES},
        "rule": refs,
        "pins": repeat.prior.source(),
        "input": digest(list(schedule())),
        "scripts": {n: sha(b) for n, b in scripts().items()},
        "drivers": {
            n: sha((HERE / n).read_bytes())
            for n in (
                "rescue_watch.py",
                "rescue_epilogue.mjs",
                "rescue_repeat.py",
                "rescue_trials.py",
                "frontier_confirm.py",
            )
        },
        "parents": {
            tag: sha((folder(tag) / "summary.json").read_bytes()) for tag in SOURCES
        },
    }


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("path", type=Path)
    p.add_argument("--workers", type=int, default=1)
    args = p.parse_args()
    earlier.execute(
        args.path.resolve(),
        args.workers,
        "4A",
        label(),
        scripts(),
        build,
        schedule,
        key,
    )
