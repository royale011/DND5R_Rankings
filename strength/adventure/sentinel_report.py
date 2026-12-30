"""Rebuild 2E from the complete 64-member parent group, with typed continuations."""

import json
import lzma
import sys
from pathlib import Path

from . import (
    conduit_report,
    grid_policy,
    rejoin,
    sentinel_blade,
    sentinel_channel,
    sentinel_check,
    sentinel_follow,
    sentinel_gate,
    sentinel_last,
    sentinel_lead,
    sentinel_prevent,
    sentinel_rules,
    sentinel_space,
    sentinel_survivors,
    sentinel_watchers,
)
from . import vault_report as base
from . import vault_results as stats
from .captive_report import data
from .chain_catalog import require
from .chapter_trials import save
from .live_pilot import ROOT, sha
from .validation import digest, encode, verify_bundle

PUBLIC = ROOT / "docs/work-notes/connection-20261225"
TAPE = "sessions.jsonl.xz"
PROGRAMS = {
    "single": (
        sentinel_lead,
        120,
        "1515148e9a123f00df393e7350c9ab9c88d25a8cd2174a68e01a108ce142f67b",
    ),
    "prevention": (
        sentinel_prevent,
        68,
        "6b6d54d2e9533f326fb6ba2b3dbe14b87bba36678957a7966997ae48cd2344bc",
    ),
    "channel": (sentinel_channel, 128, sentinel_last.LIVE),
    "channel_later": (sentinel_follow, 10, sentinel_blade.PARENT),
    "missile": (
        sentinel_last,
        68,
        "de89ae8c6110400b6be04509335093a70db2e44a4ad434bffbe684ff3a3b9f0d",
    ),
    "missile_link": (
        sentinel_last,
        18,
        "dda408e59333f64d3975dbb071f9c326e62aac5e389f13c53c9c87286f12a718",
    ),
    "responses": (sentinel_rules, 152, sentinel_space.PARENT),
    "watchers": (
        sentinel_watchers,
        64,
        "f801006afedaa2983265ef510b099cd4690cadfac055921dad000c4f1ef09f5f",
    ),
    "contact": (
        sentinel_space,
        28,
        "84a89f5628c7910c996c0bce670ca85cdd25645c065d29adedf8f037b628188a",
    ),
    "sword": (sentinel_blade, 8, sentinel_survivors.PARENT),
    "relay": (
        sentinel_survivors,
        20,
        "f9a3b7c127cff3ee671416691ef349643da6f0e65776a56b4673d3566a8bd7f4",
    ),
}


def edition(tag):
    m, _, _ = PROGRAMS[tag]
    return m.driver(True) if tag == "missile_link" else m.driver()


def cold(folder):
    require(
        not folder.exists() and not folder.resolve().is_relative_to(ROOT.resolve()),
        "fresh external folder",
    )
    folder.mkdir(parents=True)
    for tag, (mod, _, code) in PROGRAMS.items():
        p = mod.build(folder, True) if tag == "missile_link" else mod.build(folder)
        require(p.name == code, tag + " package")
        verify_bundle(p, code)
        print(tag, code[:12], flush=True)


def references():
    files = (
        {Path(m.__file__) for m, _, _ in PROGRAMS.values()}
        | {Path(m.__file__) for m in (sentinel_gate, sentinel_check)}
        | {Path(__file__)}
    )
    files.update(
        Path(__file__).with_name("sentinel_" + k + ".js.inc")
        for k in ("blade", "prevent", "spell")
    )
    return {
        "schema": "connection-v1",
        "rankEligible": False,
        "scoresWritten": False,
        "programs": {
            tag: [code, digest(edition(tag))] for tag, (_, _, code) in PROGRAMS.items()
        },
        "files": {p.name: sha(p.read_bytes()) for p in files},
        "parent": sha((base.PUBLIC / "evidence.json").read_bytes()),
        "kit": digest(sentinel_blade.kit()),
    }


