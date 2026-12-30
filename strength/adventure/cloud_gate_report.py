"""Validate the g33 successor controls separately from the frozen 2E cohort."""

import json
import lzma
import sys
from fractions import Fraction
from pathlib import Path

from . import cloud_brief as brief
from . import cloud_check as audit
from . import cloud_passage as passage
from . import cloud_report as report
from . import cloud_success as success
from . import grid_policy, rejoin, roving, sentinel_gate
from .captive_report import data
from .chain_catalog import read, require
from .chapter_trials import save
from .live_pilot import ROOT, sha
from .validation import digest, encode, verify_bundle

PUBLIC = ROOT / "docs/work-notes/cloud-gates-20261225"
TAPE = "gates.jsonl.xz"
SOURCES = {
    "brief": (brief, passage.PARENT, 24),
    "passage": (passage, success.PARENT, 48),
    "success": (
        success,
        "18825516671d9b388d69fa5991c703b223227822b0cd55e7f711235107faa8b0",
        24,
    ),
}


def source():
    root = "/adventureData/0/data/1/entries/5/entries/4/entries/4/entries/"
    return {
        i: digest(read(roving.BOOK, root + i))
        for i in ("3/entries/4", "3/entries/6", "4/entries/0")
    }


def selected():
    # Load only the recorded conditional openings, with the same fixed arm and ruler.
    inputs = rejoin.frozen()
    candidates = {}
    for q in report.trial.cases(inputs):
        if q["origin"] == "middle" and q["feature"] != "plain":
            for fresh in (False, True):
                s = q | {"fresh": fresh, "fireOnly": False, "last": True}
                candidates[digest(s)] = s
    tape = report.PUBLIC / report.TAPE
    require(
        sha(tape.read_bytes())
        == json.loads((report.PUBLIC / "evidence.json").read_bytes())["tape"],
        "lost comparison",
    )
    found = {}
    with lzma.open(tape) as stream:
        for line in stream:
            name, key, v = json.loads(line)
            if (
                name != "features"
                or v["stop"] != "second rim"
                or not any(x["hp"] for x in v["final"])
                or v["key"]["holder"] is not None
            ):
                continue
            require(key not in found and key in candidates, "changed eligibility")
            found[key] = v | {"q": candidates[key]}
    require(len(found) == 12, "different roster")
    return found


