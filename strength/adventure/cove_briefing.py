"""A traceable 2D lock/short-rest counterexample and separately measured priority ablations."""

from __future__ import annotations

import argparse
import json
import subprocess
from collections import defaultdict
from functools import lru_cache
from pathlib import Path

from . import companion_days as days
from . import companion_stress as stress
from . import field_edition, inputs, obstacle_edition, storm_cove_edition, storm_edition
from .field_profiles import require
from .live_pilot import HERE, ROOT, encode, sha, write


def validate(r):
    mode = r["plan"]
    tools = mode.startswith("tools")
    ready = mode in ("early", "holdSlot", "otherDrop", "precaution", "toolsPrepared")
    heard = mode not in ("late", "toolsLate", "silent", "precaution")
    require(
        r["informed"] == heard
        and bool(r["rest"]) == (mode != "cutShort")
        and r["readable"] == (mode != "noBook"),
        "early information or ownership drift",
    )
    if mode not in ("late", "toolsLate", "silent", "precaution"):
        require(
            r["reports"] == [dict(observed=12, kind="visible-lock", target="B5", received=30)],
            "unconfirmed report",
        )
    if mode in ("late", "toolsLate"):
        require(len(r["reports"]) == 1 and r["reports"][0]["received"] > 3630, "report was not late")
    if mode in ("silent", "precaution"):
        require(not r["reports"], "unearned information")
    cost = "Dimension Door" if mode == "otherDrop" else "Invisibility" if ready else None
    doors = ["B5"] if mode == "holdSlot" else ["B5", "B6"] if ready else []
    if tools:
        require(
            r["lead"] == "scout"
            and not r["heard"]
            and not r["casts"]
            and r["opened"] == ["B5", "B6"]
            and r["initial"] == r["final"]
            and r["entry"]
            and r["place"] == "room"
            and r["finish"] == 3708
            and r["dropped"] == cost
            and [x["target"] for x in r["rolls"]] == r["opened"],
            "unpaid or incomplete lockwork",
        )
        return
    require(r["lead"] == "wizard" and not r["rolls"], "unexpected tool access")
    require(
        r["dropped"] == cost
        and r["opened"] == doors
        and len(r["heard"]) == len(doors)
        and [q["target"] for q in r["casts"]] == doors
        and [q["rank"] for q in r["casts"]] == [2] * len(doors),
        "invalid handoff, cost, or target",
    )
    after = list(r["initial"])
    after[1] -= len(doors)
    require(
        after == r["final"]
        and min(after) >= 0
        and r["entry"] == (len(doors) == 2)
        and r["finish"] == 3672 + len(doors) * 18,
        "unpaid or mistimed vault access",
    )


def lockwork(parent, native, levels):
    # Keep the generated parent immutable. Add one physically witnessed tool
    # action on the same party, session, barriers and inventory.
    printed = storm_edition.rules()
    pin = {
        "book-xdmg": "470dea013ba2fbb1ec0c063aac0e2fc157f726d7efaca584cfb4256ca402e701",
        "book-xphb": "68a466006371a0c1863da6851c3cc2d1f968ce569a7795c9c190a3293795eaba",
    }
    for name, h in pin.items():
        require(
            sha((ROOT / "5etools-src/data/book" / (name + ".json")).read_bytes()) == h,
            "review lock or tool proficiency",
        )
    require(
        sha((ROOT / "docs/work-notes/base-class-trial/cards.py").read_bytes()) == storm_edition.CARDS_SHA,
        "review chosen skill proficiencies",
    )
    require(
        sha((ROOT / "5etools-src/data/class/class-rogue.json").read_bytes())
        == "a58cad58bb99170a89e98d460c7cf429a7e5ce7ce1eb6587f61617c1cd5459fb",
        "review Rogue growth",
    )
    require(
        "Thieves' Tools" in str(printed["Rogue chassis"]["row"]["startingProficiencies"]["tools"]),
        "missing actual proficiency",
    )
    skills = {}
    with inputs.full_vocabulary() as modules:
        for lv in levels:
            sub = native[f"Rogue:{lv}:0:0:0:0"]
            card = modules[1].Card("Rogue", lv)
            require(
                card.trained("Sleight")
                and card.expert("Sleight")
                and lv >= 7
                and card.mod("Sleight", "dex") == sub["profile"]["stat"][1] + 2 * sub["profile"]["pb"],
                "wrong Rogue skill or training",
            )
            skills[lv] = dict(
                mod=card.mod("Sleight", "dex"),
                floor=10,
                profile=sub["sourceId"],
                tools=printed["Thieves' Tools"]["ref"],
                reliable=printed["Reliable Talent"]["ref"],
            )
    contents = {
        name: (parent / name).read_bytes() for name in json.loads((parent / "manifest.json").read_bytes())
    }
    raw = contents["obstacles.mjs"]
    require(
        sha(raw) == "0891f24b09c479dd1fbe58db00a1fec6dd9b0bf4af6dab44d38a2df2c19794c6",
        "review original door controls",
    )
    old = b"return Object.freeze({adapters:[...effectOf.keys()].map(spells).concat([shut,operate,walk])"
    term = b"{party,scene,members,inventories}){"
    require(raw.count(old) == raw.count(term) == 1, "new obstacle authority")
    contents["obstacles.mjs"] = raw.replace(term, b"{party,scene,members,inventories,toolTrial}){").replace(
        old,
        (HERE / "cove_tools.js.inc").read_bytes()
        + old.replace(b"[shut,operate,walk]", b"[shut,operate,walk,pickDoor]"),
    )
    contents["skills.json"] = encode(skills)
    manifest = encode({name: sha(body) for name, body in contents.items()})
    child = parent.parent / sha(manifest)
    for name, b in contents.items():
        write(child / name, b)
    write(child / "manifest.json", manifest)
    field_edition.verify(child)
    return child, skills