def source(inputs):
    starts, _, _ = conduit_report.source_records(inputs)
    wanted = {digest(q): q for q in sentinel_channel.candidates(inputs)}
    previous = {}
    with lzma.open(base.PUBLIC / base.TAPE) as src:
        for raw in src:
            if not raw.startswith((b'["repeats",', b'["confirm",')):
                continue
            tag, stamp, record = json.loads(raw)
            if stamp in wanted:
                q = wanted.pop(stamp)
                m, h = base.PROGRAMS[tag]
                require(
                    record["code"] == h and record["driver"] == digest(m.driver()),
                    "different parent",
                )
                previous[q["lane"], q["retry"]] = record | {"q": q}
    require(len(previous) == 128 and not wanted, "missing parents")
    return starts, previous


def requests(tag, inputs, runs):
    if tag == "responses":
        return sentinel_rules.cases(inputs, runs["prevention"].__getitem__)
    if tag == "channel_later":
        return (v["q"] for v in runs["channel"].values() if sentinel_follow.pick(v))
    if tag == "missile_link":
        return (
            sentinel_last.follow(v)
            for v in runs["missile"].values()
            if v["stop"] == "var"
        )
    return PROGRAMS[tag][0].cases(inputs)


def numbers(v):
    cost = [s for s in v["spells"] if s[0] >= 14430 and s[4] == "slot"]
    reactions = [x for x in v.get("contest", []) if x["kind"] == "proxy-answer"]
    cast = [x for x in v.get("contest", []) if x["kind"] == "proxy-declare"]
    return {
        "n": 1,
        "full": int(stats.early(v)),
        "passed": int(v["passed"]),
        "gates": len(v["halted"]),
        "pending": int(not stats.early(v)),
        "dead": sum(int(h["dead"]) for h in v["final"]),
        "hp": sum(h["hp"] for h in v["final"]),
        "alerted": int(v["alert"]["book"] >= 2),
        "ward": sum(1 for s in cost if s[2] == "cast-prevent"),
        "darts": sum(1 for s in cost if s[2] == "cast-magic-missile"),
        "answers": len(reactions),
        "stopped": sum(x["interrupted"] for x in reactions),
        "casts": len(cast),
        "paidByMage": sum(1 for s in cost if s[1] == "wizard" and s[3] == 5),
        "paidByPact": sum(1 for s in cost if s[1] == "warlock" and s[3] == 5),
        "spentByCleric": sum(s[3] for s in cost if s[1] == "cleric"),
        "mageLeft": v["actors"][0][2][4],
        "pactLeft": v["actors"][2][2][4],
        "fireballs": sum(
            s[2] == "cast-fireball" and s[3] == 5 and s[0] > 20000 for s in cost
        ),
        "requests": int(v["stop"] == "requested"),
    }


def lookup(tables):
    ix = {}
    for group, rows in tables.items():
        for v in rows.values():
            q = v["q"]
            case = (
                group,
                q["lane"],
                q["retry"],
                q["lesson"],
                q.get("proxy"),
                q.get("finish"),
                q.get("close"),
                q.get("higher"),
            )
            require(case not in ix, "duplicate option")
            ix[case] = v
    return ix


