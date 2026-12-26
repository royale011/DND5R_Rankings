"""Follow actual delivery after a failed gate check. Keep exact local probabilities local."""

import json
import lzma
import sys
from collections import Counter
from fractions import Fraction
from pathlib import Path

from . import legion_branches as branch
from . import legion_checks as audit
from . import legion_gate as gate
from . import legion_results as initial
from . import legion_wait as wait
from . import roving
from .captive_report import data
from .chain_catalog import require
from .chapter_trials import save
from .handoff_audit import draw
from .live_pilot import ROOT, sha
from .validation import digest, encode, verify_bundle

HERE = Path(__file__).parent
PUBLIC = ROOT / "docs/work-notes/recheck-20261224"
NAMES = ("windows", "outcomes", "totals", "mass")
TAPE = "gate.jsonl.xz"
PROGRAMS = {
    "reconsider": (branch.PARENT, gate.driver),
    "force": (
        "8f7c6a05169f41bcb7b695bc175c8d0fbf78e58c946874423db85271b079b134",
        branch.driver,
    ),
}
PROGRAMS.update(
    together=(branch.PARENT, lambda: wait.driver(False)),
    joint=(PROGRAMS["force"][0], lambda: wait.driver(True)),
)
FILES = ("wait.py", "gate.py", "gate.js.inc", "branches.py", "handover.py")


