"""Check cooperation when more than one actor can help. Attach no extra weight to inspected cases."""

import json
import sys
from collections import Counter, defaultdict
from fractions import Fraction as F
from pathlib import Path

from strength.adventure import benefit_review as ledger
from strength.adventure import lily_assign as resolver
from strength.adventure import lily_pacing as earlier
from strength.adventure import opening_checks
from strength.adventure import opening_index as cards
from strength.adventure.captive_report import data
from strength.adventure.chain_catalog import require
from strength.adventure.chapter_trials import save
from strength.adventure.live_pilot import ROOT, sha
from strength.adventure.validation import digest, encode
from strength.physical_workers import Job, run_jobs

HERE = Path(__file__).parent
PUBLIC = ROOT / "docs/work-notes/lily-team-20261226"
REF = earlier.REF
STYLES = earlier.HANDS


def selection():
    watch = {
        (v["identity"], v["variant"])
        for v in data(earlier.PUBLIC / "changes.csv.gz")
        if "asRecorded" in v["scope"] and (F(v["change"]) < 0 or v["crossed"] == "True")
    }
    return [
        i
        for i, x in enumerate(data(earlier.original.PUBLIC / "choices.csv"))
        if int(x["add"])
        or int(x["reported"])
        or (x["identity"], x["variant"]) in watch
        or x["identity"] == "Ref"
    ]


def execute(people, run, previous, out, n, *, test):
    require(
        1 <= n <= 16
        and not out.exists()
        and not any(
            q.resolve().is_relative_to(ROOT.resolve())
            for q in (people, run, previous, out)
        ),
        "new external work area required",
    )
    roster = earlier.original.old.roster
    require(
        roster.signature(run, roster.hands.lily_people.load(people)) == roster.audit(),
        "different encounter",
    )
    require(
        digest(json.loads((previous / "contracts").read_bytes()))
        == json.loads((earlier.original.PUBLIC / "evidence.json").read_bytes())[
            "assignments"
        ],
        "use declared menus",
    )
    out.mkdir()
    resolver.build(out / "focus")
    hook = earlier.original.old.observe.instrument(out / "clock")
    ids = selection() if test else list(range(570))
    jobs = [
        Job(
            str(i),
            [
                "node",
                str(HERE / "lily_pacing.mjs"),
                str(run),
                str(people / "party.json"),
                str(hook),
                str(out / "focus" / "lily_panel.mjs"),
                str(previous / "contracts"),
                str(out / f"{i}.json"),
                json.dumps(ids[i::n]),
            ],
            timeout=1800,
        )
        for i in range(n)
    ]
    for t in run_jobs(jobs, n):
        require(
            not t.error and not t.timed_out and t.exitcode == 0,
            t.key + " " + t.stderr.decode()[-300:],
        )


def inputs():
    earlier.run()
    return {
        "rankEligible": False,
        "previous": sha((earlier.PUBLIC / "evidence.json").read_bytes()),
        "code": {
            t.name: sha(t.read_bytes())
            for t in (
                Path(__file__),
                Path(resolver.__file__),
                HERE / "lily_support.mjs",
            )
        },
    }


def scope(source):
    require(
        json.loads((source / "manifest.json").read_bytes())
        == opening_checks.verify()["raw"],
        "different edition",
    )
    rows = defaultdict(Counter)
    for key, role, n, v, groups in cards.records(source):
        if role in ("build", "replacement"):
            continue
        cls = groups[0][1][0]["cls"]
        if cls not in ("Cleric", "Druid", "Artificer"):
            continue
        base = key == cls
        for p, (sheet,) in groups:
            require(cls == sheet["cls"], "different class")
            row = rows[
                n,
                cls,
                "base"
                if base
                else "core printing"
                if key.split("/")[-1] in ("XPHB", "EFA")
                else "other",
            ]
            row["cards"] += 1
            if "Guidance" in sheet["known"]:
                row["listed"] += 1
    return [
        {
            "level": k[0],
            "cls": k[1],
            "group": k[2],
            "profiles": q["cards"],
            "listed": q["listed"],
            "toCheck": q["cards"] - q["listed"],
            "rankEligible": False,
        }
        for k, q in sorted(rows.items())
    ]


