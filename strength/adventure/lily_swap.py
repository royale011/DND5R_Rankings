"""When can the other three react to a different fourth member?
Illustrative first-commitment vs after-commitment comparisons only.
"""

import json
import sys
from collections import Counter, defaultdict
from fractions import Fraction as F
from pathlib import Path

from strength.adventure import lily_teamwork as team
from strength.adventure.captive_report import data
from strength.adventure.chain_catalog import require
from strength.adventure.live_pilot import ROOT, sha
from strength.adventure.validation import digest, encode
from strength.physical_workers import Job, run_jobs

HERE = Path(__file__).parent
PUBLIC = ROOT / "docs/work-notes/lily-swap-20261226"
REF = ("Ref", "")


def selected():
    return [
        i
        for i, x in enumerate(data(team.earlier.original.PUBLIC / "choices.csv"))
        if int(x["add"])
        or x["identity"] == "Ref"
        or x["role"] == "build"
        and int(x["reported"])
    ]


def signals():
    team.verify()
    return {
        "rankEligible": False,
        "pilot": sha((team.PUBLIC / "evidence.json").read_bytes()),
        "code": sha(Path(__file__).read_bytes()),
        "action": sha((HERE / "lily_swap.mjs").read_bytes()),
    }


def execute(people, volume, previous, out, n):
    require(
        1 <= n <= 16
        and not out.exists()
        and all(
            not p.resolve().is_relative_to(ROOT.resolve())
            for p in (people, volume, previous, out)
        ),
        "external records",
    )
    old = team.earlier.original
    reg = old.old.roster
    require(
        reg.signature(volume, reg.hands.lily_people.load(people)) == reg.audit()
        and digest(json.loads((previous / "contracts").read_bytes()))
        == json.loads((old.PUBLIC / "evidence.json").read_bytes())["assignments"],
        "unverified openings",
    )
    out.mkdir()
    hook = old.old.observe.instrument(out / "clock")
    team.resolver.build(out / "focus")
    jobs = [
        Job(
            str(i),
            [
                "node",
                str(HERE / "lily_swap.mjs"),
                str(volume),
                str(people / "party.json"),
                str(hook),
                str(out / "focus" / "lily_panel.mjs"),
                str(previous / "contracts"),
                str(out / f"{i}.json"),
                json.dumps(selected()[i::n]),
            ],
            timeout=1200,
        )
        for i in range(n)
    ]
    for t in run_jobs(jobs, n):
        require(
            t.exitcode == 0 and not t.timed_out and not t.error,
            t.stderr.decode()[-300:],
        )


def tables(work):
    old = team.earlier.original
    total = defaultdict(Counter)
    cells = []
    previous = {
        (x["identity"], x["variant"], int(x["wave"])): x
        for x in data(team.PUBLIC / "timing.csv.gz")
        if x["choice"] == "allThree" and x["pace"] == "cooperate"
    }
    packet = {}
    for path in sorted(work.glob("*.json")):
        for r in json.loads(path.read_bytes()):
            key = r["i"], r["batch"]
            require(key not in packet, "duplicated wave")
            packet[key] = r
    expected = selected()
    order = data(old.PUBLIC / "choices.csv")
    require(
        len(expected) == 36
        and set(packet) == {(i, b) for i in expected for b in (1, 2)},
        "missing wave",
    )
    for i, b in sorted(packet):
        row = packet[i, b]
        name, var, role = row["id"]
        require(
            (name, var, role)
            == tuple(order[i][k] for k in ("identity", "variant", "role")),
            "unknown member",
        )
        branches = ("early", "late", "both") if name == "Ref" else ("with", "both")
        for branch, q in zip(branches, row["choices"], strict=True):
            require(
                q["tag"] == branch and sum(r["n"] for r in q["rows"].values()) == 4576,
                "treatment drift",
            )
            for key, t in sorted(q["rows"].items()):
                x = Counter(
                    n=t["n"],
                    safe=sum(t["safe"]),
                    open=sum(t["open"]),
                    clearedFour=t["safe"][-1],
                    releasedFour=t["open"][-1],
                    **{p: old.count(t, p) for p in old.POLICIES},
                )
                require(x["safe"] + x["open"] <= x["n"], "new outcomes")
                for wave in (b, 0):
                    total[name, var, wave, branch].update(x)
                if name == "Ref":
                    cells.append(
                        dict(
                            wave=b,
                            decision=branch,
                            companions=key,
                            **x,
                            rankEligible=False,
                        )
                    )
            prev = previous[name, var, b]
            current = total[name, var, b, branch]
            require(current["open"] == int(prev["open"]), "changed day")
            if branch == "both":
                require(
                    all(current[p] == int(prev[p + "Known"]) for p in old.POLICIES),
                    "mismatch with full comparison",
                )
    rows = []
    for i in expected:
        k, v, role = packet[i, 1]["id"]
        if k == "Ref":
            continue
        for b in (0, 1, 2):
            n = 4576 if b else 9152
            for policy in old.POLICIES:
                fixed = total[k, v, b, "with"][policy]
                late = total[*REF, b, "late"][policy]
                early = total[*REF, b, "early"][policy]
                result = {
                    "identity": k,
                    "variant": v,
                    "role": role,
                    "wave": b,
                    "n": n,
                    "policy": policy,
                    "own": fixed,
                    "late": late,
                    "early": early,
                    "lateNet": F(fixed - late, 48 * n),
                    "earlyNet": F(fixed - early, 48 * n),
                    "shift": F(late - early, 48 * n),
                    "rankEligible": False,
                }
                rows.append(result)
    return {"witness": cells, "delta": rows}


def run(work=None, out=None):
    proof = signals()
    groups = tables(work) if work else None
    if out is not None:
        require(
            not out.exists()
            and all(
                not q.resolve().is_relative_to(ROOT.resolve()) for q in (out, work)
            ),
            "external output",
        )
        out.mkdir()
        proof["tables"] = [team.save(out, name, v) for name, v in groups.items()]
        (out / "evidence.json").write_bytes(encode(proof))
        return
    before = json.loads((PUBLIC / "evidence.json").read_bytes())
    check = before.pop("tables")
    require(before == proof, "incorrect rule")
    for (name, n, h), (f, q) in zip(
        check, (("witness.csv", 48), ("delta.csv", 210)), strict=True
    ):
        require(
            name == f
            and q == n == len(data(PUBLIC / f))
            and h == sha((PUBLIC / f).read_bytes()),
            "wrong data",
        )


if __name__ == "__main__":
    if len(sys.argv) == 1:
        run()
    else:
        a, b, c, d, e = map(Path, sys.argv[1:6])
        execute(a, b, c, d, int(sys.argv[6]))
        run(d, e)
