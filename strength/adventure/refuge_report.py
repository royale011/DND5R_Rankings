"""Compact, paired 2E evidence. Reconstruct eligibility from the same opening before counting."""

import json
import lzma
import sys
from collections import Counter
from pathlib import Path

from . import grid_policy, rejoin
from . import refuge_backup as backup
from . import refuge_check as audit
from . import refuge_continuation as continuation
from . import refuge_flight as flight
from . import refuge_margin as margin
from . import refuge_recheck as late
from . import refuge_relay as relay
from . import refuge_relief as rescue
from . import refuge_resources as resources
from . import refuge_search as search
from . import refuge_slots as slots
from . import refuge_tables as charts
from . import refuge_trial as camp
from . import refuge_weight as weight
from .captive_report import data
from .chain_catalog import require
from .chapter_trials import save
from .live_pilot import ROOT, sha
from .validation import digest, encode, verify_bundle

PUBLIC = ROOT / "docs/work-notes/refuge-20261225"
TAPE = "ward.jsonl.xz"
SOURCES = {
    "refuge": (
        camp,
        camp.driver,
        256,
        "0081136f5a16f9364bcf209b535e6af19349145d95ee2f4dd212f06ad1dadbca",
    ),
    "foresight": (
        camp,
        camp.driver,
        64,
        "0081136f5a16f9364bcf209b535e6af19349145d95ee2f4dd212f06ad1dadbca",
    ),
    "burden": (
        weight,
        weight.driver,
        16,
        "00195ec6b22d73a413b9e9275139b86fe09087059a1e4df45e08587dc25cbdaf",
    ),
    "resources": (
        resources,
        resources.driver,
        88,
        "3c0229c3ba83e0750a87c3548ef0d599294c7fd07e94e6d11395f8dad83b6edc",
    ),
    "handover": (
        backup,
        backup.driver,
        10,
        "4ee64191b8cff2dee6e8089ba91f87310d6992757d108fdce9694129391cee4d",
    ),
    "relief": (
        rescue,
        rescue.driver,
        18,
        "87d9203cfc018980f2366310953b7bcc5f39dc347b3a5fa7aaa7c1b6577e6f0d",
    ),
    "inspect": (
        search,
        search.driver,
        18,
        "c5686d76d9c1cf8838b537b7d8c4c52ad801cec32716f8c3b6d9b156edbc5b0c",
    ),
    "again": (
        late,
        late.driver,
        108,
        "e3c1432e9bc999a1c1dd181727d4054768cf300d15501d48a500765670d307c3",
    ),
    "retreat": (
        flight,
        flight.driver,
        24,
        "ffae0a32e54f658c4c50f1feec4e5f8d51590e8b2f1ef87168ea4f9dc6cb6828",
    ),
    "return-aid": (
        relay,
        relay.driver,
        4,
        "9bcc9e7d77a00c2f4c72a027acfbe80bc9e5abd9ef25401c54e68966e1ffc89d",
    ),
    "margin": (
        margin,
        margin.driver,
        4,
        "634576af11f1161e9c2db36591c81d704c7eea37be0aa6535cd0b55bc0e13447",
    ),
    "continuation": (
        continuation,
        continuation.driver,
        36,
        "ab0ba3ed02ed158d292fede94108c9b86165a3b6dd0fec53d8d931d1bdee1e00",
    ),
    "slots": (
        resources,
        slots.driver,
        12,
        "3c0229c3ba83e0750a87c3548ef0d599294c7fd07e94e6d11395f8dad83b6edc",
    ),
    "weighted": (
        weight,
        slots.weight_driver,
        2,
        "00195ec6b22d73a413b9e9275139b86fe09087059a1e4df45e08587dc25cbdaf",
    ),
}


def fresh_trigger(q):
    return q["refuge"] == "lab" and q["returnGroup"]["kind"] == "link"


def rebuild(directory):
    require(
        not directory.exists()
        and not directory.resolve().is_relative_to(ROOT.resolve()),
        "new external folder",
    )
    directory.mkdir(parents=True)
    done = set()
    for name, (module, drive, n, code) in SOURCES.items():
        if code in done:
            continue
        p = module.build(directory)
        require(p.name == code, "different source: " + name)
        verify_bundle(p, code)
        done.add(code)
        print(name, code)


