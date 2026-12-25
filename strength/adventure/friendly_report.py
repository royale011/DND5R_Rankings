"""Matched 2E branch observations. Never feed variants to the public score calculation."""

import json
import lzma
import sys
from pathlib import Path

from . import friendly_check as audit
from . import friendly_flank as flank
from . import friendly_grid as mesh
from . import friendly_healthy as healthy
from . import friendly_relief as relief
from . import friendly_results as counts
from . import friendly_trial as trial
from . import grid_policy, rejoin, sentinel_report, triboar_proof, vault_odds
from .captive_report import data
from .chain_catalog import read, require
from .chapter_trials import save
from .live_pilot import ROOT, sha
from .validation import digest, encode, verify_bundle

PUBLIC = ROOT / "docs/work-notes/friendly-20261225"
TAPE = "trade.jsonl.xz"
SOURCES = {
    "trade": (trial, 768, mesh.PARENT),
    "corners": (mesh, 48, flank.PARENT),
    "flank": (flank, 272, audit.FLANK),
    "healthy": (healthy, 20, audit.HEALTHY),
    "relief": (relief, 10, audit.RELIEF),
}


def rebuild(folder):
    require(
        not folder.exists() and not folder.resolve().is_relative_to(ROOT.resolve()),
        "new external folder only",
    )
    folder.mkdir(parents=True)
    for label, (module, n, code) in SOURCES.items():
        p = module.build(folder)
        require(p.name == code, "different " + label)
        verify_bundle(p, code)
        print(label, code)


def metadata():
    paths = [
        Path(m.__file__)
        for m in (
            trial,
            flank,
            mesh,
            audit,
            healthy,
            counts,
            sentinel_report,
            triboar_proof,
        )
    ]
    paths.append(Path(relief.__file__))
    paths.extend(
        [
            Path(trial.__file__).with_name("friendly_aim.js.inc"),
            mesh.HERE / "triboar_templates.mjs",
            Path(__file__),
        ]
    )
    return {
        "format": "friendly-v1",
        "rankEligible": False,
        "scoresWritten": False,
        "parent": sha((sentinel_report.PUBLIC / "evidence.json").read_bytes()),
        "codes": {
            tag: [n, code, digest(module.driver())]
            for tag, (module, n, code) in SOURCES.items()
        },
        "files": {p.name: sha(p.read_bytes()) for p in paths},
        "rules": digest(trial.sources()),
        "wightDice": sha(Path(vault_odds.__file__).read_bytes()),
        "bloodied": digest(read("conditionsdiseases.json", "/status/0")),
        "observable": digest(
            read(
                "book/book-xdmg.json",
                "/bookData/0/data/1/entries/9/entries/7/entries/4",
            )
        ),
        "vertices": digest(read("book/book-xdmg.json", mesh.RULE)),
        "comparison": digest(
            read(
                "adventure/adventure-skt.json",
                "/adventureData/0/data/11/entries/8/entries/10/entries/2",
            )
        ),
        "single": counts.first_spell(),
        "lastBow": counts.shot_at_22(),
    }


def check_extra(v):
    """A second safe target is worth using if and only if it changes the decision.

    Prove that adding the north point to an already risk-tolerant policy
    would not change any of its choices. A new branch is required otherwise.
    """
    for cue in v["changes"]:
        if cue["kind"] != "option-aim" or not cue["host"].startswith("west-"):
            continue
        d = cue["decision"]
        point = flank.ORIGINS[flank.POINT]
        covers = [x["id"] for x in d["seen"] if mesh.caught(point, x["position"])]
        if len(covers) < 2 or set(covers) - audit.LINE.keys():
            continue
        chosen = next((p for p in d["options"] if p["where"] == d["chosen"]), None)
        require(
            chosen
            and (
                len(chosen["cluster"]) > len(covers)
                or len(chosen["cluster"]) == len(covers)
                and not chosen["allies"]
            ),
            "additional option requires a new replay",
        )


def same_branch(v, ref):
    ignore = {"driver", "code", "originProof"}
    for record in (ref, v):
        require("q" in record, "missing source")
    if v["q"]["rule"] == "risk" and v["code"] == audit.FLANK:
        # Only the candidate list expands. The existing decision must remain.
        for a, b in zip(v["changes"], ref["changes"], strict=True):
            if a["kind"] == "option-aim":
                require(
                    a["decision"]["chosen"] == b["decision"]["chosen"],
                    "different choice",
                )
            else:
                require(a == b, "different feature")
        ignore.add("changes")
    require(
        {k: z for k, z in v.items() if k not in ignore}
        == {k: z for k, z in ref.items() if k not in ignore},
        "changed cost or result",
    )