def physical(path, levels):
    picks = []
    sources = {}
    for level in levels:
        require(level in (7, 10), "outside declared levels")
        original = inputs.produce("Wizard", level)
        for f, family in enumerate(original["profiles"]):
            for a, profile in enumerate(family["alternatives"]):
                pick = f"Wizard:{level}:0:0:{f}:{a}"
                picks.append(pick)
                require(
                    "Knock" not in profile["known"]
                    and "Knock" in profile["shortBook"]
                    and {"Invisibility", "Dimension Door"} <= set(profile["releasable"]),
                    "starting book changed",
                )
                sources[pick] = dict(profile=sha(encode(profile)), weight=family["weight"])
        picks.append(f"Rogue:{level}:0:0:0:0")
    bundle = obstacle_edition.build(path, picks)
    manifest = json.loads((bundle / "manifest.json").read_bytes())
    require(
        sha((bundle / "manifest.json").read_bytes()) == bundle.name
        and all(sha((bundle / name).read_bytes()) == h for name, h in manifest.items()),
        "unbound obstacles",
    )
    meta = json.loads((bundle / "obstacle.json").read_bytes())
    native = path / meta["native"]
    field_edition.verify(native)
    bound = json.loads((native / "packet.json").read_bytes())["selections"]
    child, skills = lockwork(bundle, bound, levels)
    proc = subprocess.run(
        ["node", HERE / "cove_briefing.mjs", child],
        cwd=ROOT,
        check=True,
        stdout=subprocess.PIPE,
        timeout=240,
    )
    cases = json.loads(proc.stdout)
    expected = {
        "toolsKnown",
        "toolsLate",
        "toolsPrepared",
        "early",
        "late",
        "silent",
        "noBook",
        "cutShort",
        "precaution",
        "holdSlot",
        "otherDrop",
    }
    require(
        {(q["pick"], q["plan"]) for q in cases} == {(k, m) for k in sources for m in expected}
        and len(cases) == len(sources) * len(expected),
        "not the complete condition matrix",
    )
    groups = defaultdict(dict)
    for r in cases:
        validate(r)
        k = r["pick"]
        for roll in r["rolls"]:
            numbers = roll["roll"]
            require(
                len(numbers) == 2
                and all(1 <= n <= 20 for n in numbers)
                and roll["total"] == max(10, *numbers) + skills[int(k.split(":")[1])]["mod"]
                and roll["passed"]
                and roll["total"] >= 20,
                "unwitnessed advantage or tool roll",
            )
        require(
            bound[k]["sourceId"] == r["source"] and sha(encode(bound[k]["profile"])) == sources[k]["profile"],
            "foreign source profile",
        )
        groups[k][r["plan"]] = r
    for rows in groups.values():
        require(
            len({rows[k]["frozen"] for k in ["early", "holdSlot", "precaution"]}) == 1
            and len({rows[k]["frozen"] for k in ["silent", "late", "noBook", "cutShort"]}) == 1
            and len({r["frozen"] for r in rows.values()}) == 3,
            "wrong opening or replacement",
        )
    field_edition.verify(native)
    field_edition.verify(child)
    return dict(
        engine=bundle.name,
        child=child.name,
        skills=skills,
        native=native.name,
        knock=meta["prints"]["Knock"]["ref"],
        file=sha((HERE / "cove_briefing.mjs").read_bytes()),
        selections=sources,
        receipts=cases,
    )


