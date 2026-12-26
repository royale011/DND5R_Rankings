"""2E briefing, live reactions, same-watch patrols and held-out checks. No score writes."""

import json
import lzma
import sys
from collections import Counter, defaultdict
from pathlib import Path

from . import (
    grid_policy,
    rejoin,
    roving,
    vault_advance,
    vault_confirm,
    vault_darts,
    vault_fresh,
    vault_move,
    vault_notice,
    vault_odds,
    vault_ready,
    vault_repeat,
    vault_response,
    vault_resume,
    vault_rise,
    vault_shield,
    vault_spark,
    vault_warned,
)
from . import horizon_exile as policy
from . import horizon_report as baseline
from . import horizon_ward as control
from . import vault_checks as checks
from . import vault_results as stats
from . import vault_west as contact
from .captive_report import data
from .chain_catalog import read, require
from .chapter_trials import save
from .live_pilot import ROOT, sha
from .validation import digest, encode, verify_bundle

HERE = Path(__file__).parent
PUBLIC = ROOT / "docs/work-notes/vault-20261225"
TAPE = "sessions.jsonl.xz"
PROGRAMS = {
    "notice": (
        vault_notice,
        "a80278534bba50bc543399a87fa35752010cb77205455bf8481f3fd6537cd2df",
    ),
    "moving": (
        vault_move,
        "d4e22e28aa1ae9735efe460d1a11b77f75f3fc30e563248c41f5e275bdd23014",
    ),
    "shields": (
        vault_shield,
        "4ad73e4a8d74561ea4d304d335e6c0c9488c6e6004c115d022dee81bd34d8e51",
    ),
    "ready": (
        vault_ready,
        "53dbe37fa5c729d4ef0c1022116ffafd727d869a38fc14fa765232db46323891",
    ),
    "fresh": (
        vault_fresh,
        "53dbe37fa5c729d4ef0c1022116ffafd727d869a38fc14fa765232db46323891",
    ),
    "rise": (
        vault_rise,
        "04e5b9410024cd76f0d1eca672fa2f63996f1fb1ce4533a9930558272d49d43d",
    ),
    "warned": (
        vault_warned,
        "4a0881b7e967330d6aa5a2d6cb553d577b1cc70744de39b7be916e50ec4f6189",
    ),
    "resumed": (
        vault_resume,
        "68ba15d889480d09eef2fe450589b062590372ae10f5b67e0df1ca964f0ba3e4",
    ),
    "darts": (
        vault_darts,
        "151837aef1009d9f8e4a10aad4b96daf4d96b0ef0f285ca8c07d09e6f82f0fd8",
    ),
    "respond": (
        vault_response,
        "63d46208ef029dd23b585858efb0aef69647362f1eea82b27bfce42351fadd9d",
    ),
    "repeats": (
        vault_repeat,
        "00f66dd4f6af44cf9a9d33f3d76a54d2a58b3a311b5f71d1d596c980aea3c5e0",
    ),
    "confirm": (
        vault_confirm,
        "00f66dd4f6af44cf9a9d33f3d76a54d2a58b3a311b5f71d1d596c980aea3c5e0",
    ),
    "advance": (
        vault_advance,
        "a89bac4eb8d9a761ad763bf6207587303e734a6d6fcd475ae5cd09a99fd7cea1",
    ),
    "spark": (
        vault_spark,
        "d1e87771d2ad0732f0db7d4e44ec3bd7bd14dd312c234272a82ae9febb7f0b11",
    ),
}
NATIVE = "46f334e10a11a5a292824e43d2dd94eca3b7c61b529ce7ac3d0b025ab17c3aad"
FILES = [
    "vault_advance.py",
    "vault_odds.py",
    "vault_confirm.py",
    "vault_checks.py",
    "vault_darts.js.inc",
    "vault_darts.py",
    "vault_fresh.py",
    "vault_move.py",
    "vault_notice.py",
    "vault_reaction.js.inc",
    "vault_ready.py",
    "vault_repeat.py",
    "vault_response.py",
    "vault_results.py",
    "vault_resume.py",
    "vault_rise.js.inc",
    "vault_rise.py",
    "vault_rise_policy.js.inc",
    "vault_shield.py",
    "vault_spark.js.inc",
    "vault_spark.py",
    "vault_warned.py",
    "vault_west.py",
    "vault_report.py",
]
COUNTS = dict(
    zip(
        PROGRAMS,
        (192, 64, 640, 192, 384, 56, 36, 36, 24, 60, 204, 192, 102, 48),
        strict=True,
    )
)


