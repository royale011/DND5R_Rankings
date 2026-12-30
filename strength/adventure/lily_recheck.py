"""Run five predeclared cantrip controls on the same observed fifth-level histories."""

import json
import sys
from collections import Counter
from fractions import Fraction as F
from functools import lru_cache
from pathlib import Path

from strength.adventure import benefit_review as ledger
from strength.adventure import lily_awards as old
from strength.adventure import shrine_exit
from strength.adventure.captive_report import data
from strength.adventure.chain_catalog import require
from strength.adventure.chapter_trials import save
from strength.adventure.live_pilot import ROOT, sha
from strength.adventure.validation import digest, encode
from strength.physical_workers import Job, run_jobs

if __package__:
    from . import lily_tricks as choices
else:
    import lily_tricks as choices

HERE = Path(__file__).parent
PUBLIC = ROOT / "docs/work-notes/guidance-20261226"
METHODS = ("asRecorded", "Cleric", "Druid", "Artificer", "allThree")
REF = ("Ref", "")
POLICIES = ("lost", "equal")


def sources():
    shrine_exit.run()
    return {
        "rankEligible": False,
        "rule": choices.rules()[0],
        "before": sha((shrine_exit.PUBLIC / "evidence.json").read_bytes()),
        "code": {
            t.name: sha(t.read_bytes())
            for t in (
                Path(__file__),
                Path(choices.__file__),
                HERE / "lily_tricks.mjs",
                Path(old.observe.__file__),
                Path(old.__file__),
            )
        },
    }


def execute(source, people, run, out, n):
    require(
        1 <= n <= 16
        and not out.exists()
        and all(
            not q.resolve().is_relative_to(ROOT.resolve())
            for q in (source, people, run, out)
        ),
        "fresh external work required",
    )
    require(
        old.roster.signature(run, old.roster.hands.lily_people.load(people))
        == old.roster.audit(),
        "stale party",
    )
    out.mkdir()
    hook = old.observe.instrument(out / "clock")
    contract, _ = choices.menu(source, people)
    (out / "contracts").write_bytes(encode(contract))
    jobs = [
        Job(
            str(i),
            [
                "node",
                str(HERE / "lily_tricks.mjs"),
                str(run),
                str(people / "party.json"),
                str(hook),
                str(out / "contracts"),
                str(out / f"{i}.json"),
                str(i),
                str(n),
            ],
            timeout=2600,
        )
        for i in range(n)
    ]
    for t in run_jobs(jobs, n):
        require(
            not t.error and not t.timed_out and t.exitcode == 0,
            t.key + " " + t.stderr.decode()[-400:],
        )


@lru_cache(None)
def price(i, full):
    return old.value((1 << i) - 1, full)


def count(facts, policy):
    def dot(counts, full):
        require(
            len(counts) == 5 and all(type(x) is int and x >= 0 for x in counts),
            "invalid mask",
        )
        return sum(x * price(i, full)[policy] for i, x in enumerate(counts) if x)

    return dot(facts["safe"], True) + dot(facts["open"], False)


def rebuild(work, rows):
    previous = {
        (x["identity"], x["variant"], int(x["wave"]), x["allocation"]): x
        for x in data(old.PUBLIC / "units.csv.gz")
        if (x["setup"], x["seconds"]) == ("spoken", "300")
    }
    held = {}
    for q in sorted(work.glob("*.json")):
        for z in json.loads(q.read_bytes()):
            who, v, role = z["id"]
            b = z["batch"]
            require(
                rows[z["i"]]["identity"] == who
                and rows[z["i"]]["variant"] == v
                and rows[z["i"]]["role"] == role
                and b in (1, 2)
                and z["n"] == 4576,
                "shifted party",
            )
            for m, c in zip(METHODS, z["result"], strict=True):
                k = who, v, b, m
                require(k not in held, "duplicated cohort")
                total = sum(c["safe"])
                opened = sum(c["open"])
                require(0 <= c["withGuide"] <= total + opened <= 4576, "new access")
                read = Counter(
                    safe=total,
                    open=opened,
                    all=c["safe"][-1],
                    lost=count(c, "lost"),
                    equal=count(c, "equal"),
                    provider=c["withGuide"],
                    dice=c["usedDice"],
                    short=c["short"],
                    tries=c["onCheck"],
                )
                for p in POLICIES:
                    baseline = previous[who, v, b, p]
                    require(
                        baseline["role"] == role
                        and int(baseline["cleared"]) == total
                        and int(baseline["open"]) == opened,
                        "reselected branch",
                    )
                    if m == METHODS[0]:
                        require(
                            int(baseline["knownUnits"]) == read[p],
                            "earlier conditions changed",
                        )
                held[k] = read
    require(len(held) == 570 * 2 * len(METHODS), "missing controls")
    for w in rows:
        ident = w["identity"], w["variant"]
        for m in METHODS:
            held[*ident, 0, m] = held[*ident, 1, m] + held[*ident, 2, m]
    return held


