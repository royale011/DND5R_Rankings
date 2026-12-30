"""Trace the identity of the witness, genuine local report and subsequent choice."""

import argparse
import json
from collections import Counter, defaultdict
from pathlib import Path

from . import inscription as plan
from . import passage_evidence as archive
from . import table_report as past
from .decision_trials import table
from .field_profiles import require
from .live_pilot import HERE, ROOT, sha, write
from .validation import digest, encode, verify_bundle

PUBLIC = ROOT / "docs/work-notes/adventure-policy-evidence/inscription-20261215"


def raw(root):
    source = root / "hall"
    spec = plan.header(False)
    require(
        (source / "plan.json").read_bytes() == encode(spec)
        and all((source / n).read_bytes() == b for n, b in plan.scripts().items()),
        "different protocols",
    )
    versions = json.loads((source / "actors.json").read_bytes())
    for v in versions:
        verify_bundle(root / "bases/bases/workshop_exit" / v, v)
    label = json.loads((source / "complete.json").read_bytes())
    require(label["plan"] == digest(spec), "replaced protocol")
    for q, pin in zip(plan.inputs(False), label["records"], strict=True):
        r = plan.study.draws.old.load(source / (digest(q) + ".json.gz"))
        require(
            digest(r) == pin and r["edition"] == versions[q["control"]],
            "invalid record",
        )
        yield r


def assess(q, name, r):
    spec = plan.ORDERS[name]
    speaker, listener = (
        ("rogue", "cleric") if spec.get("reverse") else ("cleric", "rogue")
    )
    sent = set()
    admissions = {}
    known = False
    for e in r["awareness"]:
        v = e["view"]
        person = e["id"]
        f = e["receipt"]
        if v["room"] == "11c" and person not in admissions:
            mark = spec["memory"].get(person)
            if mark in ("b72", "51b"):
                admissions[person] = (mark, None)
        if f:
            require(
                (f["source"], f["from"]) == admissions.get(person)
                and f["id"].startswith("knowledge-" + person + "-"),
                "unseen portrait or wrong carrier",
            )
        else:
            require(not admissions.get(person), "lost recognition")
        if e["sent"]:
            require(
                person == speaker
                and f
                and spec.get("speak")
                and not spec.get("muted")
                and v["room"] == "11c"
                and q["layout"] == "apart"
                and person not in sent,
                "unpaid message",
            )
            sent.add(person)
            (msg,) = r["messages"]
            (fact,) = msg["received"]["facts"]
            require(
                msg["actor"] == person
                and msg["to"] == listener
                and msg["received"]["status"] == "received"
                and fact["subject"] == "slab-body"
                and fact["predicate"] == "recognized"
                and fact["value"] == {"person": "Trobriand", "source": f["source"]}
                and fact["observedBy"] == [listener]
                and fact["provenance"]["via"] == "speech"
                and fact["provenance"]["from"] == person
                and fact["provenance"]["heardAt"] == msg["at"]
                and msg["at"] == v["round"] * 6
                and any(
                    o[:4] == [v["round"], person, msg["actionId"], "report"]
                    for o in r["orders"]
                ),
                "undelivered identification",
            )
            admissions[listener] = f["source"], person
        if person == "rogue" and f:
            known = True
            if f["from"]:
                require(
                    f["id"] == r["messages"][0]["received"]["facts"][0]["id"],
                    "unreceived statement",
                )
        if v["room"] == "11c":
            expected = (
                "carry"
                if v["carrying"]
                else (
                    "exit"
                    if not f or v["round"] >= 3
                    else "body" if v["vessel"] else "wait"
                )
            )
            if (
                spec.get("hold")
                and person == "cleric"
                and v["round"] == 0
                and not f
                and not v["carrying"]
            ):
                expected = "wait"
            require(e["decision"] == expected, "acted before identification")
    require(
        len(sent) == len(r["messages"]) == sum(o[3] == "report" for o in r["orders"]),
        "duplicate speech",
    )
    return known, len(sent)


def feature(branch):
    r = branch["main"]["observation"]
    return (
        r["end"],
        r["loc"],
        r["objective"],
        r["withdrawal"],
        r["stop"],
        r["checks"],
        [o[:2] + o[3:] for o in r["orders"] if o[3] != "report"],
    )


