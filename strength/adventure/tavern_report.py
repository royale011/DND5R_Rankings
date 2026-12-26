"""Paid differences from the same active starts. Never pool actions or award saved time."""

import json
import lzma
import sys
from collections import Counter, defaultdict
from fractions import Fraction as F
from pathlib import Path

from strength.adventure import harbor_receipts as audit
from strength.adventure import harbor_report as prior
from strength.adventure import review_scope
from strength.adventure.captive_report import data
from strength.adventure.chain_catalog import require
from strength.adventure.chapter_trials import save
from strength.adventure.live_pilot import ROOT, sha
from strength.adventure.validation import digest, encode

if __package__:
    from . import tavern_orders as play
else:
    import tavern_orders as play

PUBLIC = ROOT / "docs/work-notes/tavern-20261225"
TAPE = "fire.jsonl.xz"


def lookup():
    raw = json.loads((prior.earlier.PUBLIC / "inputs.json").read_bytes())
    return prior.earlier.sources(raw["registry"], raw["coverage"])


def audit_one(row, q, name, controls):
    # In the original guest fixture the verification also asserted exactly
    # one appeal. A direct entry has none, and must not invent one to pass.
    speaker = q["world"].get("subject")
    w = row["witness"]
    speech = [e for e in row["flow"] if e["act"] == "rally"]
    require(len(speech) == len(w["checks"]) <= 1, "duplicated rally")
    if not speaker:
        goals = audit.deadline(row, q, name)
    elif speech:
        goals = audit.roster(row, q, controls[speaker])
    else:
        goals = audit.regular(row, q)
        a = controls[speaker]
        s = row["route"]["assignment"]
        require(
            s["subject"] == speaker
            and s["identity"] == a["id"]
            and s["reference"] == a["source"]
            and s["slots"] == a["slots"]
            and w["crew"][2] == ["warlock", s["identity"], s["reference"], a["hp"]]
            and s["scout"] == (audit.aid.EYE in a["active"])
            and s["transfer"] == (audit.aid.DOOR in a["active"])
            and s["who"] == ("warlock" if s["scout"] else "wizard")
            and all(
                k in a["active"] for payer, k, *_ in w["spells"] if payer == "warlock"
            ),
            "identity changed",
        )
        audit.course.preparations(row, q, s["who"])
        audit.course.inspect_route(row, q, s["who"])
        audit.course.journey(row, q, s["who"])
        audit.capacity(row, audit.course.STOCK, a["slots"])
    require(
        not row["rankEligible"]
        and row["state"] != "declined"
        and q["policy"]["fire"]["decline"] is False,
        "unpaid intervention",
    )
    low, high = review_scope.confirmed_bounds("2D", 10, goals)
    require((low * 60).denominator == (high * 60).denominator == 1, "incorrect shares")
    casting = [e for e in row["flow"] if e["act"] == "rain"]
    require(
        len(casting) <= 1
        and [e["at"] for e in casting]
        == [
            t
            for who, k, rank, t in w["spells"]
            if who == "cleric" and k == audit.aid.WATER and rank == 3
        ]
        and w["stocks"]["cleric"][2] == 3 - len(casting),
        "free rain",
    )
    return Counter(
        n=1,
        rescued=row["saved"],
        dead=row["lost"],
        allSafe=int(row["saved"] == 3),
        onSite=int(any(e["act"] == "onsite" for e in row["flow"])),
        helpers=int(any(e["act"] == "volunteer" for e in row["flow"])),
        seatInside=int(
            any(e["act"] == "onsite" and e["id"] == "warlock" for e in row["flow"])
        ),
        asked=len(speech),
        rallied=int(bool(speech and speech[0]["passed"])),
        rain=len(casting),
        last=max((a for a in row["arrived"] if a is not None), default=0),
        brief=row["brief"] or 0,
        noBrief=int(row["brief"] is None),
        installed=int(row["vane"] is True),
        uncertain=int(row["vane"] is None),
        lo60=int(low * 60),
        hi60=int(high * 60),
    )