def analyse(load):
    meta = metadata()
    roster = rejoin.frozen()
    _, old = sentinel_report.source(roster)
    uses = {m: {} for m in grid_policy.MODES}
    main = {}
    allrows = []
    locations = []
    stressed = []
    for tag, (prog, n, code) in SOURCES.items():
        seen = set()
        for q in prog.cases(roster):
            k = digest(q)
            v = load(tag, k, q)
            require(
                k not in seen
                and v["q"] == q
                and v["code"] == code
                and v["driver"] == meta["codes"][tag][2],
                "unverified run",
            )
            seen.add(k)
            lane = q["lane"]
            rule = q["rule"]
            source = old[lane, q["retry"]]
            require(
                source["stop"] == "var"
                and source["at"] == 14436
                and source["alert"]["book"] == 2,
                "wrong contact",
            )
            audit.verify(v, source)
            key = (tag, q["retry"], rule, q["feature"])
            require(key not in uses[lane], "repeated branch")
            uses[lane][key] = v
            if tag == "trade" and rule == "risk":
                check_extra(v)
            if tag in ("healthy", "relief"):
                ref = main[
                    digest(
                        {
                            k: x
                            for k, x in q.items()
                            if k not in ("firstSave", "extraWatch")
                        }
                    )
                ]

                def until_roll(t):
                    return t["contest"][
                        : next(
                            i
                            for i, z in enumerate(t["contest"])
                            if z["kind"] == "proxy-answer"
                        )
                    ]

                require(
                    2 * healthy.health(source) > 45
                    and healthy.health(v) == healthy.health(ref)
                    and until_roll(v) == until_roll(ref)
                    and v["borrowed"][:2] == ref["borrowed"][:2],
                    "different first cast",
                )
                x = next(z for z in v["contest"] if z["kind"] == "proxy-answer")
                y = next(z for z in ref["contest"] if z["kind"] == "proxy-answer")
                require(
                    not x["interrupted"]
                    and y["interrupted"]
                    and x["before"] == y["before"]
                    and x["after"] == y["after"],
                    "first save did not change",
                )
                stressed.append(
                    counts.measure(v)
                    | {
                        "initial": healthy.health(v),
                        "oldFace": y["face"],
                        "representative": 14,
                        "support": int(tag == "relief"),
                    }
                )
            elif tag == "trade" or rule == "flank":
                main[k] = v
                allrows.append(v)
            else:
                same_branch(v, main[k])
        require(len(seen) == n, "missing " + tag)
    meta["distance"] = grid_policy.choose(uses, audit.geometry)
    for lane, records in uses.items():
        if lane in meta["distance"]["quarantined"]:
            continue
        for (tag, i, rule, arm), v in records.items():
            for origin in mesh.vertices(lane, v, flank.ORIGINS, flank.ANCHORS):
                locations.append(
                    {
                        "mode": lane,
                        "trial": tag,
                        "retry": i,
                        "rule": rule,
                        "feature": arm,
                        "host": origin["host"],
                        "token": origin["token"],
                        "at": origin["at"],
                        "where": origin["point"],
                        "x": origin["vertex"][0],
                        "y": origin["vertex"][1],
                        "feet": origin["fee"],
                        "foes": " ".join(origin["cluster"]),
                        "friends": " ".join(origin["near"]),
                    }
                )
    require(len(allrows) == 1024, "controls counted as contacts")
    matched = counts.tables(allrows)
    matched["healthy"] = stressed
    matched["wight"] = counts.risks(matched["decisions"])
    return meta, matched | {"positions": locations, "adjacent": list(mesh.footprints())}


def publish(root, out):
    require(
        not out.exists()
        and all(not p.resolve().is_relative_to(ROOT.resolve()) for p in (root, out)),
        "only new external output",
    )
    for tag, (program, _, code) in SOURCES.items():
        verify_bundle(root / "vault" / code, code)
        require((root / (tag + ".mjs")).read_text() == program.driver(), "wrong driver")
    out.mkdir(parents=True)
    with lzma.open(out / TAPE, "wb", preset=3) as stream:

        def load(tag, key, q):
            v = json.loads((root / tag / (key + ".json")).read_bytes())
            raw = encode([tag, key, {k: w for k, w in v.items() if k != "q"}])
            require(
                len(raw) < 524288 and b"/home/" not in raw and b"/tmp/" not in raw,
                "local path",
            )
            stream.write(raw + b"\n")
            return v

        meta, tables = analyse(load)
    meta["tape"] = sha((out / TAPE).read_bytes())
    meta["tables"] = [
        save(out, k, rows, compress=k in ("visits", "positions", "switches", "pairs"))
        for k, rows in tables.items()
    ]
    (out / "evidence.json").write_bytes(encode(meta) + b"\n")
    return meta["distance"]


def verify(folder=PUBLIC):
    info = json.loads((folder / "evidence.json").read_bytes())
    rows = info.pop("tables")
    require(info.pop("tape") == sha((folder / TAPE).read_bytes()), "wrong tape")
    with lzma.open(folder / TAPE) as tape:

        def load(tag, key, q):
            name, record, v = json.loads(next(tape))
            require((name, record) == (tag, key) and "q" not in v, "wrong pairing")
            return v | {"q": q}

        meta, tables = analyse(load)
        require(info == meta and next(tape, None) is None, "outdated protocol")
    require(
        {p.name for p in folder.iterdir()}
        == {TAPE, "evidence.json", *(r[0] for r in rows)},
        "different inventory",
    )
    for (k, cases), (name, n, h) in zip(tables.items(), rows, strict=True):
        require(
            name
            == k
            + ".csv"
            + (".gz" if k in ("visits", "positions", "switches", "pairs") else "")
            and len(cases) == n
            and sha((folder / name).read_bytes()) == h
            and data(folder / name)
            == [
                {key: str(x) if x is not None else "" for key, x in row.items()}
                for row in cases
            ],
            "wrong output " + k,
        )
    return meta["distance"]


if __name__ == "__main__":
    args = sys.argv[1:]
    require(len(args) <= 2, "expected [folder] or [work new-folder]")
    if len(args) == 2 and args[0] == "--cold":
        rebuild(Path(args[1]))
    elif len(args) == 2:
        print(publish(*map(Path, args)))
    else:
        print(verify(*map(Path, args)))
