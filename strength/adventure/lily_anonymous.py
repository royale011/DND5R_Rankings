"""Time and capacity to try a similar, still anonymous fourth painting."""

import json
import sys
from collections import Counter
from fractions import Fraction as F
from pathlib import Path

from strength.adventure import lily_race as scene
from strength.adventure import lily_warning as previous
from strength.adventure.captive_report import data
from strength.adventure.chain_catalog import require
from strength.adventure.chapter_trials import save
from strength.adventure.live_pilot import ROOT, sha
from strength.adventure.validation import digest, encode
from strength.physical_workers import Job, run_jobs

HERE = Path(__file__).parent
PUBLIC = ROOT / "docs/work-notes/lily-observation-20261227"
ARMS = ("known", "unseen", "observed", "independent", "withoutFace")


def run(people, volume, doses, out, n, reps=16, ids=None):
    require(
        type(n) is int
        and 1 <= n <= 16
        and reps in (1, 16)
        and not out.exists()
        and not any(
            t.resolve().is_relative_to(ROOT.resolve())
            for t in (people, volume, doses, out)
        ),
        "external paths",
    )
    old = scene.sim.contact.previous.old
    roster = old.old.roster
    require(
        roster.signature(volume, roster.hands.lily_people.load(people))
        == roster.audit(),
        "unknown crew",
    )
    contract = doses / "contracts"
    require(
        digest(json.loads(contract.read_bytes()))
        == json.loads((old.PUBLIC / "evidence.json").read_bytes())["assignments"],
        "changed spells",
    )
    game, _ = scene.prepare(out)
    scene.sim.patch(
        game.parent / "lily_panel.mjs",
        [
            (
                "mayInfer: false, investigated: true",
                "mayInfer: site.infer===true, investigated: true",
            )
        ],
    )
    ids = scene.sim.contact.previous.seats() if ids is None else ids
    jobs = []
    for mode in scene.clock.policy.MODES:
        (out / mode).mkdir()
        for i in range(n):
            if ids[i::n]:
                jobs.append(
                    Job(
                        mode + str(i),
                        [
                            "node",
                            str(HERE / "lily_pattern.mjs"),
                            str(volume),
                            str(people / "party.json"),
                            str(game),
                            str(contract),
                            json.dumps(ids[i::n]),
                            mode,
                            str(reps),
                            str(out / mode / f"{i}.part"),
                        ],
                        timeout=1400,
                    )
                )
    for task in run_jobs(jobs, n):
        require(
            task.exitcode == 0 and not task.error and not task.timed_out,
            task.key + " " + task.stderr.decode()[-920:],
        )


def source():
    previous.verify()
    return {
        "rankEligible": False,
        "prior": sha((previous.PUBLIC / "evidence.json").read_bytes()),
        "code": {
            p.name: sha(p.read_bytes())
            for p in (Path(__file__), HERE / "lily_pattern.mjs")
        },
    }


IMPACT = ("entered", "dead", "escape", "awake", "first", "second", "third")
SIDE = (
    "fourth",
    "lost",
    "equal",
    "paid",
    "loss",
    "hitDice",
    "pool",
    "shrineLost",
    "shrineEqual",
)


def verify_one(z):
    require(
        all(type(v) is int and v >= 0 for v in z.values())
        and z["n"] == 4576
        and z["fourth"]
        <= z["third"]
        <= z["second"]
        <= z["first"]
        <= z["entered"]
        <= z["n"]
        and z["likeness"] + z["unknown"] == z["entered"]
        and z["anonymous"] <= min(z["fourth"], z["attempted"])
        and z["attempted"] <= min(z["unknown"], z["third"]),
        "unknown witnesses",
    )
    count = sum(z[key] for key in ("first", "second", "third", "fourth"))
    require(
        z["lost"] == 4 * (8 * z["first"] + count)
        and z["equal"] == 12 * count
        and z["shrineLost"] == z["lost"] - 3 * z["fourth"]
        and z["shrineEqual"] == z["equal"] - 9 * z["fourth"]
        and 4 * (z["paid"] - count) <= z["loss"] <= 24 * (z["paid"] - count),
        "missing payment",
    )


def check(block):
    for z in block.values():
        verify_one(z)
    a, b, c, d, e = map(block.get, ARMS)
    require(
        a == b and not a["attempted"] and not d["unknown"] and not e["likeness"],
        "secret information",
    )
    require(
        all(a[k] == c[k] == d[k] == e[k] for k in IMPACT)
        and all(c[k] == d[k] == e[k] for k in SIDE)
        and a["unknown"] == c["unknown"]
        and c["fourth"] == a["fourth"] + c["anonymous"]
        and c["paid"] - a["paid"] >= c["attempted"]
        and c["loss"] >= a["loss"],
        "changed the rest of the trial",
    )


