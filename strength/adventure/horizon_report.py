"""Frozen 2E spells, alert, transit and continuation receipts, separate from scoring."""

import json
import lzma
import sys
from collections import Counter
from pathlib import Path

from . import grid_policy, rejoin, roving
from . import horizon_after as check
from . import horizon_assemble as share
from . import horizon_check as audit
from . import horizon_courier as red
from . import horizon_exile as exile
from . import horizon_results as results
from . import horizon_resume as resume
from . import horizon_shelter as home
from . import horizon_tail as tail
from . import horizon_tracks as tracks
from . import horizon_ward as ward
from . import horizon_watch as watch
from . import rejoin_report as previous
from . import rejoin_reserve as saved
from .captive_report import data
from .chain_catalog import read, require
from .chapter_trials import save
from .live_pilot import ROOT, sha
from .validation import digest, encode, verify_bundle

HERE = Path(__file__).parent
PUBLIC = ROOT / "docs/work-notes/horizon-20261224"
TAPE = "journals.jsonl.xz"
PROGRAMS = {
    "wards": (ward, "c936edd754a98909e75b2e3fecc4ae3e29eb401157a4493155eed239ba9222f7"),
    "exile": (
        exile,
        "49ed42b1c9fb0eb91627d905fff7b32e4e34cb07cece5aab3a0202bc28aa58ba",
    ),
    "regroup": (
        resume,
        "6f0425d1bed8cbfb2cf3084dd60b9ada9f0f6a0bde527447f2b696c304ea6d3e",
    ),
    "trails": (
        tracks,
        "3a87fb6cadd7a1fc61a6004675aacbda0c80e4f030a6c21f547dda4991e9f8d9",
    ),
    "deeper": (
        tail,
        "36eb83ccd25d8de8f7a9635b2ef5507d7114a4795e8f50d51c5c923daaca153b",
    ),
    "watchpost": (
        watch,
        "0dbd0cacd99283b1b8722f52483be689270759c11103572c7651ae916083fa40",
    ),
    "shelter": (
        home,
        "ed6d807f9410586b3c96a377fa2c29be3c9bd4e799c561c0315d5f1f27109d75",
    ),
    "courier": (
        red,
        "d84e8de88d0fe9352728fcacac88f54297e8fcbc175c0bf6105bdd3ddb902612",
    ),
    "assemble": (
        share,
        "215f50c743b3c8c836797604802ef784849802158c48615641a77aa20f20fb95",
    ),
}
FILES = (
    "ward.py",
    "ward.js.inc",
    "exile.py",
    "exile.js.inc",
    "tracks.py",
    "tracks.js.inc",
    "tail.py",
    "tail.js.inc",
    "time.py",
    "resume.py",
    "shelter.py",
    "shelter.js.inc",
    "courier.py",
    "assemble.py",
    "watch.py",
    "results.py",
    "report.py",
    "check.py",
    "after.py",
)
ASSIGNMENTS = ("keep", "aid4", "ward-key", "ward-medic")


def references():
    prior = previous.PUBLIC
    old = json.loads((prior / "evidence.json").read_bytes())
    require(sha((prior / previous.TAPE).read_bytes()) == old["tape"], "changed parent")
    refs = [
        (roving.BOOK, roving.ZONE + x)
        for x in (
            "/5/entries/4/entries/3",
            "/5/entries/4/entries/4",
            "/5/entries/6",
            "/5/entries/7",
            "/6/entries/9",
            "/9/entries/5",
            "/9/entries/6",
        )
    ]
    refs.extend(("spells/spells-xphb.json", "/spell/" + str(i)) for i in (1, 26, 91))
    refs.extend(
        ("variantrules.json", "/variantrule/" + str(i)) for i in (147, 195, 220)
    )
    refs.extend(
        [
            ("bestiary/bestiary-mm.json", "/monster/395"),
            ("book/book-xdmg.json", "/bookData/0/data/1/entries/8/entries/7/entries/6"),
            (
                "book/book-xdmg.json",
                "/bookData/0/data/1/entries/8/entries/6/entries/3/entries/5/entries/1",
            ),
            ("actions.json", "/action/37"),
            ("items-base.json", "/baseitem/7"),
            ("items.json", "/item/1786"),
            ("items-base.json", "/itemProperty/3"),
            ("class/class-rogue.json", "/class/1/startingEquipment"),
        ]
    )
    return {
        "schema": "horizon-v1",
        "rankEligible": False,
        "scoresWritten": False,
        "prior": sha((prior / "evidence.json").read_bytes()),
        "program": {tag: [h, digest(m.driver())] for tag, (m, h) in PROGRAMS.items()},
        "packs": [watch.kit(n) for n in (9, 10)],
        "sources": {f + "#" + p: digest(read(f, p)) for f, p in refs},
        "local": {k: sha((HERE / ("horizon_" + k)).read_bytes()) for k in FILES},
    }


