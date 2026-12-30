"""A continuous rescue is a property of a route. Report its actual costs and remaining bounds."""

import json
import lzma
import sys
from fractions import Fraction as F
from functools import lru_cache
from pathlib import Path

from strength.adventure import refuge_check
from strength.adventure.captive_report import data
from strength.adventure.chain_catalog import require
from strength.adventure.chapter_trials import save
from strength.adventure.live_pilot import ROOT, sha
from strength.adventure.validation import digest, encode

if __package__:
    from . import bedside_after as run
else:
    import bedside_after as run

day = run.day
base = day.base
PUBLIC = ROOT / "docs/work-notes/bedside-after-20261226"
CODE = "282677d391eb97589d19f8ca5287d8cb341513da1504a2e8b572226c5ba5ff47"
TAPE = "follow.jsonl.xz"


@lru_cache(None)
def natural(success, fail):
    """No new hits, allies, modifiers or interventions. Return wake, stabilization and death."""
    require(
        type(success) is int
        and type(fail) is int
        and 0 <= success < 3
        and 0 <= fail < 3,
        "invalid open save",
    )
    totals = [F(1, 20), F(), F()]
    for good, bad, faces in ((1, 0, 10), (0, 1, 8), (0, 2, 1)):
        if success + good >= 3:
            totals[1] += F(faces, 20)
        elif fail + bad >= 3:
            totals[2] += F(faces, 20)
        else:
            for j, part in enumerate(natural(success + good, fail + bad)):
                totals[j] += F(faces, 20) * part
    require(sum(totals) == 1, "bad probability")
    return tuple(totals)


def verify_saves(old, v):
    require(
        old["turns"] == v["turns"]
        and not v["halted"]
        and not v["passed"]
        and old["branch"] == v["branch"][: len(old["branch"])]
        and v["at"] >= old["at"]
        and old["care"] == v["care"][: len(old["care"])],
        "changed path on a death save",
    )
    actor = old["final"][1]
    # An earlier confirmed death should remain unchanged. An unresolved
    # patient receives actual rolls, not the probability-weighted best result.
    current = {k: actor[k] for k in ("dead", "hp", "stable", "successes", "failures")}
    tick = old["at"]
    dice = 0
    for event in v["care"][len(old["care"]) :]:
        if event.get("actor") != "cleric":
            continue
        require(
            event["kind"] == "approach-save"
            and 0 <= event["at"] - tick <= 6
            and all(current[k] == event["before"][k] for k in current)
            and not current["dead"]
            and not current["stable"]
            and not current["hp"],
            "missing turn",
        )
        after = event["after"]
        delta = (
            after["successes"] - current["successes"],
            after["failures"] - current["failures"],
        )
        require(
            delta in ((1, 0), (0, 1), (0, 2))
            and after["dead"] == (after["failures"] >= 3),
            "wrong save",
        )
        current = {k: after[k] for k in current}
        tick = event["at"]
        dice += 1
    require(
        all(x == v["final"][1][k] for k, x in current.items())
        and (actor["dead"] or dice > 0)
        and current["dead"],
        "unexpected recovery requires continuation",
    )
    return dice


def examine(q, old, v):
    require(
        v["q"] == q
        and v["code"] == CODE
        and v["driver"] == digest(run.driver())
        and v["rankEligible"] is False,
        "unknown program",
    )
    refuge_check.gates(v)
    early = q["strategy"] == "advance"
    point = "before" if early else "gate"
    cost = 0
    dice = 0
    if not early and old["stop"] in ("healer down", "bedside unresolved"):
        point = "saves"
        dice = verify_saves(old, v)
    else:
        refuge_check.patient(v)
        if early:
            # Verify the initial room, the first turn and physical entry. A new
            # code edition can differ only after the paid turn in the laboratory.
            require(
                {k: t for k, t in q.items() if k != "strategy"} == old["q"],
                "different start",
            )
            day.continue_route(old, v)
            spent = refuge_check.stage(v, "before return")
            earlier = refuge_check.stage(old, "first cleric response")
            cost = 4
            require(
                spent["at"] > earlier["at"]
                and earlier["actors"][1][1] * 2 < 66
                and spent["actors"][1][1] > earlier["actors"][1][1]
                and spent["actors"][1][2][3] + 1 == earlier["actors"][1][2][3]
                and [spent["at"], "cleric", "cast-cure-wounds", 4, "slot", "cleric"]
                in v["spells"],
                "lost early slot",
            )
        else:
            require(run.refuge_margin.applies(old), "wrong threshold")
            pos = next(
                i
                for i, t in enumerate(old["turns"])
                if t[2:5] == ["cast-dispel-magic", "main", "g33"]
            )
            at = old["turns"][pos][0]
            require(
                old["turns"][:pos] == v["turns"][:pos]
                and v["turns"][pos]
                == [at, "cleric", "cast-cure-wounds", "main", "cleric", 1]
                and v["turns"][pos + 1]
                == [at + 6, "cleric", "cast-dispel-magic", "main", "g33", 3]
                and v["phases"][-1]["attempts"][0][1]
                > old["phases"][-1]["attempts"][0][1]
                and v["proof"]["custodian"] == "follow-lead"
                and v["proof"]["at"] == v["at"],
                "unpaid gate recovery",
            )
            cost = 1
        require(
            not v["stop"]
            and v["passed"]
            and set(v["halted"]) == {"g31", "g33"}
            and v["final"][3]["hp"] > 0,
            "unearned completion",
        )
    return {
        "grid": q["lane"],
        "retry": q["retry"],
        "delay": q["searchAfter"],
        "guard": q["bed"],
        "aid": q["aid"],
        "node": point,
        "newCost": cost,
        "before": old["at"],
        "end": v["at"],
        "oldDeath": int(old["final"][1]["dead"]),
        "death": int(v["final"][1]["dead"]),
        "rolls": dice,
        "cleric": v["actors"][1][1],
        "rogue": v["actors"][3][1],
        "score": 45 * len(v["halted"]) + 10 * int(v["passed"]),
        "rankEligible": False,
    }