def totals(records, roster):
    raw = []
    controls = []

    def amount(q, p):
        return F(q[p], 9152 * 48)

    for row in roster:
        who, v, role = (row[k] for k in ("identity", "variant", "role"))
        for batch in (0, 1, 2):
            num = 9152 if batch == 0 else 4576
            for m in METHODS:
                text = records[who, v, batch, m]
                base = records[*REF, batch, m]
                pair = dict(
                    identity=who,
                    variant=v,
                    role=role,
                    wave=batch,
                    method=m,
                    n=num,
                    **{
                        k: text[k]
                        for k in (
                            "safe",
                            "open",
                            "all",
                            "provider",
                            "tries",
                            "dice",
                            "short",
                        )
                    },
                    rankEligible=False,
                )
                for policy in POLICIES:
                    a, b = text[policy], base[policy]
                    require(0 <= a <= num * 48 and 0 <= b <= num * 48, "out of bounds")
                    delta = F(a - b, num * 48)
                    share = 3 if policy == "lost" else 9
                    pair[policy + "Known"] = a
                    pair[policy + "Ref"] = b
                    pair[policy + "Net"] = float(delta)
                    pair[policy + "IfSealedLow"] = float(
                        delta - F(share * text["all"], num * 48)
                    )
                    pair[policy + "IfSealedHigh"] = float(
                        delta + F(share * base["all"], num * 48)
                    )
                    if not batch and (who, v) != REF and m != METHODS[0]:
                        vals = [
                            amount(records[k, u, 0, j], policy)
                            for k, u in ((who, v), REF)
                            for j in (METHODS[0], m)
                        ]
                        result = ledger.flow(
                            f"5/tricks/{m}/{policy}",
                            who,
                            v,
                            role,
                            policy,
                            "Ref",
                            vals,
                            lambda q: (q, q),
                        )
                        result["crossed"] = (vals[0] - vals[2]) * (
                            vals[1] - vals[3]
                        ) < 0
                        controls.append(result)
                raw.append(pair)
    history = data(shrine_exit.PUBLIC / "history.csv")
    require(len(history) == 2173, "wrong ledger")
    for scope in sorted({u["scope"] for u in controls}):
        signs = Counter(v["known"] for v in controls if v["scope"] == scope)
        require(sum(signs.values()) == 569, "wrong denominator")
        history.append(dict(scope=scope, n=569, **{k: signs[k] for k in ledger.LABELS}))
    return {"choices": roster, "results": raw, "changes": controls, "history": history}


def publish(source, people, work, out):
    require(
        not out.exists()
        and all(
            not q.resolve().is_relative_to(ROOT.resolve())
            for q in (source, people, work, out)
        ),
        "external run only",
    )
    meta = sources()
    checked, rows = choices.menu(source, people)
    require(encode(checked) == (work / "contracts").read_bytes(), "wrong contract")
    records = rebuild(work, rows)
    tabs = totals(records, rows)
    out.mkdir()
    meta["assignments"] = digest(checked)
    meta["tables"] = [
        save(out, k, v, compress=k in ("results", "changes")) for k, v in tabs.items()
    ]
    (out / "evidence.json").write_bytes(encode(meta))
    print([(k, len(v)) for k, v in tabs.items()])


def verify():
    old_meta = json.loads((PUBLIC / "evidence.json").read_bytes())
    tabs = old_meta.pop("tables")
    assigned = old_meta.pop("assignments")
    require(old_meta == sources() and len(assigned) == 64, "different survey")
    for (name, n, h), (k, m) in zip(
        tabs,
        (
            ("choices.csv", 570),
            ("results.csv.gz", 8550),
            ("changes.csv.gz", 4552),
            ("history.csv", 2181),
        ),
        strict=True,
    ):
        require(
            name == k
            and n == m == len(data(PUBLIC / k))
            and sha((PUBLIC / k).read_bytes()) == h,
            "changed result",
        )


if __name__ == "__main__":
    if len(sys.argv) == 1:
        verify()
    else:
        a, b, c, d, out = map(Path, sys.argv[1:6])
        execute(a, b, c, d, int(sys.argv[6]))
        publish(a, b, d, out)