def prior_controls():
    rows = {}
    with lzma.open(previous.PUBLIC / previous.TAPE) as f:
        for line in f:
            if line.startswith(b'["reserve",'):
                _tag, k, v = json.loads(line)
                require(
                    v["code"] == ward.PARENT and v["driver"] == digest(saved.driver()),
                    "changed parent condition",
                )
                rows[k] = v
    require(len(rows) == 360, "missing calibration")
    return rows


def consult(v, ref):
    q = v["q"]
    if q["arm"] not in ("keep", "aid4") or q["seed"] % 4:
        return 0
    key = {k: s for k, s in q.items() if k not in ("ward", "arm")} | {
        "subset": "stride"
    }
    origin = ref[digest(key)]
    require(
        all(v[k] == x for k, x in origin.items() if k not in ("code", "driver")),
        "changed trace",
    )
    return 1


def calculate(load):
    meta = references()
    previous_runs = prior_controls()
    inputs = rejoin.frozen()
    first = {}
    continuation = {}
    loads = {}
    house = []
    extra = []
    restored = []
    cohort = {m: {} for m in grid_policy.MODES}
    checked = 0
    recovered = 0
    counts = Counter()
    seen = set()
    for tag, (module, code) in PROGRAMS.items():
        if tag == "wards":
            qs = module.cases(inputs, ASSIGNMENTS)
        elif tag == "watchpost":
            qs = module.cases(loads)
        elif tag == "regroup":
            qs = module.cases({k: v for k, v in first.items() if k[-1] in ASSIGNMENTS})
        else:
            qs = module.cases(inputs)
        for q in qs:
            stamp = digest(q)
            v = load(tag, stamp, q)
            require(
                v["q"] == q
                and v["code"] == code
                and v["driver"] == meta["program"][tag][1]
                and v["rankEligible"] is False
                and (tag, stamp) not in seen,
                "wrong request",
            )
            counts[tag] += 1
            seen.add((tag, stamp))
            k = q["level"], q["seed"], q["lane"], q["arm"]
            token = tag, digest({i: x for i, x in q.items() if i != "lane"})
            require(token not in cohort[k[2]], "repeated opening")
            cohort[k[2]][token] = v
            if tag in ("wards", "exile", "regroup", "trails"):
                audit.opening(v)
                if tag == "trails":
                    check.tracks(v, first[(*k[:3], "banish-local")])
                if tag == "regroup":
                    check.resumed(v, first[k])
                    recovered += int(first[k]["stop"] == "reassess")
                    restored.append(
                        {
                            "level": k[0],
                            "seed": k[1],
                            "mode": k[2],
                            "plan": k[3],
                            "before": first[k]["at"],
                            "at": v["at"],
                            "stop": v["stop"],
                            "passed": int(v["passed"]),
                        }
                    )
                else:
                    require(k not in first, "duplicate")
                if tag == "wards":
                    checked += consult(v, previous_runs)
                first[k] = v
            elif tag == "deeper":
                check.follow(v, first[check.arm(v)], before_watch=True)
                loads[stamp] = v
                continuation[(*k, q["window"])] = v
            elif tag == "watchpost":
                base = loads[digest({x: y for x, y in q.items() if x != "spare"})]
                ref = first[check.arm(v)]
                check.watch(base, v, ref)
                if not q["spare"]:
                    continuation[(*k, q["window"])] = v
                e = v["extension"]
                extra.append(
                    dict(
                        spare=int(q["spare"]),
                        arrows=len(e["arrows"]),
                        giantDead=int(e["giant"]["dead"]),
                        **results.relay(ref, v),
                    )
                )
            else:
                check.door(v)
                house.append(
                    dict(
                        test=tag,
                        investigate=int(q.get("investigate", tag == "courier")),
                        **results.keys(v),
                    )
                )
    require(
        checked == 128
        and recovered == 2
        and counts
        == {
            "wards": 1024,
            "exile": 320,
            "regroup": 2,
            "trails": 128,
            "deeper": 384,
            "watchpost": 32,
            "shelter": 64,
            "courier": 64,
            "assemble": 128,
        },
        "incomplete schedule",
    )

    def measure(mode, ticket, v):
        if "extension" in v:
            return  # all of these preambles have already been independently checked
        audit.geometry(mode, ticket, v.get("initial", v))

    meta["distance"] = grid_policy.choose(cohort, measure)
    meta["counts"] = dict(counts)
    meta["unchanged"] = checked
    detail, summary = results.cohort(first)
    pairs, forward = results.cover(continuation, first)
    return meta, {
        "openings": detail,
        "summary": summary,
        "follow": pairs,
        "windows": forward,
        "arrows": extra,
        "access": house,
        "recovered": restored,
    }