def validate(before, v):
    q = v["q"]
    choice = q["recovery"]
    outcome = q.get("forceCase", 0)
    require(
        choice in gate.MODES
        and not v["rankEligible"]
        and not v["problem"]
        and v["start"]["actors"] == before["start"]["actors"]
        and v["start"]["at"] == before["start"]["at"],
        "different party",
    )
    start = v["start"]["at"]
    for name in ("spells", "shots", "salvos", "activity", "line"):
        require(
            [x for x in before[name] if x[0] < start]
            == [x for x in v[name] if x[0] < start],
            "changed earlier intervention",
        )
    first = roving.first(v)
    require(
        first
        and v["boundary"][0]["at"] == first[0]
        and v["boundary"][0]["covering"] == before["boundary"][0]["covering"]
        and v["alert"]["book"] == 0,
        "re-evaluate encounter roll",
    )
    audit.column(v, first[0])
    audit.magic(v, first[0])
    if choice != "relay":
        audit.original.response(v)
    else:
        timed = q.get("pace") == "together"
        hand = v["phases"][0]["audit"]
        require(
            hand["exit"]["at"] + 6 * timed == first[0]
            and (not timed or hand["regroup"] == hand["exit"]["at"]),
            "bad delay",
        )
        expected = [
            (first[0] + 6 * int(i == 3 or (not timed and i > 0)), g)
            for i, g in enumerate(audit.original.RETURNERS)
        ]
        require(
            [
                (a, g)
                for a, g, op, ch, _ in v["actions"]
                if op == "cross-black" and ch == "movement"
            ]
            == expected,
            "unpaid team crossing",
        )
        require(
            [
                (a, g)
                for a, g, op, ch, _, where, _, _ in v["receipts"]
                if op == "cross-black" and where == "g31"
            ]
            == expected,
            "gate movement",
        )
        debits = [
            (a, g, ch) for a, g, op, ch, _ in v["actions"] if ch in ("main", "bonus")
        ]
        require(
            len(debits) == len(set(debits))
            and all(
                a > first[0] or op != "2e-dodge" or v["boundary"][0]["called"]
                for a, g, op, ch, _ in v["actions"]
            ),
            "free action",
        )
        require(
            len(v["blasts"])
            == sum(r[2] == "cast-fireball" and r[5] == "line33" for r in v["spells"])
            and all(
                x["range"] == 25
                and all(d > 20 for _, d in x["friendly"])
                and [x["at"], "wizard", "cast-fireball", x["rank"], "slot", "line33"]
                in v["spells"]
                for x in v["blasts"]
            ),
            "illegal fireball",
        )
    require(v["passed"] == bool(v["proof"]), "no receipt")
    if v["passed"]:
        require(
            v["reusable"]
            and v["key"]["holder"] == v["proof"]["custodian"] == "follow-lead"
            and v["proof"]["key"] == "rebel-key"
            and {
                x[1]
                for x in v["receipts"]
                if x[2] == "cross-black"
                and x[5] == "g33"
                and x[1].startswith("follow-")
                and x[0] <= v["proof"]["at"]
            }
            == {"follow-lead", "follow-partner"},
            "incomplete pass",
        )
    checks = Counter()
    marks = [x for x in v["receipts"] if x[2] == "disrupt"]
    tag = 0
    down = 0
    for event, roll in zip(marks, v["rolls"], strict=True):
        at, person, g, mod, floor, faces, adv, total = roll
        checks[g] += 1
        charged = [
            x
            for x in v["receipts"]
            if x[2] == "cast-dispel-magic" and x[5] == g and 0 <= at - x[0] <= 60
        ]
        require(
            adv == bool(charged)
            and all(x[7] == 3 or choice == "higher" for x in charged),
            "unsupported advantage",
        )
        test = g == "g31" and checks[g] == 2 and v["phases"][0].get("audit")
        actor = "warlock" if test and choice == "relay" else "wizard"
        key = ["vault/transfer/v1", q["seed"], q["level"], g, checks[g], "arcana"]
        expected = (
            [1, 1]
            if test and outcome
            else [draw([*key, i], "little") for i in range(1 + int(adv))]
        )
        require(
            event[:4] == [at, person, "disrupt", "main"]
            and event[5] == g
            and person == actor
            and mod == (4 if actor == "warlock" else 9)
            and floor == 1
            and faces == expected
            and max(faces) + mod == total,
            "wrong local roll",
        )
        if test:
            tag += 1
            ready = test["ready"]
            require(
                adv
                and test["loss"] > 0
                and test["choice"] == choice
                and test["taken"]
                and all(ready[k] for k in ("alive", "holds", "how", "why", "rim"))
                and ready["location"] == "g31-rim"
                and ready["at"] <= at
                and test["confirmed"] == (total >= 15)
                and test["exit"]["holds"]
                and test["exit"]["alive"],
                "unsupported retry",
            )
            if actor == "warlock":
                paid = v["receipts"]
                (sent,) = [
                    x[0]
                    for x in paid
                    if x[1:3] == ["wizard", "report"] and x[5] == "warlock"
                ]
                (given,) = [
                    x[0]
                    for x in paid
                    if x[1:3] == ["wizard", "give"]
                    and x[5:7] == ["warlock", "rebel-key"]
                ]
                (back,) = [
                    x[0]
                    for x in paid
                    if x[1:3] == ["warlock", "give"]
                    and x[5:7] == ["wizard", "rebel-key"]
                ]
                require(
                    test["at"] + 6 <= sent <= given <= at < back <= first[0]
                    and "need-disruption" in v["knowledge"]["warlock"],
                    "unpaid relay",
                )
            else:
                require(
                    test["before"] > test["loss"]
                    and (
                        test["start"] > test["loss"]
                        or test.get("treated")
                        and any(
                            r[2] == "cast-healing-word"
                            and r[5] == person
                            and test["at"] <= r[0] <= at
                            for r in v["receipts"]
                        )
                    ),
                    "unsafe restart",
                )
            if outcome:
                (recoil,) = [
                    z for z in v["reaction"] if z["at"] == at and z["id"] == person
                ]
                require(
                    2 <= outcome <= 12
                    and recoil["amount"] == outcome
                    and recoil["after"]["hp"]
                    == max(0, recoil["before"]["hp"] - outcome),
                    "wrong force",
                )
                down = int(not recoil["after"]["hp"])
                if down:
                    require(
                        any(
                            z[1] == person
                            and z[2] == "take"
                            and z[6] == "rebel-key"
                            and at <= z[0] < first[0]
                            for z in v["receipts"]
                        )
                        and any(
                            z[2] == "cast-healing-word"
                            and z[5] == person
                            and at <= z[0] < first[0]
                            for z in v["receipts"]
                        ),
                        "lost key",
                    )
    require(
        tag == int(choice in ("relay", "retry") or bool(v["phases"][0].get("audit")))
        and {z[2] for z in v["rolls"] if z[-1] >= 15} == set(v["halted"]),
        "gate result",
    )
    return down