def run(directory, n):
    inputs = rejoin.frozen()
    initial = list(camp.cases(inputs))
    for name, (module, drive, expected, code) in SOURCES.items():
        b = module.build(directory)
        require(code == b.name, "source changed")
        if name == "refuge":
            jobs = initial
        elif name == "foresight":
            jobs = [q | {"feature": "diviner"} for q in initial if fresh_trigger(q)]
        elif name == "continuation":
            jobs = list(module.cases())
        elif name == "burden":
            jobs = list(module.cases(inputs))
        elif name == "margin":
            jobs = list(module.cases(directory))
        elif name in ("slots", "weighted"):
            jobs = []
            for k in (
                ("burden",)
                if name == "weighted"
                else ("refuge", "foresight", "resources")
            ):
                for f in sorted((directory / k).glob("*.json")):
                    v = json.loads(f.read_bytes())
                    if slots.selected(k, v):
                        jobs.append(v["q"])
        else:
            jobs = list(module.cases(directory, inputs))
        require(len(jobs) == expected, "unexpected cohort " + name)
        rejoin.execute(directory, n, b, drive(), name, jobs)


def metadata():
    paths = [
        Path(m.__file__)
        for m in (
            camp,
            weight,
            resources,
            slots,
            late,
            rescue,
            search,
            flight,
            relay,
            margin,
            continuation,
            backup,
            charts,
            audit,
            grid_policy,
        )
    ]
    paths.extend(sorted(camp.HERE.glob("refuge_*.js.inc")))
    return {
        "schema": "refuge-v1",
        "sources": digest([camp.sources(), rescue.sources(), weight.loadout()]),
        "programs": {
            k: {"name": m.__name__, "version": b, "driver": digest(d()), "count": n}
            for k, (m, d, n, b) in SOURCES.items()
        },
        "files": {p.name: sha(p.read_bytes()) for p in [*paths, Path(__file__)]},
    }


def verify_variant(v, earlier):
    q = v["q"]
    target = next((p for p in earlier["phases"] if p.get("support") is False), None)
    if not target:
        require(
            v["phases"] == earlier["phases"]
            and v["final"] == earlier["final"]
            and v["spells"] == earlier["spells"]
            and v["at"] == earlier["at"]
            and v["halted"] == earlier["halted"]
            and v["passed"] == earlier["passed"],
            "unnecessary change",
        )
        return
    require(
        target["name"] == "g33" and q["higher"] and earlier["actors"][1][2][2] == 0,
        "not a substitution",
    )
    audit.agreement(v, earlier, target["sequence"][0][1]["at"])
    require(
        any(
            t[1:] == ["cleric", "cast-dispel-magic", 4, "slot", "g33"]
            for t in v["spells"]
        )
        and v["rolls"][-1][6]
        and v["passed"]
        and len(v["halted"]) == 2,
        "no paid alternative",
    )


def analyse(load):
    meta = metadata()
    ro = rejoin.frozen()
    batches = {m: {} for m in grid_policy.MODES}
    seen = Counter()
    runs = {k: {} for k in SOURCES}

    def check(name, q):
        k = digest(q)
        v = load(name, k, q)
        src = meta["programs"][name]
        require(
            k not in runs[name]
            and v["q"] == q
            and v["code"] == src["version"]
            and v["driver"] == src["driver"],
            "wrong replay " + name,
        )
        seen[name] += 1
        mid = (name, digest({i: y for i, y in q.items() if i != "lane"}))
        batches[q["lane"]][mid] = v
        runs[name][k] = v
        audit.boundary(v)
        if name == "continuation":
            return v
        audit.patient(v)
        if "message" in q:
            base = roots[q["lane"], q["retry"], "lab"]
            audit.relief(v, base)
        return v

    roots = {}
    for q in camp.cases(ro):
        v = check("refuge", q)
        i = (q["lane"], q["retry"])
        roots[i + (q["refuge"],)] = v
        if q["refuge"] == "lab":
            audit.matched(v, roots[i + ("court",)])
            if fresh_trigger(q):
                alt = check("foresight", q | {"feature": "diviner"})
                audit.agreement(alt, v, 14436)
            if v["stop"] == "await response":
                for message, censure in ((False, False), (True, False), (True, True)):
                    s = q | {"message": message, "censure": censure}
                    witness = check("relief", s)
                    if censure:
                        for delay in (0, 3, 4):
                            check("inspect", s | {"searchAfter": delay})
                    if not message:
                        continue
                    for n in range(9):
                        x = check("again", s | {"repeat": n})
                        audit.agreement(
                            x, witness, 14508 if n else min(x["at"], witness["at"])
                        )
                        if x["stop"] == "retreating guards":
                            for reappear in (False, True):
                                y = check("retreat", x["q"] | {"reappear": reappear})
                                audit.agreement(y, x, x["at"])
                                if y["stop"] == "new engagement" and any(
                                    i["hp"] for i in y["final"]
                                ):
                                    z = check("return-aid", y["q"] | {"relay": True})
                                    audit.agreement(z, y, y["at"])
            elif any(i["kind"] == "fog-open" for i in v["fog"]):
                for variant in resources.OPTIONS:
                    z = check("resources", q | {"variant": variant})
                    audit.resource(z, v)
                    if backup.applies(z):
                        hand = check("handover", z["q"] | {"lateHandoff": True})
                        cutoff = z["phases"][-1]["sequence"][0][1]["at"]
                        audit.agreement(hand, z, cutoff)
                        require(
                            any(
                                t >= cutoff
                                and a == "bind-wounds"
                                and target == "wizard"
                                for t, _, a, _, target, _ in hand["turns"]
                            )
                            and hand["passed"]
                            and hand["halted"] == z["halted"] == ["g31"]
                            and len(hand["effective"]) == 2
                            and len(hand["lastOriginal"]) == 1
                            and hand["lastOriginal"][0]["observed"]
                            in ("stable", "dead")
                            and hand["lastOriginal"][0]["status"]["holds"],
                            "lost handover",
                        )
    for q in weight.cases(ro):
        check("burden", q)
    for q in continuation.cases():
        check("continuation", q)
    for k in ("again", "retreat", "return-aid"):
        for v in runs[k].values():
            if margin.applies(v):
                z = check("margin", v["q"] | {"internal": True})
                gate = next(h for h in v["phases"] if h["name"] == "g33")
                t = gate["sequence"][0][1]["at"]
                audit.agreement(z, v, t)
                require(
                    any(
                        0 <= s[0] - t <= 6
                        and s[1:] == ["cleric", "cast-cure-wounds", 1, "slot", "cleric"]
                        for s in z["spells"]
                    ),
                    "unpaid self care",
                )
    for k in ("refuge", "foresight", "resources", "burden"):
        for v in runs[k].values():
            if slots.selected(k, v):
                z = check("weighted" if k == "burden" else "slots", v["q"])
                verify_variant(z, v)
    require(
        seen == {k: n for k, (_, _, n, _) in SOURCES.items()}, "different sample size"
    )
    meta["rulers"] = grid_policy.choose(batches, audit.route_geometry)
    return meta, charts.tables(runs)


