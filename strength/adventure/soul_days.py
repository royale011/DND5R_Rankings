"""One first-gate report and one actual receipt per opening, strategy and ruler."""

import json
import lzma
import sys
from collections import Counter, defaultdict
from pathlib import Path

from . import legion_checks as guards
from . import roving
from . import roving_audit as passage
from . import roving_study as mission
from . import soul_gates as gates
from . import soul_reserve as reserve
from . import soul_scope as start
from .captive_report import data
from .chain_catalog import require
from .chapter_trials import save
from .live_pilot import ROOT, sha
from .validation import digest, encode, verify_bundle

PUBLIC = ROOT / "docs/work-notes/passage-20261224"
HERE = Path(__file__).parent
NAMES = ("matches", "results", "switches")
TAPE = "days.jsonl.xz"
PROGRAMS = {
    "journeys": (
        "9a8184a0e3d96aa0c6fa1b44c27bcec213bddba6edbd19ec7e472794ae83181d",
        gates.driver,
    )
}
PROGRAMS["bank"] = (
    "1728758f292936a6d3a9aa480feede06aabb79a289ddca125f402afc4e49fd8e",
    gates.driver,
)
PROGRAMS["last"] = (
    "5bc104cadb6a27ce79ca46d503bd3d7727e6eaf579163b3cba5d26e3259da953",
    gates.driver,
)
FILES = ("gates.py", "days.py", "finish.py", "reserve.py")


def audit(early, v):
    require(
        early["stop"] is None
        and early["at"] == v["start"]["at"]
        and v["start"]["actors"] == early["actors"]
        and v["aims"] == early["aims"]
        and not v["rankEligible"],
        "entry changed",
    )
    for name in ("salvos", "shots", "spells", "care"):
        require(v[name][: len(early[name])] == early[name], "different payment " + name)
    check_end(v)


def check_end(v):
    passage.known.check(
        v | {"salvos": [s for s in v["salvos"] if not s[1].startswith("roaming-")]}
    )
    if roving.first(v):
        t = roving.first(v)[0]
        check = v["boundary"][0]
        require(
            check["at"] == t
            and check["rolled"]
            and check["called"] == bool(v["q"]["detail"]["people"])
            and check["level"] == 0
            and not check["covering"],
            "different alert",
        )
        passage.response(v)
        guards.column(v, t)
        guards.magic(v, t)
    else:
        require(not v["passed"] and not v["boundary"], "no gate")
    if v["passed"]:
        require(
            v["proof"]["key"] == v["key"]["id"] == "rebel-key"
            and v["reusable"]
            and v["proof"]["custodian"] == v["key"]["holder"] == "follow-lead"
            and {
                x[1]
                for x in v["receipts"]
                if x[2] == "cross-black" and x[5] == "g33" and x[0] <= v["proof"]["at"]
            }
            == {"follow-lead", "follow-partner"},
            "incorrect receipt",
        )


def observation(earlier, game):
    v = game or earlier
    now = v["at"]
    full = int(game is not None and mission.full(v))
    paid = [r for r in v["spells"] if r[3] and r[4] == "slot"]
    new = bool(game and any(x["kind"] == "var-notice" for x in game["pending"]))
    # Not reaching a milestone is recorded as 'unconfirmed', never a final failed score.
    return {
        "ready": int(earlier["stop"] is None),
        "g31": int(game is not None and "g31" in game["halted"]),
        "g33": int(game is not None and "g33" in game["halted"]),
        "handoff": int(bool(game and game["passed"])),
        "full": full,
        "pending": 1 - full,
        "notice": int(new),
        "at": now,
        "slots": len(paid),
        "fourth": sum(r[3] == 4 for r in paid),
        "remainingFour": v["actors"][0][2][3],
        "dead": sum(x["dead"] for x in v["final"]),
        "priestDead": int(v["final"][1]["dead"]),
        "down": sum(not x["dead"] and not x["hp"] for x in v["final"]),
    }