def assess(registry, reader):
    controls = lookup()
    grouped = defaultdict(dict)
    panel = []
    records = prior.archive.restore(prior.PUBLIC, prior.archive.history())
    archive = json.loads((prior.PUBLIC / "inputs.json").read_bytes())["replay"][
        "versions"
    ]
    for name, program, jobs, stamp in play.groups(registry):
        require(
            digest(records[name]) == stamp == archive[name]["records"],
            "different starting result",
        )
        for i, q in jobs:
            subject = q["world"].get("subject")
            cohort = "fixed" if subject is None else "roster"
            candidate = name if subject is None else subject
            seed = q["world"]["seed"]
            for arm in play.BRANCHES:
                z = reader(program, i, arm)
                require(
                    z["witness"]["crew"] == records[name][i]["witness"]["crew"],
                    "different party",
                )
                if arm == "outside":
                    require(z == records[name][i], "different original")
                stats = audit_one(z, play.issue(q, arm), name, controls)
                key = cohort, candidate, arm
                require(seed not in grouped[key], "duplicate condition")
                grouped[key][seed] = stats
    sums = defaultdict(Counter)
    seats = defaultdict(list)
    for (cohort, candidate, arm), batch in sorted(grouped.items()):
        orig = grouped[cohort, candidate, "outside"]
        ref = grouped[cohort, "Ref" if cohort == "fixed" else prior.CONTROL, arm]
        require(batch.keys() == orig.keys() == ref.keys(), "unpaired")
        total = Counter()
        for seed, a in batch.items():
            b = orig[seed]
            c = ref[seed]
            item = a.copy()
            item.update(
                faster=int(a["last"] < b["last"]),
                later=int(a["last"] > b["last"]),
                rainSaved=int(a["rain"] < b["rain"]),
                rainNew=int(a["rain"] > b["rain"]),
                gained=int(a["installed"] > b["installed"]),
                lost=int(a["installed"] < b["installed"]),
                safeDiff=a["rescued"] - c["rescued"],
                savedSlot=c["rain"] - a["rain"],
                fasterBy=c["last"] - a["last"],
                net60=a["lo60"] - c["lo60"],
            )
            sums[cohort, arm].update(item)
            total.update(item)
        panel.append(dict(cohort=cohort, subject=candidate, order=arm, **total))
        if cohort == "roster" and candidate != prior.CONTROL:
            info = controls[candidate]
            seats[info["id"], arm].append((F(str(info["weight"])), total))
    summary = [dict(cohort=t, order=a, **x) for (t, a), x in sorted(sums.items())]
    weights = []
    for (name, arm), cells in sorted(seats.items()):
        ns = {x["n"] for _, x in cells}
        require(ns == {4} and all(w > 0 for w, _ in cells), "unbalanced draw")
        denom = sum(w for w, _ in cells)
        table = {
            k: str(sum(w * x[k] for w, x in cells) / denom / 4) for k in cells[0][1]
        }
        weights.append(dict(identity=name, order=arm, choices=len(cells), **table))
    return {"outcomes": summary, "seats": panel, "weighted": weights}


def inputs(out):
    sources = (
        Path(__file__),
        Path(play.__file__),
        Path(audit.__file__),
        Path(review_scope.__file__),
        Path(play.checks.__file__),
    )
    return {
        "schema": "fire-assignments-v1",
        "rankEligible": False,
        "inputs": sha((prior.PUBLIC / "inputs.json").read_bytes()),
        "rules": audit.aid.chapter(),
        "programs": {p.name: sha(p.read_bytes()) for p in sources},
        "tape": sha((out / TAPE).read_bytes()),
    }


def registry():
    rows = data(PUBLIC.parent / "rescue-goals-20261225/fire.csv")
    return [[x["source"], x["program"], int(x["n"]), x["recordDigest"]] for x in rows]


def publish(native, out):
    require(
        not out.exists() and not out.resolve().is_relative_to(ROOT.resolve()),
        "external",
    )
    out.mkdir()
    ids = registry()
    require(
        {p.name for p in native.glob("*.json")} == {q[1] + ".json" for q in ids},
        "missing input",
    )
    with lzma.open(out / TAPE, "wb", preset=5) as tape:
        for _, code, _, _ in ids:
            for i, arm, x in json.loads((native / (code + ".json")).read_bytes()):
                tape.write(encode([code, i, arm, x]) + b"\n")
    tables = read_rows(out)
    state = inputs(out)
    state["files"] = [save(out, k, rows) for k, rows in tables.items()]
    (out / "evidence.json").write_bytes(encode(state) + b"\n")


def read_rows(root):
    with lzma.open(root / TAPE) as tape:

        def take(program, index, arm):
            ident, i, a, x = json.loads(next(tape))
            require((ident, i, a) == (program, index, arm), "different intervention")
            return x

        tables = assess(registry(), take)
        require(not tape.read(1), "extra dose")
    return tables


def verify(root=PUBLIC):
    info = json.loads((root / "evidence.json").read_bytes())
    files = info.pop("files")
    require(
        info == inputs(root)
        and {f.name for f in root.iterdir()}
        == {TAPE, "evidence.json", *(e[0] for e in files)},
        "invalid version",
    )
    for (label, rows), (f, n, h) in zip(read_rows(root).items(), files, strict=True):
        require(
            label + ".csv" == f
            and n == len(rows)
            and sha((root / f).read_bytes()) == h
            and data(root / f) == [{k: str(v) for k, v in row.items()} for row in rows],
            "bad results",
        )
    return len(files)


if __name__ == "__main__":
    args = list(map(Path, sys.argv[1:]))
    if len(args) == 2:
        publish(*args)
    else:
        print(verify(*args))