def state(v):
    start = v["start"]["at"]
    charges = [r[3] for r in v["spells"] if r[0] >= start and r[4] == "slot"]
    return {
        "complete": int(initial.old.full(v)),
        "g31": int("g31" in v["halted"]),
        "g33": int("g33" in v["halted"]),
        "passed": int(v["passed"]),
        "slots": len(charges),
        "ranks": sum(charges),
        "lateDispel": sum(
            r[2] == "cast-dispel-magic" and r[3] > 3 and r[0] >= start
            for r in v["spells"]
        ),
        "dead": sum(x["dead"] for x in v["final"]),
        "down": sum(not x["dead"] and not x["hp"] for x in v["final"]),
        "elapsed": v["at"] - start,
    }


def calculate(load, folder):
    initial.verify(folder)
    codes = {k: [h, digest(f())] for k, (h, f) in PROGRAMS.items()}
    info = {
        "schema": "gate-rescue-v1",
        "rankEligible": False,
        "scoresWritten": False,
        "prior": sha((folder / "evidence.json").read_bytes()),
        "programs": codes,
        "sources": {f: sha((HERE / ("legion_" + f)).read_bytes()) for f in FILES},
    }
    changed = []
    details = []
    mass = []
    counts = Counter()
    stats = {}

    def get(label, q, earlier):
        v = load(label, digest(q), q)
        require(
            v["q"] == q and [v["code"], v["driver"]] == codes[label],
            "wrong recovery run",
        )
        counts[label] += 1
        return v, validate(earlier, v)

    for (mode, level, seed), q, item in gate.conditions(folder):
        before = item["v"]
        key = {"garrison": mode, "level": level, "seed": seed}
        options = {"prior": before}
        branches = list(gate.variants(item))
        if "relay" in branches:
            branches.append("together")
        for variant in branches:
            together = variant == "together"
            base = q | (
                {"recovery": "relay", "pace": "together"}
                if together
                else {"recovery": variant}
            )
            v, dropped = get("together" if together else "reconsider", base, before)
            options[variant] = v
            changed.append(
                key
                | dict(
                    action=variant,
                    stamp=digest(base),
                    before=state(before)["complete"],
                    **state(v),
                )
            )
            if variant == "higher":
                continue
            require(
                v["rolls"][1][-1] >= 15 and dropped == 0,
                "missing success representative",
            )
            totals = Counter()
            for amount, n in sorted(branch.mass(base["recovery"]).items()):
                case = base | {"forceCase": amount} if amount else base
                new, down = (
                    get("joint" if together else "force", case, before)
                    if amount
                    else (v, dropped)
                )
                require(
                    new["phases"][0]["audit"]["ready"]
                    == v["phases"][0]["audit"]["ready"]
                    and new["receipts"][
                        : new["receipts"].index(
                            [x for x in new["receipts"] if x[2] == "disrupt"][1]
                        )
                        + 1
                    ]
                    == v["receipts"][
                        : v["receipts"].index(
                            [x for x in v["receipts"] if x[2] == "disrupt"][1]
                        )
                        + 1
                    ],
                    "reaction known before acting",
                )
                record = state(new) | {"newDrop": down}
                details.append(
                    key
                    | dict(
                        action=variant,
                        loss=amount,
                        ways=n,
                        stamp=digest(case),
                        **record,
                    )
                )
                totals.update({k: m * n for k, m in record.items()})
            mass.append(
                key
                | dict(
                    action=variant,
                    **{k: str(Fraction(m, 14400)) for k, m in totals.items()},
                )
            )
        for name in ("prior", *gate.MODES, "together"):
            # No intervention when this policy has no trigger.
            v = options.get(name, options["prior"])
            rec = stats.setdefault((mode, name), Counter())
            rec["returns"] += 1
            rec.update(state(v))
    require(
        counts == {"reconsider": 50, "force": 132, "together": 6, "joint": 66}
        and len(stats) == 10
        and all(z["returns"] == 71 for z in stats.values()),
        "wrong sensitivity group",
    )
    info["counts"] = dict(counts)
    return info, [
        changed,
        details,
        [dict(garrison=m, choice=g, **v) for (m, g), v in sorted(stats.items())],
        mass,
    ]


def publish(root, out, parent=initial.PUBLIC):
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
        save(out, k, t, compress=k == "outcomes")
        for k, t in zip(NAMES, rows, strict=True)
    ]
    (out / "evidence.json").write_bytes(encode(info) + b"\n")
    return info["counts"]


def verify(folder=PUBLIC, parent=initial.PUBLIC):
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
            file == k + ".csv" + (".gz" if k == "outcomes" else "")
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
