"""Hold the first movement order fixed when changing the opening defensive action."""

import argparse
import json
from itertools import product
from pathlib import Path

from . import aftermath_evidence as old
from . import draw_report as archive
from . import frontier_confirm as engine
from . import frontier_town as town
from . import frontier_town_report as check
from . import grid_policy as grid
from .decision_trials import table
from .field_profiles import require
from .live_pilot import HERE, ROOT, sha, write
from .validation import digest, encode, verify_bundle

PUBLIC = ROOT / "docs/work-notes/adventure-policy-evidence/frontier-position-20261215"


def inputs():
    for q in town.inputs():
        if q["block"] != "calibration" and q["style"] == "regular" and not q["control"]:
            yield {**q, "move": q["priority"] != "without"}


def key(q):
    return q["mode"], q["priority"]


def build(root):
    versions = {}
    for mode in grid.MODES:
        parent = town.street_return.bind(
            town.aligned.build(root, "2A", mode, "aid", False)
        )
        for option in town.STOCK:
            stay = option == "without"
            folder = town.build(parent, "residents" if stay else option)
            data = town.native.files(folder)
            if stay:
                town.install(
                    data,
                    "adventure/frontier_aid.mjs",
                    [
                        (
                            "const rank = cast(pc.pc, 'Aid');",
                            """assert.equal(choice.main,'Dodge');
                 castBy.add(pc.id);
                 return 'hold';""",
                        )
                    ],
                )
                # The comparison uses the identical offer and a real Dodge,
                # not a free skipped action or an unpaid grant.
                k = "adventure/frontier_aid.mjs"
                s = data[k].decode()
                a = s.index("                 return 'hold';") + len(
                    "                 return 'hold';"
                )
                data[k] = (s[:a] + "\n  };\n}\n").encode()
            town.install(
                data,
                "adventure/giants_turns.mjs",
                [
                    (
                        "if(tryAid(pc,v,choice))return true;",
                        """const defensive=tryAid(pc,v,choice);
                if(defensive){
                   need(choice.main==='Dodge'&&choice.goal&&pc.id==='cleric','not an isolated defense');
                   const point=[...pc.xy];
                   if(defensive===true&&!gaps.size)move(pc,choice.approach??choice.goal,budget,{desired:choice.desiredRange??0});
                   note({action:'opening-order',id:pc.id,advance:defensive===true,point,goal:choice.goal,after:[...pc.xy],budget});
                   if(defensive===true)return true;
                }""",
                    ),
                    (
                        "if(able(a)&&choice.goal&&!gaps.size)move(pc,",
                        "if(!defensive&&able(a)&&choice.goal&&!gaps.size)move(pc,",
                    ),
                ],
            )
            versions[mode, option] = town.native.seal(folder.parent, data)
    return versions


def script():
    return town.script().replace(
        b"'visible-return',", b"'visible-return', 'opening-order', 'Dodge',"
    )


def label():
    return {
        "rankEligible": False,
        "scope": "regular new starts only",
        "inputs": digest(list(inputs())),
        "script": sha(script()),
        "source": town.source(),
        "drivers": {
            n: sha((HERE / n).read_bytes())
            for n in (
                "frontier_position.py",
                "frontier_confirm.py",
                "frontier_town.py",
                "frontier_aid.mjs",
                "frontier_town_report.py",
            )
        },
    }


def raw(root):
    p = root / "trials"
    seal = json.loads((p / "complete.json").read_bytes())
    require(
        seal["label"] == digest(label())
        and (p / "plan.json").read_bytes() == encode(label())
        and (p / "run.mjs").read_bytes() == script(),
        "wrong order",
    )
    versions = json.loads((p / "actors.json").read_bytes())
    for *_, v in versions:
        verify_bundle(root / "bases/giants" / v, v)
    rows = []
    for q, pin in zip(inputs(), seal["records"], strict=True):
        r = town.draws.old.load(p / (digest(q) + ".json.gz"))
        require(digest(r) == pin, "damaged defense")
        rows.append(r)
    return versions, old.condense("2A", rows), rows


def inspect(mode, k, r):
    check.inspect(mode, k, r)
    if k == ("coverage",):
        return
    q = r["request"]
    (e,) = [a for a in r["events"] if a["action"] == "opening-order"]
    require(
        e["id"] == "cleric" and e["advance"] == q["move"] and e["turn"] == 1,
        "wrong opening",
    )
    if not e["advance"]:
        require(
            e["point"] == e["after"]
            and any(
                a["action"] == "Dodge"
                and a["at"] == e["at"]
                and a.get("actorId") == "cleric"
                for a in r["events"]
            ),
            "no defensive action",
        )
    else:
        require(
            any(
                a["action"] == "Aid"
                and a["at"] == e["at"]
                and a["displaced"] == "Dodge"
                for a in r["events"]
            ),
            "no protective action",
        )