def references():
    old = json.loads((baseline.PUBLIC / "evidence.json").read_bytes())
    require(
        old["tape"] == sha((baseline.PUBLIC / baseline.TAPE).read_bytes()),
        "changed parent",
    )
    source = [
        (roving.BOOK, roving.ZONE + p)
        for p in (
            "/5/entries/4/entries/3",
            "/5/entries/6",
            "/5/entries/7",
            "/6/entries/9",
            "/9/entries/5",
        )
    ]
    source.extend(
        ("spells/spells-xphb.json", "/spell/" + str(i))
        for i in (1, 26, 79, 103, 220, 304)
    )
    source.extend(
        ("book/book-xphb.json", "/bookData/0/data/" + p)
        for p in (
            "1/entries/13/entries/5",
            "1/entries/17/entries/4/entries/1",
            "7/entries/3/entries/4/entries/1",
        )
    )
    source.extend(
        ("bestiary/bestiary-tftyp.json", "/monster/" + str(i)) for i in (13, 113)
    )
    return {
        "schema": "vault-1",
        "rankEligible": False,
        "scoresWritten": False,
        "primary": "banish-local",
        "known": "briefed",
        "native": NATIVE,
        "program": {k: [h, digest(m.driver())] for k, (m, h) in PROGRAMS.items()},
        "prior": sha((baseline.PUBLIC / "evidence.json").read_bytes()),
        "sources": {f + "#" + s: digest(read(f, s)) for f, s in source},
        "cleric": digest(vault_spark.references()),
        "local": {x: sha((HERE / x).read_bytes()) for x in FILES},
        "newSeeds": [vault_fresh.FIRST, vault_fresh.N],
    }


def previous(records):
    data_ = {}
    with lzma.open(baseline.PUBLIC / baseline.TAPE) as tape:
        for line in tape:
            if line.startswith((b'["wards",', b'["exile",')):
                label, key, v = json.loads(line)
                data_[label, key] = v
    result = {}
    for label, qs in (
        ("wards", control.cases(records, baseline.ASSIGNMENTS)),
        ("exile", policy.cases(records)),
    ):
        code = baseline.PROGRAMS[label][1]
        driver = digest(baseline.PROGRAMS[label][0].driver())
        for q in qs:
            v = data_[label, digest(q)]
            require([v["code"], v["driver"]] == [code, driver], "wrong parent")
            result[(*stats.key(q), q["arm"])] = v | {"q": q}
    return result


def phase_key(q):
    return (
        *stats.mode(q),
        q["watchRest"],
        q["hears"],
        q["priority"],
        q.get("split", False),
    )


def compare_visit(child, old):
    require(
        child["actors"] == old["actors"]
        and child["turns"] == old["turns"]
        and child["rolls"] == old["rolls"]
        and child["west"] == old["west"]
        and child["salvos"] == old["salvos"]
        and child["final"] == old["final"]
        and child["stop"] == old["stop"],
        "changed zero draw",
    )