def check(v, old):
    q = v["q"]
    remind = q["remind"]
    require(
        v["at"] < 28800
        and not v["problem"]
        and not v["rankEligible"]
        and v["start"] == old["start"],
        "changed court",
    )
    audit.prior.prefix(v, old, 21912)
    audit.prior.inventory(v)
    audit.prior.medical(v)
    audit.casting(v)
    audit.field(v)
    audit.death_check(v)
    options = v["option"]
    notices = options[:-1]
    charge = 0
    require(
        [e["id"] for e in notices] == (["rogue", "warlock"] if remind else []),
        "invented brief",
    )
    for msg in notices:
        charge += msg["after"] - msg["before"]
        require(
            msg["when"] == "brief"
            and msg["from"] == "wizard"
            and msg["after"] - msg["before"] == 6
            and msg["known"]["how"]
            and msg["known"]["why"]
            and msg["known"]["location"] == "g31-rim"
            and any(
                z[:4] == [msg["after"], "wizard", "report", "exclusive"]
                and z[5] == msg["id"]
                for z in v["receipts"]
            ),
            "no time for briefing",
        )
    handoff = options[-1]
    s = handoff["status"]
    require(
        handoff["when"] == "recover"
        and handoff["observed"] == "dead"
        and handoff["owner"] == "wizard"
        and handoff["id"] == "rogue"
        and s["alive"]
        and s["holds"]
        and s["rim"]
        and s["location"] == "g33-rim"
        and s["why"] == remind
        and any(
            z["kind"] == "attended"
            and z["actor"] == "rogue"
            and z["target"] == "wizard"
            and z["status"] == "dead"
            and z["at"] <= s["at"]
            for z in v["treatment"]
        )
        and any(
            z[0] == s["at"] and z[1:3] == ["rogue", "take"] and z[6] == "rebel-key"
            for z in v["receipts"]
        ),
        "lost key or invented facts",
    )
    require(
        v["rolls"][0] == old["rolls"][0] and v["rolls"][0][2] == "g31",
        "different first gate",
    )
    rolls = v["rolls"][1:]
    attempts = v["phases"][1]["attempts"] if remind else []
    require(
        bool(rolls) == remind
        and len(rolls) == len(attempts)
        and (not remind or s["how"]),
        "illegal attempt",
    )
    start = attempts[0][1] if attempts else 0
    worst = 0
    hp = start
    for i, (
        (t, g, gate, mod, floor, faces, adv, total),
        (elapsed, prior, now, ok),
    ) in enumerate(zip(rolls, attempts, strict=True), start=1):
        expected = sentinel_gate.draw(
            ["vault/transfer/v1", 12, 9, "g33", i, "arcana", 0], "little"
        )
        if q.get("firstArcana"):
            require(i == 1 and expected == 7, "not original opening")
            expected = 13
        require(
            t == elapsed
            and g == "rogue"
            and gate == "g33"
            and s["at"] <= t
            and hp == prior > worst
            and mod == 2
            and floor == 1
            and not adv
            and faces == [expected]
            and total == expected + 2
            and ok == (total >= 15)
            and any(
                z[:4] == [t, "rogue", "disrupt", "main"] and z[5] == gate
                for z in v["receipts"]
            ),
            "unpaid check",
        )
        require(now == prior if ok else 2 <= prior - now <= 12, "wrong failure cost")
        worst = max(worst, prior - now)
        hp = now
    success_now = bool(q.get("firstArcana"))
    require(
        sorted(v["halted"]) == (["g31", "g33"] if success_now else ["g31"]),
        "wrong objective",
    )
    if attempts and not success_now:
        require(hp <= worst, "premature stop")
    require(
        any(
            a[1:3] == ["rogue", "give"] and a[5:7] == ["follow-lead", "rebel-key"]
            for a in v["receipts"]
        ),
        "no delivery",
    )
    control = "overlap"
    if "closeOnDeath" in q:
        closes = q["closeOnDeath"]
        control = "reopen" if closes else "reverse"
        uses = v["transfers"]
        opened = [e for e in v["transition"] if e["kind"] == "portal-opened"]
        shut = [e for e in v["transition"] if e["kind"] == "portal-closed"]
        require(
            len(opened) == 1 + int(closes)
            and len(shut) == int(closes)
            and opened[0]["creator"] == "wizard"
            and (not closes or shut[0]["portal"] == opened[0]["id"]),
            "portal lifetime",
        )
        team = ["follow-lead", "follow-partner"]
        require(
            [t["id"] for t in uses] == (team[::-1] if closes else team)
            and all(
                t["key"] == "rebel-key"
                and t["bearer"] == "follow-lead"
                and t["portal"] == opened[-1]["id"]
                and t["creator"] == opened[-1]["creator"]
                for t in uses
            )
            and [op["apply"] for op in uses]
            == ([None, None] if closes else ["rebel-key", None])
            and all(
                any(
                    r[:4] == [u["at"], u["id"], "cross-black", "movement"]
                    and r[5] == "g33"
                    for r in v["receipts"]
                )
                for u in uses
            )
            and v["passed"]
            and not v["stop"]
            and v["proof"]["portal"] == opened[-1]["id"],
            "missing actual transit",
        )
        require(
            any(
                t["kind"] == "key-applied"
                and t["actor"] == "follow-lead"
                and t["gate"] == ("g33" if closes else "g31")
                for t in v["transition"]
            ),
            "missing field suppression",
        )
    else:
        require(
            v["stop"] == "follow-up opening" and not v["passed"] and not v["proof"],
            "overlap credited",
        )
    return {
        "lane": q["lane"],
        "retry": q["retry"],
        "feature": q["feature"],
        "fresh": int(q["fresh"]),
        "brief": int(remind),
        "seconds": charge,
        "policy": control,
        "forced": int(success_now),
        "checks": len(rolls),
        "start": start,
        "left": hp,
        "transit": int(v["passed"]),
        "gates": len(v["halted"]),
        "time": v["at"],
    }