def render(versions, hist, rows):
    expected = {tuple(k): v for *k, v in versions}
    require(len(versions) == len(expected) == 6, "missing control")
    pairs = {m: {} for m in grid.MODES}
    for q, x in zip(inputs(), rows, strict=True):
        town.validate(q, x, expected[key(q)])
        r = x["observation"]
        archive.verify_words(q, "separate", r["words"])
        pairs[q["mode"]][q["seed"], q["priority"]] = {**r, "request": q}
    decision = grid.choose(
        {m: {**v, ("coverage",): (hist[m], v)} for m, v in pairs.items()}, inspect
    )
    require(
        decision == json.loads((check.PUBLIC / "summary.json").read_bytes())["grid"],
        "incompatible grid",
    )
    baseline = archive.restore(check.PUBLIC, "2A")[2]
    baseline = [
        x
        for x in baseline
        if x["input"]["style"] == "regular"
        and not x["input"]["control"]
        and x["input"]["block"] != "calibration"
    ]
    require(len(baseline) == len(rows) == 192, "missing controls")
    cases = [
        [
            "grid",
            "block",
            "seed",
            "action",
            "movement",
            "inside",
            "lower",
            "upper",
            "partyDead",
            "allSafe",
            "relic",
            "fees",
        ]
    ]
    results = {}
    for x in baseline + rows:
        q = x["input"]
        m = q["mode"]
        if m in decision["quarantined"]:
            continue
        r = x["observation"]
        approach = q.get("move", q["priority"] == "without")
        k = m, q["seed"], q["priority"], approach
        require(k not in results, "overlap")
        bounds, code, inside = check.bounds(q, r)
        results[k] = [
            inside,
            *bounds["residents"],
            code.count("D"),
            bounds["together"][0],
            bounds["relic"][0],
            sum(rank > 0 for _, _, p in r["paid"] for _, _, rank in p),
        ]
        cases.append(
            [
                m,
                q["block"],
                q["seed"],
                q["priority"],
                "advance" if approach else "stay",
                *results[k],
            ]
        )
    groups = [
        [
            "grid",
            "block",
            "action",
            "movement",
            "n",
            *cases[0][5:],
            "diffInside",
            "more",
            "same",
            "less",
            "diffLow",
            "diffHigh",
        ]
    ]
    for m, block, policy, advance in product(
        grid.MODES, ("first", "second", "confirmation"), town.STOCK, (False, True)
    ):
        if m in decision["quarantined"]:
            continue
        starts = sorted(
            {
                q["seed"]
                for q in inputs()
                if block == "confirmation" or q["block"] == block
            }
        )
        current = [results[m, s, policy, advance] for s in starts]
        ref = [results[m, s, "without", advance] for s in starts]
        diffs = [x[0] - y[0] for x, y in zip(current, ref, strict=True)]
        a, b = (
            [sum(col) for col in zip(*group, strict=True)] for group in (current, ref)
        )
        groups.append(
            [
                m,
                block,
                policy,
                "advance" if advance else "stay",
                len(starts),
                *a,
                sum(diffs),
                sum(x > 0 for x in diffs),
                diffs.count(0),
                sum(x < 0 for x in diffs),
                a[1] - b[2],
                a[2] - b[1],
            ]
        )
    data = {
        **archive.pack("2A", versions, hist, rows),
        "cases.csv": table(cases),
        "groups.csv": table(groups),
        "plan.json": encode(label()),
    }
    result = {
        "rankEligible": False,
        "runs": len(rows),
        "baseline": len(baseline),
        "grid": decision,
        "files": {k: sha(v) for k, v in data.items()},
    }
    data["summary.json"] = encode(result)
    return data


def verify(folder=PUBLIC):
    data = render(*archive.restore(folder, "2A"))
    require(
        set(data) == {p.name for p in folder.iterdir()}
        and all((folder / k).read_bytes() == b for k, b in data.items()),
        "different controls",
    )
    return json.loads(data["summary.json"])


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    task = p.add_mutually_exclusive_group()
    task.add_argument("--run", type=Path)
    task.add_argument("--generate", type=Path, nargs=2)
    task.add_argument("--verify", type=Path, default=PUBLIC)
    p.add_argument("--workers", type=int, default=1)
    args = p.parse_args()
    if args.run:
        engine.execute(
            args.run.resolve(),
            args.workers,
            "2A",
            label(),
            {"run.mjs": script()},
            build,
            inputs,
            key,
        )
    elif args.generate:
        root, folder = args.generate
        require(
            not folder.exists() and not folder.resolve().is_relative_to(ROOT),
            "fresh report required",
        )
        result = render(*raw(root))
        for k, v in result.items():
            write(folder / k, v)
        print(json.loads(result["summary.json"])["grid"])
    else:
        print(verify(args.verify)["runs"])