def calculate(load):
    meta = references()
    inputs = rejoin.frozen()
    old = previous(inputs)
    paired = {k: {} for k in grid_policy.MODES}
    started = {}
    new = {}
    signals = {}
    baseline_alert = {}
    totals = Counter()
    pressure = {}
    close = []
    paid = []
    alarm = []
    repairs = []
    witnesses = []
    reps = defaultdict(Counter)
    days = defaultdict(lambda: defaultdict(dict))
    for k, v in old.items():
        _level, seed, lane, name = k
        if name == "banish-local":
            days["all"]["off"][k[:3]] = v
        if (
            name in ("keep", "ward-key", "ward-medic", "banish-blocked", "banish-local")
            and seed % 4 == 0
        ):
            days["disclosure"]["blocked" if name == "banish-blocked" else name][
                k[:3]
            ] = v
    for tag, (m, code) in PROGRAMS.items():
        jobs = m.cases(new if tag == "spark" else inputs)
        for q in jobs:
            key = digest(q)
            v = load(tag, key, q)
            require(
                v["q"] == q
                and [v["code"], v["driver"]] == meta["program"][tag]
                and not v["rankEligible"],
                "unbound run",
            )
            totals[tag] += 1
            pair = tag, digest({k: t for k, t in q.items() if k != "lane"})
            lane = q["lane"]
            point = stats.key(q)
            require(pair not in paired[lane], "duplicate branch")
            paired[lane][pair] = v
            checks.common(v)
            if "news" in v and q["notice"]:
                checks.verify_news(v)
            if "windows" in v:
                checks.shield(v)
            if tag in ("notice", "moving"):
                name = q["notice"]
                if tag == "notice":
                    signals[point, name] = v
                if tag == "moving":
                    ref = signals[point, name]
                    require(
                        ref["news"] == v["news"] and ref["banish"] == v["banish"],
                        "rewrite failed attempt",
                    )
                days["disclosure"]["move" if tag == "moving" else name][point] = v
            elif tag == "shields":
                started[stats.mode(q)] = v
                if q["arm"] == "banish-local":
                    if q["shield"] == "off":
                        checks.identical(old[(*point, "banish-local")], v)
                    if q["shield"] == "hidden":
                        days["all"]["hidden"][point] = v
                    if point[1] % 4 == 0:
                        days["defense"][q["shield"]][point] = v
                else:
                    days["reply"]["prepaid" if q["arm"] == "briefed" else q["arm"]][
                        point
                    ] = v
            elif tag == "ready":
                if q["notice"] == "briefed":
                    b = days["reply"]["prepaid"][point]
                    require(
                        all(
                            b[k] == v[k]
                            for k in (
                                "turns",
                                "windows",
                                "spells",
                                "final",
                                "rolls",
                                "counters",
                                "actors",
                            )
                        ),
                        "knowledge changes old payment",
                    )
                days["reply"][q["notice"]][point] = v
            elif tag == "fresh":
                new[key] = v
                days["new"][q["arm"]][point] = v
                days["adjusted"][q["arm"]][point] = v
            elif tag == "spark":
                orig = new[
                    digest(
                        {
                            k: z
                            for k, z in q.items()
                            if k not in ("spare", "meet", "amulet")
                        }
                    )
                ]
                checks.rescue(v, orig)
                if q["amulet"] and not q["spare"]:
                    days["adjusted"][q["arm"]][point] = v
                repairs.append(stats.resource(v))
            else:
                contact.west(v, started[stats.mode(q)])
                a = stats.alert_row(tag, v)
                alarm.append(a | {"retry": q.get("retry"), "chosen": q.get("chosen")})
                if tag == "respond":
                    baseline_alert[phase_key(q)] = v
                if tag == "advance":
                    ref = pressure[lane, q["chosen"], q["retry"]]
                    contact.advance(v, ref)
                    close.append(
                        {
                            "mode": lane,
                            "retry": q["retry"],
                            "choice": q["chosen"],
                            "offset": int(q["offset"]),
                            "moved": len(v["approachMoves"]),
                            "melee": sum(
                                len(s) == 2
                                for t, who, i, s in v["salvos"]
                                if who.startswith("west-") and who != "west-0"
                            ),
                            "aim": " ".join(
                                x[5]
                                for x in v["spells"]
                                if x[0] >= 14418
                                and x[2] == "cast-fireball"
                                and x[3] == 5
                            ),
                            "full": a["full"],
                            "linked": a["linked"],
                            "death": a["dead"],
                            "stop": a["now"],
                            "reference": int(stats.early(ref)),
                        }
                    )
                    if q["retry"]:
                        witnesses.extend(
                            z
                            | {
                                "chosen": "close-"
                                + q["chosen"]
                                + ("-aim" if q["offset"] else ""),
                                "retry": q["retry"],
                            }
                            for z in stats.witness(v)
                        )
                if tag == "repeats":
                    pressure[lane, q["chosen"], q["retry"]] = v
                if tag in ("repeats", "confirm"):
                    ref = baseline_alert[phase_key(q)]
                    require(
                        ref["branch"][:2] == v["branch"][:2]
                        and [z for z in ref["turns"] if z[0] < 14418]
                        == [z for z in v["turns"] if z[0] < 14418],
                        "alert prefix changed",
                    )
                    if q["retry"] == 0 and q["identify"]:
                        compare_visit(v, ref)
                    if q["retry"]:
                        witnesses.extend(
                            z | {"chosen": q["chosen"], "retry": q["retry"]}
                            for z in stats.witness(v)
                        )
                        reps[lane, q["chosen"], tag].update(
                            {
                                "n": 1,
                                "full": a["full"],
                                "passed": a["handoff"],
                                "link": int(bool(a["linked"])),
                                "alive": a["healthy"],
                                "deaths": a["dead"],
                                "late": int(v["stop"] == "alert"),
                                "interrupted": int(v["stop"] == "var"),
                                "after": a["secondHelp"] is not None,
                            }
                        )
            if tag in ("shields", "fresh"):
                for w in v["windows"]:
                    if not w["raw"]:
                        continue
                    paid.append(
                        {
                            "group": tag,
                            "arm": q["arm"],
                            "mode": lane,
                            "level": point[0],
                            "seed": point[1],
                            "plan": q["shield"],
                            "at": w["at"],
                            "actor": w["attacker"],
                            "turn": w["marker"],
                            "hit": w["total"],
                            "visible": int("total" in w["observation"]),
                            "cast": w["cast"],
                            "prior": int(w["prior"]),
                            "overlap": int(w["own"]),
                            "stopped": int(w["stopped"]),
                        }
                    )
    require(totals == COUNTS, "incomplete ledger")
    require(
        len(reps) == 16
        and all(
            n["n"] == (vault_repeat.COUNT if tag == "repeats" else 48)
            for (_, _, tag), n in reps.items()
        ),
        "missing repeats",
    )
    meta["counts"] = dict(totals)
    meta["distance"] = grid_policy.choose(paired, contact.geometry)
    rows, summary = stats.day_rows(days)
    return meta, {
        "melee": close,
        "odds": [vault_odds.benchmark(x) for x in (False, True)],
        "openings": rows,
        "summary": summary,
        "alarm": alarm,
        "checks": paid,
        "medical": repairs,
        "links": witnesses,
        "repeat": [
            dict(mode=k[0], plan=k[1], block=k[2], **v) for k, v in sorted(reps.items())
        ],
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
    verify_bundle(root / "vault" / NATIVE, NATIVE)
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
        save(destination, k, rows, compress=k in ("openings", "alarm"))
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
            name == k + ".csv" + (".gz" if k in ("openings", "alarm") else "")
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