def publish(root, destination):
    require(
        not destination.exists()
        and not root.resolve().is_relative_to(ROOT.resolve())
        and not destination.resolve().is_relative_to(ROOT.resolve()),
        "use a fresh external folder",
    )
    for _, address in PROGRAMS.values():
        verify_bundle(root / "vault" / address, address)
    destination.mkdir(parents=True)
    with lzma.open(destination / TAPE, "wb", preset=3) as stream:

        def load(tag, key, q):
            v = json.loads((root / tag / (key + ".json")).read_bytes())
            require(v["q"] == q, "changed request")
            record = encode([tag, key, {k: x for k, x in v.items() if k != "q"}])
            require(
                len(record) < 524288
                and b"/home/" not in record
                and b"/tmp/" not in record,
                "not for publication",
            )
            stream.write(record + b"\n")
            return v

        meta, tables = calculate(load)
    meta["tape"] = sha((destination / TAPE).read_bytes())
    meta["tables"] = [
        save(destination, k, rows, compress=k in ("openings", "follow"))
        for k, rows in tables.items()
    ]
    (destination / "evidence.json").write_bytes(encode(meta) + b"\n")
    return meta["counts"]


def verify(folder=PUBLIC):
    meta = json.loads((folder / "evidence.json").read_bytes())
    files = meta.pop("tables")
    require(meta.pop("tape") == sha((folder / TAPE).read_bytes()), "changed log")
    with lzma.open(folder / TAPE) as stream:

        def load(tag, key, q):
            label, identity, v = json.loads(next(stream))
            require((label, identity) == (tag, key) and "q" not in v, "reordered run")
            return v | {"q": q}

        expected, tables = calculate(load)
        require(expected == meta and next(stream, None) is None, "stale evidence")
    for (k, rows), (name, n, h) in zip(tables.items(), files, strict=True):
        require(
            name == k + ".csv" + (".gz" if k in ("openings", "follow") else "")
            and len(rows) == n
            and sha((folder / name).read_bytes()) == h
            and data(folder / name)
            == [
                {k: str(v) if v is not None else "" for k, v in r.items()} for r in rows
            ],
            "changed " + k,
        )
    return meta["counts"]


if __name__ == "__main__":
    paths = list(map(Path, sys.argv[1:]))
    require(len(paths) <= 2, "expected [folder] or [runs new-folder]")
    print(publish(*paths) if len(paths) == 2 else verify(*paths))