def render(rows):
    writer = archive.Writer()
    groups = defaultdict(Counter)
    versions = {}
    cases = []
    totals = []
    for q, x in zip(plan.inputs(False), rows, strict=True):
        v = versions.setdefault(q["control"], x["edition"])
        require(
            x["input"] == q and x["edition"] == v and not x["rankEligible"],
            "wrong team",
        )
        records = []
        opening = None
        seat = "Ref" if q["control"] else "Cleric"
        arms = dict(zip(plan.ORDERS, x["result"], strict=True))
        for name, b in arms.items():
            r = b["main"]["observation"]
            require(opening is None or opening == r["begin"], "changed opening")
            opening = r["begin"]
            known, reports = assess(q, name, r)
            if b["alternative"]:
                assess(q, name, b["alternative"]["observation"])
            marks, status, proof, _ = past.assess(
                q, "respond" if known else "unknown", **b
            )
            values = dict(zip(past.TERMS, marks, strict=True))
            values.update(
                received=reports,
                identified=int(known),
                cooperated=int(any(o[3] == "dagger-body" for o in r["orders"])),
                runs=1,
            )
            if not cases:
                cases.append(
                    [
                        "seed",
                        "block",
                        "layout",
                        "seat",
                        "source",
                        "crew",
                        "proof",
                        *values,
                    ]
                )
                totals.append(["block", "layout", "seat", "source", *values])
            cases.append(
                [
                    q["seed"],
                    q["cohort"],
                    q["layout"],
                    seat,
                    name,
                    status,
                    proof,
                    *values.values(),
                ]
            )
            for cohort in (q["cohort"], "combined"):
                groups[cohort, q["layout"], seat, name].update(values)
            records.append(
                [
                    writer.save(b["main"]),
                    writer.save(b["alternative"]) if b["alternative"] else None,
                ]
            )
        require(
            feature(arms["name"]) == feature(arms["name-relay"]), "name gave a face"
        )
        require(
            feature(arms["cloth"]) == feature(arms["portraits"]),
            "changed recognition from equivalent images",
        )
        require(
            feature(arms["silent"]) == feature(arms["inaudible"]),
            "blocked communication leaked",
        )
        if q["layout"] == "near":
            require(
                feature(arms["relay"]) == feature(arms["name"]), "report through wall"
            )
        require(
            feature(arms["listen-silent"]) == feature(arms["listen-muted"]),
            "muted witness leaked",
        )
        require(
            feature(arms["only-rogue"]) == feature(arms["late-report"]),
            "speech reached an absent listener",
        )
        writer.index.append(encode([q, v, records]))
    net = [
        [
            "block",
            "layout",
            "source",
            "pairs",
            "team",
            "reference",
            "net",
            "teamIdentified",
            "refIdentified",
            "teamReports",
            "refReports",
        ]
    ]
    for tag, v in sorted(groups.items()):
        block, layout, seat, name = tag
        n = v["runs"]
        require(n == (128 if block == "combined" else 64), "partial coverage")
        totals.append(
            [
                *tag,
                *[
                    v[k] / n if k in ("delivered", "verified") else v[k]
                    for k in totals[0][4:]
                ],
            ]
        )
        if seat == "Cleric":
            other = groups[block, layout, "Ref", name]
            net.append(
                [
                    block,
                    layout,
                    name,
                    n,
                    v["verified"] / n,
                    other["verified"] / n,
                    (v["verified"] - other["verified"]) / n,
                    v["identified"],
                    other["identified"],
                    v["received"],
                    other["received"],
                ]
            )
    data = {
        **writer.files(),
        "cases.csv": table(cases),
        "groups.csv": table(totals),
        "net.csv": table(net),
        "plan.json": encode(plan.header(False)),
    }
    result = {
        "rankEligible": False,
        "cases": len(cases) - 1,
        "checker": sha((HERE / "inscription_report.py").read_bytes()),
        "files": {k: sha(b) for k, b in data.items()},
    }
    data["summary.json"] = encode(result)
    return data


def verify(folder=PUBLIC):
    data = render(past.restore(folder))
    require(
        set(data) == {p.name for p in folder.iterdir()}
        and all((folder / n).read_bytes() == v for n, v in data.items()),
        "altered reports",
    )
    return json.loads(data["summary.json"])


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--generate", nargs=2, type=Path)
    p.add_argument("--verify", type=Path, default=PUBLIC)
    a = p.parse_args()
    if a.generate:
        root, out = a.generate
        require(
            not out.exists() and not out.resolve().is_relative_to(ROOT),
            "new external path required",
        )
        data = render(raw(root))
        for n, b in data.items():
            write(out / n, b)
        result = json.loads(data["summary.json"])
    else:
        result = verify(a.verify)
    print(result["cases"])