def summaries(tables, previous):
    index = lookup(tables)
    results = []
    panels = []
    gates = []
    events = []
    for m in grid_policy.MODES:
        for number in range(1, 65):

            def case(g, p=None, l=False, f=None, c=None, h=None, m=m, number=number):
                return index.get((g, m, number, l, p, f, c, h))

            old = previous[m, number]

            def add(panel, name, v, m=m, number=number):
                require(v is not None, "missing " + name)
                results.append(
                    dict(
                        mode=m,
                        panel=panel,
                        plan=name,
                        retry=number,
                        stop=v["stop"] or "done",
                        at=v["at"],
                        **numbers(v),
                    )
                )

            def response(plan, case=case):
                return case("channel_later", plan) or case("channel", plan)

            if old["stop"] == "var":
                for p in ("guard", "observe"):
                    add("live", p, response(p))
                add("live", "expend", case("responses", "expend"))
                add("live", "share", case("watchers", "expend"))
                for p in ("guard", "observe"):
                    # Identify the continuation from actual available people, not the better roll.
                    add("crew", p, case("relay", p, c=False, h=True) or response(p))
                    add(
                        "crew",
                        p + "-base",
                        case("relay", p, c=False, h=False) or response(p),
                    )
                add("hazard", "all", case("watchers", "expend"))
                add(
                    "hazard",
                    "first",
                    case("single", "expend") or case("watchers", "expend"),
                )
                add("hazard", "six", case("single", "high"))
                if case("contact", "one"):
                    add("multiple", "guard", response("guard"))
                    add("multiple", "one", case("contact", "one"))
                    add("multiple", "first", case("single", "guard"))
            if case("prevention") is not None:
                v = case("prevention")
                early = case("prevention", l=True)
                add("information", "advised", early)
                add(
                    "information", "survival", case("responses", "guard", True) or early
                )
                for p in ("guard", "observe"):
                    add("information", p, response(p) if v["stop"] == "var" else v)
                for f in ("combined", "separate"):
                    original = case("missile", f=f)
                    add(
                        "information",
                        f,
                        case("missile_link", "guard", f=f)
                        if original["stop"] == "var"
                        else original,
                    )
                if v["stop"] == "var":
                    add("rules", "guard", response("guard"))
                    for p in ("once", "remote", "resist", "book", "expend"):
                        add("rules", p, case("responses", p))
                    add("rules", "share", case("watchers", "expend"))
            for p in ("guard", "observe"):
                for c in (False, True):
                    for h in (False, True):
                        row = case("relay", p, c=c, h=h)
                        if row is None:
                            continue
                        initial = row["phases"][-1]["attempts"][0][1]
                        success, drop, regroup, count = sentinel_gate.before_help(
                            initial, 0, 10 if h else 0
                        )
                        gates.append(
                            {
                                "mode": m,
                                "choice": p,
                                "retry": number,
                                "close": int(c),
                                "upcast": int(h),
                                "startHp": initial,
                                "success": str(success),
                                "down": str(drop),
                                "reconsider": str(regroup),
                                "mean": str(count),
                                "done": int(stats.early(row)),
                                "route": int(row["passed"]),
                                "rogue": row["actors"][-1][1],
                            }
                        )
        for panel in ("information", "rules", "live", "multiple", "hazard", "crew"):
            choices = {
                x["plan"] for x in results if x["mode"] == m and x["panel"] == panel
            }
            groups = {}
            for option in sorted(choices):
                rows = [
                    x
                    for x in results
                    if x["mode"] == m and x["panel"] == panel and x["plan"] == option
                ]
                groups[option] = tuple(x["retry"] for x in rows)
                fields = numbers(previous[m, 1])
                panels.append(
                    dict(
                        mode=m,
                        panel=panel,
                        plan=option,
                        **{k: sum(x[k] for x in rows) for k in fields},
                    )
                )
            require(
                len(set(groups.values())) == 1
                and len(rows)
                == {
                    "information": 17,
                    "rules": 8,
                    "live": 32,
                    "multiple": 14,
                    "hazard": 32,
                    "crew": 32,
                }[panel],
                "unpaired comparison",
            )
    for group, rows in tables.items():
        for v in rows.values():
            q = v["q"]
            events.append(
                dict(
                    group=group,
                    mode=q["lane"],
                    retry=q["retry"],
                    informed=int(q["lesson"]),
                    proxy=q.get("proxy", ""),
                    volley=q.get("finish", ""),
                    close=q.get("close", ""),
                    higher=q.get("higher", ""),
                    at=v["at"],
                    stop=v["stop"] or "done",
                    **numbers(v),
                )
            )
    return {"cases": events, "comparisons": results, "summary": panels, "gates": gates}