def tables(source, work, part):
    ids = selection()
    require(len(ids) == 113, "review followup coverage")
    all_ = earlier.aggregate(*earlier.verify_cases(work, part, ids))
    steps = all_["steps"]
    old = data(earlier.PUBLIC / "steps.csv.gz")
    require(len(old) == len(steps) == 10260, "incomplete reference")
    diff = []
    for x, y in zip(old, steps, strict=True):
        require(
            all(
                x[k] == str(y[k])
                for k in (
                    "identity",
                    "variant",
                    "role",
                    "wave",
                    "choice",
                    "pace",
                    "open",
                    "n",
                )
            ),
            "changed roster",
        )
        if x["pace"] == "repeat":
            require(all(x[k] == str(v) for k, v in y.items()), "changed base")
        if y["wave"] or (y["identity"], y["variant"]) == REF:
            continue
        if y["pace"] != "repeat":
            for p in earlier.original.POLICIES:
                vals = [
                    F(int(v[tag]), 9152 * 48)
                    for tag in (p + "Known", p + "Ref")
                    for v in (x, y)
                ]
                diff.append(
                    ledger.flow(
                        "/".join(("5/assign", p, y["choice"], y["pace"])),
                        y["identity"],
                        y["variant"],
                        y["role"],
                        p,
                        "Ref",
                        vals,
                        lambda q: (q, q),
                    )
                )
    for x in all_["changes"]:
        if "/asRecorded/" in x["scope"]:
            diff.append(dict(x, scope=x["scope"].replace("/tempo/", "/assigned/")))
    log = data(earlier.PUBLIC / "history.csv")
    require(len(log) == 2189, "lost pacing")
    for s in sorted({x["scope"] for x in diff}):
        q = Counter(x["known"] for x in diff if x["scope"] == s)
        require(sum(q.values()) == 569, "missing comparisons")
        log.append(dict(scope=s, n=569, **{k: q[k] for k in ledger.LABELS}))
    for row in diff:
        row["crossed"] = (row["own"] - row["control"]) * (
            row["after"] - row["later"]
        ) < 0
    return {
        "timing": steps,
        "comparison": diff,
        "history": log,
        "inventory": scope(source),
    }


def publish(source, work, part, out):
    require(
        not out.exists()
        and not any(
            t.resolve().is_relative_to(ROOT.resolve())
            for t in (source, work, part, out)
        ),
        "external workspace",
    )
    d = inputs()
    t = tables(source, work, part)
    out.mkdir()
    d["tables"] = [
        save(out, k, q, compress=k in ("timing", "comparison")) for k, q in t.items()
    ]
    (out / "evidence.json").write_bytes(encode(d))
    print([(k, len(v)) for k, v in t.items()])


def verify():
    d = json.loads((PUBLIC / "evidence.json").read_bytes())
    tables_ = d.pop("tables")
    require(inputs() == d, "resolver changed")
    for (file, n, h), (k, z) in zip(
        tables_,
        (
            ("timing.csv.gz", 10260),
            ("comparison.csv.gz", 6828),
            ("history.csv", 2201),
            ("inventory.csv", 180),
        ),
        strict=True,
    ):
        require(
            file == k
            and n == z == len(data(PUBLIC / k))
            and sha((PUBLIC / k).read_bytes()) == h,
            "unverified data",
        )


if __name__ == "__main__":
    if len(sys.argv) == 1:
        verify()
    else:
        cards_, people, run, previous, work, part, out = map(Path, sys.argv[1:8])
        n = int(sys.argv[8])
        execute(people, run, previous, work, n, test=False)
        execute(people, run, previous, part, n, test=True)
        publish(cards_, work, part, out)