def outcomes(folder, contacts, missions):
    rows = []
    with lzma.open(folder / TAPE) as tape:
        for q, old in run.paths(contacts, missions):
            z = json.loads(next(tape))
            rows.append(examine(q, old, z))
        require(not tape.read(1), "extra follow-up")
    # Keep unaffected branches in the denominator. Never take the better
    # result post hoc. Both plans use the same stand-by and gate procedures.
    source = data(missions / "delivery.csv")
    key = ("grid", "retry", "delay", "guard", "aid")
    changed = {(tuple(str(t[n]) for n in key), t["node"]): t for t in rows}
    require(len(changed) == len(rows), "duplicate")
    panel = []
    for row in source:
        loc = tuple(row[n] for n in key)
        gate = changed.pop((loc, "gate"), None)
        final = changed.pop((loc, "saves"), None)
        earlier = changed.pop((loc, "before"), None)
        for policy in ("ordinary", "advance"):
            extra = earlier if policy == "advance" and earlier else gate or final
            score = extra["score"] if extra else int(row["verified"])
            death = extra["death"] if extra else int(row["clericDead"])
            panel.append(
                {n: row[n] for n in key}
                | {
                    "policy": policy,
                    "change": extra["node"] if extra else "none",
                    "paid": extra["newCost"] if extra else 0,
                    "confirmed": score,
                    "clericDead": death,
                    "pending": int(score < 100),
                    "rankEligible": False,
                }
            )
    require(not changed and len(panel) == 216, "incomplete comparison")
    return {"remedies": rows, "pair": panel}


def meta(folder, contacts, missions):
    return {
        "rankEligible": False,
        "driver": digest(run.driver()),
        "code": CODE,
        "trace": sha((folder / TAPE).read_bytes()),
        "earlier": [
            sha((d / "evidence.json").read_bytes()) for d in (contacts, missions)
        ],
        "software": [
            sha(Path(m).read_bytes())
            for m in (__file__, run.__file__, run.refuge_margin.__file__)
        ],
    }


def publish(raw, contacts, missions, out):
    day.verify(missions, contacts)
    d = run.edition(raw)
    require(
        d.name == CODE
        and not out.exists()
        and not out.resolve().is_relative_to(ROOT.resolve()),
        "version",
    )
    out.mkdir()
    with lzma.open(out / TAPE, "wb", preset=4) as stream:
        for q, _ in run.paths(contacts, missions):
            stream.write(
                encode(
                    json.loads(
                        (raw / run.label(d) / (digest(q) + ".json")).read_bytes()
                    )
                )
                + b"\n"
            )
    items = outcomes(out, contacts, missions)
    (out / "evidence.json").write_bytes(
        encode(
            meta(out, contacts, missions)
            | {"tables": [save(out, k, rows) for k, rows in items.items()]}
        )
        + b"\n"
    )


def verify(folder=PUBLIC, contacts=base.PUBLIC, missions=day.PUBLIC):
    manifest = json.loads((folder / "evidence.json").read_bytes())
    indices = manifest.pop("tables")
    require(manifest == meta(folder, contacts, missions), "changed record")
    for (k, rows), (name, n, pin) in zip(
        outcomes(folder, contacts, missions).items(), indices, strict=True
    ):
        require(
            name == k + ".csv"
            and len(rows) == n
            and sha((folder / name).read_bytes()) == pin
            and data(folder / name)
            == [{key: str(v) for key, v in t.items()} for t in rows],
            "different follow-up",
        )
    return sum(q[1] for q in indices)


if __name__ == "__main__":
    args = list(map(Path, sys.argv[1:]))
    if len(args) == 4:
        publish(*args)
    else:
        print(verify(*args))