def analyse(load):
    results = []
    batches = {m: {} for m in grid_policy.MODES}
    entries = selected()
    odds = {}
    counts = {name: 0 for name in SOURCES}
    for key, x in sorted(entries.items()):
        q = x["q"]
        for remind in (False, True):
            for closes in (None, True, False):
                for preset in (
                    (False, True) if remind and closes is not None else (False,)
                ):
                    plan = q | {"remind": remind}
                    if closes is not None:
                        plan["closeOnDeath"] = closes
                    if preset:
                        plan["firstArcana"] = 13
                    name = (
                        "success"
                        if preset
                        else "brief"
                        if closes is None
                        else "passage"
                    )
                    mod, build, _ = SOURCES[name]
                    v = load(name, digest(plan), plan)
                    require(
                        v["q"] == plan
                        and v["driver"] == digest(mod.driver())
                        and v["code"] == build,
                        "wrong bundle",
                    )
                    counts[name] += 1
                    row = check(v, x)
                    results.append(row)
                    batches[q["lane"]][
                        digest({k: y for k, y in plan.items() if k != "lane"})
                    ] = v
                    if row["start"]:
                        n = row["start"]
                        a, b, c, d = sentinel_gate.before_help(n)
                        require(a + b + c == Fraction(1), "missing probability")
                        odds[n] = {
                            "hp": n,
                            "disrupt": str(a),
                            "drop": str(b),
                            "withdraw": str(c),
                            "mean": str(d),
                        }
    require(all(v == SOURCES[k][2] for k, v in counts.items()), "different count")
    info = {
        "rules": source(),
        "distance": grid_policy.choose(batches, audit.geometry),
        "totals": counts,
        "parent": sha((report.PUBLIC / report.TAPE).read_bytes()),
        "scripts": {
            p.name: sha(p.read_bytes())
            for p in [
                Path(__file__),
                *(Path(m.__file__) for m, _, _ in SOURCES.values()),
            ]
        },
    }
    return info, results, [odds[k] for k in sorted(odds)]


def publish(root, out):
    require(
        not out.exists()
        and not any(p.resolve().is_relative_to(ROOT.resolve()) for p in (root, out)),
        "external only",
    )
    for name, (m, b, _) in SOURCES.items():
        verify_bundle(root / "vault" / b, b)
        require((root / (name + ".mjs")).read_text() == m.driver(), "different runner")
    out.mkdir()
    with lzma.open(out / TAPE, "wb", preset=3) as tape:

        def load(name, key, q):
            x = json.loads((root / name / (key + ".json")).read_bytes())
            tape.write(
                encode([name, key, {k: s for k, s in x.items() if k != "q"}]) + b"\n"
            )
            return x

        info, rows, odds = analyse(load)
    info["receipt"] = sha((out / TAPE).read_bytes())
    info["tables"] = [save(out, "handover", rows), save(out, "chance", odds)]
    (out / "evidence.json").write_bytes(encode(info) + b"\n")
    return info["distance"]


def verify(folder=PUBLIC):
    meta = json.loads((folder / "evidence.json").read_bytes())
    require(meta.pop("receipt") == sha((folder / TAPE).read_bytes()), "tape changed")
    with lzma.open(folder / TAPE) as tape:

        def load(tag, key, q):
            name, index, x = json.loads(next(tape))
            require(name == tag and key == index and "q" not in x, "unpaired record")
            return x | {"q": q}

        info, rows, odds = analyse(load)
        require(not tape.read(1), "extra row")
    for (filename, size, h), name, values in zip(
        meta.pop("tables"), ("handover.csv", "chance.csv"), (rows, odds), strict=True
    ):
        require(
            filename == name
            and size == len(values)
            and sha((folder / name).read_bytes()) == h
            and data(folder / name)
            == [{k: str(v) for k, v in x.items()} for x in values],
            "stale " + name,
        )
    require(info == meta, "stale sources")
    return info["distance"]


if __name__ == "__main__":
    args = sys.argv[1:]
    require(len(args) <= 2, "expected work and new folder")
    if len(args) == 2:
        print(publish(*map(Path, args)))
    else:
        print(verify(*map(Path, args)))