def calculate(load, folder):
    start.verify(folder)
    with lzma.open(folder / start.TAPE) as f:
        records = {(name, token): x for name, token, x in map(json.loads, f)}

    def look(name, q):
        return records[name, digest(q)] | {"q": q}

    codes = {n: [h, digest(f())] for n, (h, f) in PROGRAMS.items()}
    info = {
        "schema": "soul-day-v1",
        "rankEligible": False,
        "scoresWritten": False,
        "programs": codes,
        "prior": sha((folder / "evidence.json").read_bytes()),
        "source": {file: sha((HERE / ("soul_" + file)).read_bytes()) for file in FILES},
    }
    rows = []
    matches = {}
    batches = defaultdict(Counter)
    jobs = set()
    initial = list(gates.selected(roving.sources(), look))
    for (level, seed, mode, group), first, q in initial:
        value = None
        if q:
            token = digest(q)
            require(token not in jobs, "repeated followup")
            jobs.add(token)
            value = load("journeys", token, q)
            require(
                value["q"] == q
                and [value["code"], value["driver"]] == codes["journeys"],
                "unexpected continuation",
            )
            audit(first, value)
        v = value or first
        row = observation(first, value)
        fields = tuple(row)
        entry = dict(
            level=level,
            seed=seed,
            mode=mode,
            plan=group,
            stop=v["stop"],
            entryStamp=digest(first["q"]),
            returnStamp=digest(q) if q else None,
            **row,
        )
        rows.append(entry)
        matches[level, seed, mode, group] = entry
        for part in ("all", str(level), "A" if seed < 310000 else "B"):
            acc = batches[mode, group, part]
            acc.update(row)
            acc["n"] += 1
    banked = Counter()
    for strategy, tag in (("hold", "bank"), ("always", "last")):
        for full, prior, _ in initial:
            level, seed, mode, group = full
            if group != "cover":
                continue
            entry = matches[level, seed, mode, "hold" if tag == "last" else "cover"] | {
                "plan": strategy
            }
            cut = reserve.decision(prior, tag == "last")
            if cut is not None:
                q = gates.request(prior["q"])
                token = digest(q)
                v = load(tag, token, q)
                require(
                    v["q"] == q
                    and [v["code"], v["driver"]] == codes[tag]
                    and not v["rankEligible"],
                    "wrong reserve case",
                )
                for name in ("spells", "shots", "salvos", "care"):

                    def prefix(row, name=name, cut=cut):
                        return [
                            x
                            for x in row[name]
                            if (x["at"] if isinstance(x, dict) else x[0]) < cut
                        ]

                    require(
                        prefix(v) == prefix(prior), "reserve changed earlier decisions"
                    )
                require(
                    not any(
                        x[0] == cut and x[1] == "wizard" and x[5] in ("gap32", "far32")
                        for x in v["spells"]
                    ),
                    "spent reserved slot",
                )
                reached = v["start"]["cause"] is None
                if reached:
                    check_end(v)
                else:
                    require(
                        not v["passed"] and not v["halted"] and not v["boundary"],
                        "unearned route",
                    )
                start.inspect(v, mode)
                record = observation({"stop": v["start"]["cause"]}, v)
                entry = (
                    entry
                    | record
                    | {
                        "stop": v["stop"],
                        "entryStamp": token,
                        "returnStamp": token if reached else None,
                    }
                )
                banked[tag] += 1
            rows.append(entry)
            matches[level, seed, mode, strategy] = entry
            for part in ("all", str(level), "A" if seed < 310000 else "B"):
                acc = batches[mode, strategy, part]
                acc.update({field: entry[field] for field in fields})
                acc["n"] += 1
    require(
        len(matches) == len(rows) == 1536
        and len(jobs)
        == sum(x["ready"] for x in rows if x["plan"] not in ("hold", "always"))
        == 644
        and banked == {"bank": 102, "last": 104}
        and all(v["n"] == (128 if k[2] == "all" else 64) for k, v in batches.items()),
        "wrong denominator",
    )
    totals = [
        dict(mode=m, plan=g, part=b, **v) for (m, g, b), v in sorted(batches.items())
    ]
    changes = []
    for l, s, m, g in sorted(matches):
        if g != "locked":
            continue
        for a, b in (
            ("locked", "space"),
            ("locked", "focus"),
            ("locked", "cover"),
            ("focus", "cover"),
            ("space", "cover"),
            ("cover", "hold"),
            ("locked", "hold"),
            ("hold", "always"),
        ):
            left, right = matches[l, s, m, a], matches[l, s, m, b]
            changes.append(
                {
                    "mode": m,
                    "level": l,
                    "seed": s,
                    "pair": a + "/" + b,
                    "was": left["stop"],
                    "now": right["stop"],
                    "confirm": right["full"] - left["full"],
                    "toGate": right["ready"] - left["ready"],
                    "deaths": right["dead"] - left["dead"],
                    "fourth": right["fourth"] - left["fourth"],
                }
            )
    info["counts"] = {"journeys": len(jobs), **banked}
    return info, [rows, totals, changes]


def publish(root, out, parent=start.PUBLIC):
    require(
        not out.exists()
        and not root.resolve().is_relative_to(ROOT.resolve())
        and not out.resolve().is_relative_to(ROOT.resolve()),
        "fresh external folder",
    )
    for addr, _ in PROGRAMS.values():
        verify_bundle(root / "vault" / addr, addr)
    out.mkdir(parents=True)
    with lzma.open(out / TAPE, "wb", preset=4) as f:

        def load(tag, key, q):
            v = json.loads((root / tag / (key + ".json")).read_bytes())
            require(v["q"] == q, "request swapped")
            raw = encode([tag, key, {x: y for x, y in v.items() if x != "q"}])
            require(
                b"/tmp/" not in raw and b"/home/" not in raw and len(raw) < 300000,
                "unpublishable",
            )
            f.write(raw + b"\n")
            return v

        info, rows = calculate(load, parent)
    info["tape"] = sha((out / TAPE).read_bytes())
    info["tables"] = [
        save(out, k, t, compress=k == "matches")
        for k, t in zip(NAMES, rows, strict=True)
    ]
    (out / "evidence.json").write_bytes(encode(info) + b"\n")
    return info["counts"]


def verify(folder=PUBLIC, parent=start.PUBLIC):
    info = json.loads((folder / "evidence.json").read_bytes())
    tables = info.pop("tables")
    require(info.pop("tape") == sha((folder / TAPE).read_bytes()), "changed ledger")
    with lzma.open(folder / TAPE, "rb") as f:

        def load(tag, key, q):
            label, k, v = json.loads(next(f))
            require((tag, key) == (label, k), "wrong room")
            require("q" not in v, "unexpected embedded declaration")
            return v | {"q": q}

        expected, rows = calculate(load, parent)
        require(next(f, None) is None and expected == info, "stale references")
    for k, table, (file, n, s) in zip(NAMES, rows, tables, strict=True):
        require(
            file == k + ".csv" + (".gz" if k == "matches" else "")
            and n == len(table)
            and sha((folder / file).read_bytes()) == s
            and data(folder / file)
            == [
                {k: str(v) if v is not None else "" for k, v in r.items()}
                for r in table
            ],
            "changed table",
        )
    return expected["counts"]


if __name__ == "__main__":
    args = list(map(Path, sys.argv[1:]))
    print(publish(*args) if len(args) >= 2 else verify(*args))