def publish(root, out):
    require(
        not out.exists()
        and not any(t.resolve().is_relative_to(ROOT.resolve()) for t in (root, out)),
        "external paths only",
    )
    for k, (_, driver, n, code) in SOURCES.items():
        verify_bundle(root / "vault" / code, code)
        require((root / (k + ".mjs")).read_text() == driver(), "stale driver")
    out.mkdir(parents=True)
    with lzma.open(out / TAPE, "wb", preset=3) as tape:

        def load(name, k, q):
            value = json.loads((root / name / (k + ".json")).read_bytes())
            line = encode([name, k, {a: b for a, b in value.items() if a != "q"}])
            require(
                len(line) < 524288 and b"/tmp/" not in line and b"/home/" not in line,
                "local record",
            )
            tape.write(line + b"\n")
            return value

        meta, rows = analyse(load)
    meta["tape"] = sha((out / TAPE).read_bytes())
    meta["tables"] = [save(out, k, v, compress=k == "history") for k, v in rows.items()]
    (out / "evidence.json").write_bytes(encode(meta) + b"\n")
    return meta["rulers"]


def verify(path=PUBLIC):
    meta = json.loads((path / "evidence.json").read_bytes())
    require(meta.pop("tape") == sha((path / TAPE).read_bytes()), "altered trace")
    with lzma.open(path / TAPE) as stream:

        def load(name, key, q):
            tag, k, x = json.loads(next(stream))
            require(tag == name and key == k and "q" not in x, "mismatched branch")
            return x | {"q": q}

        actual, rows = analyse(load)
        require(not stream.read(1), "extra branch")
    catalogue = meta.pop("tables")
    require(
        meta == actual
        and {f.name for f in path.iterdir()}
        == {TAPE, "evidence.json", *(name for name, _, _ in catalogue)},
        "stale catalogue",
    )
    for (name, n, h), (k, values) in zip(catalogue, rows.items(), strict=True):
        require(
            name == k + ".csv" + (".gz" if k == "history" else "")
            and n == len(values)
            and sha((path / name).read_bytes()) == h
            and data(path / name)
            == [{i: "" if z is None else str(z) for i, z in r.items()} for r in values],
            "incorrect table " + k,
        )
    return meta["rulers"]


if __name__ == "__main__":
    args = sys.argv[1:]
    if len(args) == 3 and args[0] == "--run":
        run(Path(args[1]), int(args[2]))
    elif len(args) == 2 and args[0] == "--cold":
        rebuild(Path(args[1]))
    elif len(args) == 2:
        print(publish(*map(Path, args)))
    elif not args:
        print(verify())
    elif len(args) == 1:
        print(verify(Path(args[0])))
    else:
        raise ValueError("expected [folder] or [work new-summary]")