def calculate(load):
    meta = references()
    inputs = rejoin.frozen()
    starts, previous = source(inputs)
    pairs = {mode: {} for mode in grid_policy.MODES}
    recordings = {}
    for group, (unit, n, code) in PROGRAMS.items():
        records = recordings[group] = {}
        for q in requests(group, inputs, recordings):
            stamp = digest(q)
            v = load(group, stamp, q)
            require(
                v["q"] == q
                and [v["code"], v["driver"]] == meta["programs"][group]
                and stamp not in records,
                "unbound treatment",
            )
            records[stamp] = v
            m = q["lane"]
            key = (
                group
                + "/"
                + digest({k: value for k, value in q.items() if k != "lane"})
            )
            require(key not in pairs[m], "duplicate opening")
            pairs[m][key] = v
            orig = previous[m, q["retry"]]
            if group == "prevention" and not q["lesson"]:
                base.compare_visit(v, orig)
            if group == "prevention" and q["lesson"] or "finish" in q:
                sentinel_check.prefix(v, orig, 14430)
            elif q["lesson"]:
                control = recordings["prevention"][digest(orig["q"] | {"lesson": True})]
                sentinel_check.prefix(v, control, 14436)
            else:
                sentinel_check.prefix(v, orig, 14436)
            if group == "missile_link":
                control = recordings["missile"][
                    digest(orig["q"] | {"lesson": False, "finish": q["finish"]})
                ]
                sentinel_check.prefix(v, control, 14436)
            if group == "channel_later":
                control = recordings["channel"][stamp]
                sentinel_check.prefix(v, control, control["at"])
            sentinel_check.verify(v, starts[m], group == "single")
        require(len(records) == n, group + " is incomplete")
    meta["distance"] = grid_policy.choose(pairs, sentinel_check.geometry)
    return meta, summaries(recordings, previous)


def publish(root, folder):
    require(
        not folder.exists()
        and all(not p.resolve().is_relative_to(ROOT.resolve()) for p in (root, folder)),
        "fresh external folders required",
    )
    for group, (_, n, code) in PROGRAMS.items():
        verify_bundle(root / "vault" / code, code)
        require(
            (root / (group + ".mjs")).read_text() == edition(group), "changed driver"
        )
    verify_bundle(root / "vault" / base.NATIVE, base.NATIVE)
    folder.mkdir(parents=True)
    with lzma.open(folder / TAPE, "wb", preset=3) as stream:

        def load(group, key, q):
            v = json.loads((root / group / (key + ".json")).read_bytes())
            raw = encode([group, key, {k: z for k, z in v.items() if k != "q"}])
            require(
                len(raw) < 524288 and b"/home/" not in raw and b"/tmp/" not in raw,
                "private paths",
            )
            stream.write(raw + b"\n")
            return v

        meta, results = calculate(load)
    meta["tape"] = sha((folder / TAPE).read_bytes())
    meta["tables"] = [save(folder, k, values) for k, values in results.items()]
    (folder / "evidence.json").write_bytes(encode(meta) + b"\n")
    return meta["distance"]


def verify(folder=PUBLIC):
    info = json.loads((folder / "evidence.json").read_bytes())
    checks = info.pop("tables")
    require(info.pop("tape") == sha((folder / TAPE).read_bytes()), "broken replay")
    with lzma.open(folder / TAPE) as src:

        def load(group, key, q):
            tag, stamp, v = json.loads(next(src))
            require((tag, stamp) == (group, key) and "q" not in v, "changed input")
            return v | {"q": q}

        expect, tables = calculate(load)
        require(info == expect and next(src, None) is None, "stale contact study")
    require(
        {x.name for x in folder.iterdir()}
        == {TAPE, "evidence.json", *(k + ".csv" for k in tables)},
        "unexpected files",
    )
    for (k, values), (name, n, h) in zip(tables.items(), checks, strict=True):
        require(
            name == k + ".csv"
            and len(values) == n
            and sha((folder / name).read_bytes()) == h
            and data(folder / name)
            == [{k: str(v) for k, v in r.items()} for r in values],
            "changed " + k,
        )
    return expect["distance"]


if __name__ == "__main__":
    args = sys.argv[1:]
    require(len(args) <= 2, "expected [folder] or [input new-folder]")
    if len(args) == 2 and args[0] == "--cold":
        cold(Path(args[1]))
    elif len(args) == 2:
        print(publish(*map(Path, args)))
    else:
        print(verify(*map(Path, args)))