def read_all(home, test):
    book = data(
        previous.comparison.prior.previous.study.former.old.PUBLIC / "choices.csv"
    )
    sample = scene.sim.contact.previous.seats()
    first = previous.comparison.prior.previous.original()
    earlier = {
        (q["mode"], q["identity"], q["variant"], int(q["wave"])): q
        for q in data(previous.PUBLIC / "handoffs.csv.gz")
        if q["strategy"] == "hold"
    }
    games = {}
    for mode in scene.clock.policy.MODES:
        rows = previous.comparison.prior.read_trials(home / mode, range(570), ARMS)
        controls = previous.comparison.prior.read_trials(test / mode, sample, ARMS)
        require(all(rows[x] == t for x, t in controls.items()), "lost the focus cohort")
        score = games[mode] = {}
        for (i, b), t in sorted(rows.items()):
            hero = book[i]
            name = hero["identity"], hero["variant"]
            require(t["id"] == [*name, hero["role"]], "other identity")
            check(t["totals"])
            q = t["totals"]["known"]
            require(
                q["entered"] == int(first[*name, b, "ask"]["entered"]),
                "different entry",
            )
            if i in sample:
                v = earlier[mode, *name, b]
                require(
                    all(
                        q[k] == int(v[f])
                        for k, f in (
                            ("escape", "escape"),
                            ("dead", "dead"),
                            ("lost", "clearLost"),
                            ("equal", "clearEqual"),
                            ("paid", "clearTries"),
                            ("fourth", "clearFour"),
                        )
                    ),
                    "other shelter",
                )
            for k, z in t["totals"].items():
                score[*name, b, k] = z
                score.setdefault((*name, 0, k), Counter()).update(z)
    require(
        all(
            all(
                g[key] == games["alternating"][k][key]
                for key in ("n", "likeness", "unknown", "entered")
            )
            for k, g in games["square"].items()
        ),
        "initial evidence changed with grid",
    )
    return book, games


REF = ("Ref", "")
PAIR = (("known", "observed"), ("observed", "independent"), ("observed", "withoutFace"))


def summary(book, games):
    people = [(t["identity"], t["variant"]) for t in book if t["identity"] != "Ref"]
    roles = {(t["identity"], t["variant"]): t["role"] for t in book}
    log = data(previous.PUBLIC / "history.csv")
    require(len(log) == 2381, "lost comparisons")
    report = []
    changes = []
    for mode, matrix in games.items():
        for (name, v, b, arm), row in sorted(matrix.items()):
            ref = matrix[*REF, b, arm]
            item = dict(
                mode=mode,
                identity=name,
                variant=v,
                wave=b,
                choice=arm,
                **row,
                rankEligible=False,
            )
            for k in (
                "first",
                "second",
                "third",
                "fourth",
                "equal",
                "lost",
                "shrineEqual",
                "shrineLost",
            ):
                item[k + "Net"] = F(
                    row[k] - ref[k],
                    (48 if k in ("lost", "equal", "shrineEqual", "shrineLost") else 1)
                    * row["n"],
                )
            for p in ("lost", "equal"):
                item[p + "Low"] = F(row["shrine" + p.title()] - ref[p], 48 * row["n"])
                item[p + "High"] = F(row[p] - ref["shrine" + p.title()], 48 * row["n"])
            report.append(item)
        for a, b in PAIR:
            for p in ("equal", "lost"):
                scope = f"5/pattern/{mode}/{a}/{b}/{p}"
                labels = Counter()
                for name in people:
                    block = [matrix[*k, 0, t] for k in (name, REF) for t in (a, b)]
                    points = [F(x[p], 48 * x["n"]) for x in block]
                    note = previous.comparison.ledger.flow(
                        scope, *name, roles[name], p, "Ref", points, lambda s: (s, s)
                    )
                    note["crossed"] = (points[0] - points[2]) * (
                        points[1] - points[3]
                    ) < 0
                    labels[note["known"]] += 1
                    changes.append(note)
                log.append(
                    dict(
                        scope=scope,
                        n=len(people),
                        **{t: labels[t] for t in previous.comparison.ledger.LABELS},
                    )
                )
    return {"episodes": report, "changes": changes, "history": log}


SIZES = {"episodes.csv.gz": 17100, "changes.csv.gz": 6828, "history.csv": 2393}


def publish(root, focus, out):
    require(
        not out.exists()
        and root.resolve() != focus.resolve()
        and not any(
            p.resolve().is_relative_to(ROOT.resolve()) for p in (root, focus, out)
        ),
        "external results",
    )
    groups = summary(*read_all(root, focus))
    meta = source()
    out.mkdir()
    meta["tables"] = [
        save(out, k, v, compress=k != "history") for k, v in groups.items()
    ]
    require({k: n for k, n, h in meta["tables"]} == SIZES, "missing rows")
    (out / "evidence.json").write_bytes(encode(meta))
    print(SIZES)


def verify():
    m = json.loads((PUBLIC / "evidence.json").read_bytes())
    rows = m.pop("tables")
    require(
        m == source() and len(rows) == 3 and {k: n for k, n, h in rows} == SIZES,
        "unknown trials",
    )
    for k, n, h in rows:
        require(
            len(data(PUBLIC / k)) == n and sha((PUBLIC / k).read_bytes()) == h,
            "broken results",
        )


if __name__ == "__main__":
    if len(sys.argv) == 1:
        verify()
    else:
        people, volume, doses, root, focus, out = map(Path, sys.argv[1:7])
        n = int(sys.argv[7])
        run(people, volume, doses, root, n, ids=list(range(570)))
        run(people, volume, doses, focus, max(1, n - 1))
        publish(root, focus, out)