@lru_cache(None)
def annotate(program, mode):
    prior = json.loads((program / "function-engine.json").read_bytes())
    data = (program / stress.ACTORS).read_bytes()
    old = b"wanted=priority[day]||[]"
    require(data.count(old) == 2, "unreviewed priority change")
    menu = {
        "full": old,
        "none": b"wanted=[]",
        "except": b"wanted=(priority[day]||[]).filter(n=>n!=='Knock')",
        "only": b"wanted=(priority[day]||[]).filter(n=>n==='Knock')",
    }[mode]
    data = data.replace(old, menu)
    after = b"arcanaVector.begin(this,n,payment);"
    require(data.count(after) == 1, "unreviewed payment hook")
    data = data.replace(
        after, after + b"""if(n==='Knock' && this.p.cls==='Wizard')this.w.sceneCount?.('witness:knock');"""
    )
    dest = program.parent / ("cove-" + sha(encode([program.name, sha(data)])))
    for f, h in prior.items():
        payload = (program / f).read_bytes()
        require(sha(payload) == h, "historical simulator changed")
        write(dest / f, data if f == stress.ACTORS else payload)
    return dest


def calendar(path):
    rows = []
    with days.cold.Cold(path / "diagnostic") as store:
        for level in (7, 10):
            root, spec = days.inputs(store, "Wizard", "same", level, path, stress.N, stress.SCREEN)
            program = days.variant(root)
            for team in ("mixed", "bard"):
                jobs = [
                    dict(j, seed=stress.RECHECK[i], train=stress.TRAIN, helperMode="declared")
                    for i, j in enumerate(j for j in spec["jobs"] if j["task"] == 8 and j["team"] == team)
                ]
                args = {**spec, "jobs": jobs}

                def observe(p):
                    return [
                        days.extract(j, r, stress.N, stress.SCREEN)
                        for j, r in zip(jobs, days.invoke(p, args), strict=True)
                    ]

                baseline = observe(program)
                modes = {}
                for mode in ("full", "none", "except", "only"):
                    actual = observe(annotate(program, mode))
                    paid = sum(r["candidate"]["costs"].get("witness:knock", 0) for r in actual)
                    for r in actual:
                        r["candidate"]["costs"].pop("witness:knock", None)
                    if mode == "full":
                        require(actual == baseline, "payment observer changed outcomes")
                    modes[mode] = dict(
                        casts=paid,
                        mean=stress.means([stress.score(r) for r in actual]),
                        policies=[r["candidate"]["policy"] for r in actual],
                        digest=sha(encode(actual)),
                    )
                rows.append(
                    dict(
                        level=level,
                        team=team,
                        program=program.name,
                        input=sha(days.packed(args).encode()),
                        modes=modes,
                    )
                )
    return rows


def run(out):
    require(not out.exists() and not out.is_relative_to(ROOT), "external work required")
    out.mkdir(parents=True)
    refs = {
        k: dict(ref=x["ref"], sha256=x["sha256"])
        for k, x in [("B5", storm_cove_edition.sources()["B5"]), ("B6", storm_edition.rules()["B6"])]
    }
    measurements = physical(out, (7, 10))
    traces = calendar(out)
    write(
        out / "briefing.json",
        encode(
            dict(
                edition="cove-briefing-v1",
                producer=sha(Path(__file__).read_bytes()),
                rules=refs,
                probes=traces,
                physical=measurements,
                rankingEligible=False,
            )
        ),
    )
    print(len(measurements["receipts"]), len(traces))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, required=True)
    run(parser.parse_args().out.resolve())
