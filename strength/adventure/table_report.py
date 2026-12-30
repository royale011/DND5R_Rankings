"""Agency precedes evaluation. Compare a frozen response with explicitly conditional tactics."""

import argparse
import json
from collections import defaultdict
from pathlib import Path

from . import aftermath_scores as crew
from . import passage_audit as audit
from . import passage_evidence as archive
from . import passage_score as card
from . import table_trials as trials
from .decision_trials import table
from .draw_controls import die
from .field_profiles import require
from .live_pilot import HERE, ROOT, sha, write
from .validation import digest, encode, verify_bundle

PUBLIC = ROOT / "docs/work-notes/adventure-policy-evidence/agency-20261215"
PRIMARY = "respond"
TERMS = (
    "workshop",
    "mage",
    "crossed",
    "access",
    "alive",
    "dead",
    "payments",
    "lifting",
    "firstAid",
    "heals",
    "allThree",
    "allDelivered",
    "delivered",
    "verified",
)


def raw(root):
    source = root / "actions"
    header = trials.schedule(False)
    require(
        encode(header) == (source / "plan.json").read_bytes()
        and all(
            (source / k).read_bytes() == v for k, v in trials.edition.scripts().items()
        ),
        "changed local policy",
    )
    teams = json.loads((source / "teams.json").read_bytes())
    for v in teams:
        verify_bundle(root / "bases/bases/workshop_exit" / v, v)
    seals = json.loads((source / "complete.json").read_bytes())
    require(seals["plan"] == digest(header), "changed briefing")
    for q, h in zip(trials.inputs(), seals["records"], strict=True):
        row = trials.draws.old.load(source / (digest(q) + ".json.gz"))
        require(
            trials.validate(q, row, teams[int(q["control"])]) == h, "different outcomes"
        )
        yield row


def restore(where):
    read = archive.reader(where)
    for line in (where / "index.jsonl").read_bytes().splitlines():
        q, version, paths = json.loads(line)
        result = [
            {"main": read(m), "alternative": read(n) if n is not None else None}
            for m, n in paths
        ]
        yield {"input": q, "edition": version, "result": result, "rankEligible": False}


def history(q, name, branch):
    contract = trials.briefing(name)
    obs = branch["observation"]
    attempts = set()
    for x in obs["checks"]:
        key = (x["actor"], x["at"])
        require(
            key not in attempts
            and x["face"]
            == die("4D", q["seed"], ["dispel", str(x["at"]), x["actor"], x["target"]]),
            "different dispel check",
        )
        attempts.add(key)
    for p in branch["points"]:
        expected = (
            "carry"
            if p["carry"]
            else (
                "exit"
                if p["mask"] != "111" or p["t"] > 3
                else (
                    "wait"
                    if p["t"] < contract["waitRounds"]
                    else "work" if p["rank"] else "exit" if p["t"] >= 3 else "wait"
                )
            )
        )
        require(p["decision"] == expected, "unplanned choice")
    for t, id0, _, act, *_ in obs["orders"]:
        if act == "dagger-body":
            require(
                contract["recognized"] and id0 == "rogue" and t < 3,
                "target not established",
            )
        if act == "dispel-pillar":
            require(contract["waitRounds"] <= t <= 3, "started at a different time")
    audit.vessel(q, "with", obs)
    return card.inspect(q, branch)


def assess(q, name, main, alternative):
    facts = history(q, name, main)
    r = main["observation"]
    p = trials.edition.base.anchor("joint", main)
    require(bool(p) == (alternative is not None), "missing or unplanned replay")
    access = facts["retreat"]
    evidence = "crossed" if access else "unproved"
    if p:
        counterpart = history(q, name, alternative)
        card.same_state("joint", main, alternative)
        depart = not trials.briefing(name)["hold"]
        card.verify_order("joint", p, main, depart)
        card.verify_order("joint", p, alternative, not depart)
        if not access and card.compatible(facts, counterpart):
            access = True
            evidence = "stay" if depart else "leave"
    if q["blocked"]:
        require(not access, "unverified alternate door")
    # The final party and costs always come from main, including when it lost
    # somebody whom a distinct, certified route could have brought back.
    code, state, life = crew.observation(q, r)
    observed = sum(v for k, v in card.PARTS.items() if facts[k])
    verified = observed + card.DOOR * (int(access) - int(facts["retreat"]))
    data = [
        facts["workshop"],
        facts["mage"],
        facts["retreat"],
        access,
        state["partySafe"],
        state["dead"],
        sum(row[1] in card.audit.field.NAMES for row in r["paid"]),
        state["lifts"],
        state["medicine"],
        state["heals"],
        access and facts["workshop"] and facts["mage"],
        all(facts.values()),
    ]
    return (
        [*map(int, data), float(observed), float(verified)],
        code,
        evidence,
        life["survival"],
    )


def means(records):
    return {k: sum(row[k] for row in records) / len(records) for k in TERMS}


def warnings(base, choice):
    """Pure reporting. No field of this function is available to controllers."""
    a, b = base
    x, y = choice
    gain = (x["verified"] - y["verified"]) - (a["verified"] - b["verified"])
    return [
        gain > 0 and x["verified"] < a["verified"] and y["verified"] < b["verified"],
        gain > 0 and x["verified"] == a["verified"] and y["verified"] < b["verified"],
        *[
            after["verified"] >= before["verified"]
            and (
                after["delivered"] < before["delivered"]
                or after["alive"] < before["alive"]
            )
            for after, before in ((x, a), (y, b))
        ],
    ]


def reporting_role(block, name):
    """No score or opponent input. Holdouts never choose their own baseline."""
    require(name in trials.PLANS, "unknown strategy")
    if block in ("prior", "closed"):
        return "control"
    if block in ("new", "newA", "newB"):
        return "exploration"
    require(
        block
        in ("confirmation", *(f"test{i+1}" for i in range(len(trials.CONFIRMATION)))),
        "unknown evidence",
    )
    if name == PRIMARY:
        return "primary"
    return "information" if name == "unknown" else "comparison"


def render(items):
    store = archive.Writer()
    cases = [
        [
            "block",
            "seed",
            "layout",
            "seat",
            "plan",
            "evidence",
            "crew",
            "lifeLow",
            "lifeHigh",
            *TERMS,
        ]
    ]
    series = defaultdict(list)
    pins = []
    versions = {}
    for q, row in zip(trials.inputs(), items, strict=True):
        v = versions.setdefault(q["control"], row["edition"])
        pins.append(trials.validate(q, row, v))
        paths = []
        prior = None
        for name, branch in zip(trials.PLANS, row["result"], strict=True):
            a = branch["main"]
            b = branch["alternative"]
            paths.append([store.save(a), store.save(b) if b else None])
            opening = a["observation"]["begin"]
            if prior is not None:
                require(prior == opening, "plan changed resources")
            prior = opening
            vals, code, source, life = assess(q, name, a, b)
            r = dict(zip(TERMS, vals, strict=True))
            seat = "Ref" if q["control"] else "Cleric"
            cases.append(
                [
                    q["cohort"],
                    q["seed"],
                    q["layout"],
                    seat,
                    name,
                    source,
                    code,
                    *life,
                    *vals,
                ]
            )
            blocks = [q["cohort"]]
            if q["cohort"] in ("newA", "newB"):
                blocks.append("new")
            if q["cohort"].startswith("test"):
                blocks.append("confirmation")
            for block in blocks:
                series[block, q["layout"], q["control"], name].append(r)
        store.index.append(encode([q, v, paths]))
    require(len(set(versions.values())) == 2, "no ordinary counterpart")
    groups = [["block", "layout", "seat", "plan", "runs", *TERMS]]
    for k, values in sorted(series.items()):
        groups.append(
            [
                k[0],
                k[1],
                "Ref" if k[2] else "Cleric",
                k[3],
                len(values),
                *[sum(z[n] for z in values) for n in TERMS[:-2]],
                *[means(values)[k0] for k0 in TERMS[-2:]],
            ]
        )
    deltas = [
        [
            "block",
            "layout",
            "plan",
            "use",
            "pairs",
            "team",
            "reference",
            "net",
            "physicalNet",
            "sameScore",
            "sameResults",
            "bothWorse",
            "referenceLossOnly",
            "teamRisk",
            "referenceRisk",
        ]
    ]
    for block, layout in sorted({k[:2] for k in series}):
        first = [means(series[block, layout, c, PRIMARY]) for c in (False, True)]
        for name in trials.PLANS:
            left, right = [series[block, layout, c, name] for c in (False, True)]
            a, b = means(left), means(right)
            net = a["verified"] - b["verified"]
            shift = warnings(first, (a, b))
            use = reporting_role(block, name)
            deltas.append(
                [
                    block,
                    layout,
                    name,
                    use,
                    len(left),
                    a["verified"],
                    b["verified"],
                    net,
                    a["delivered"] - b["delivered"],
                    sum(
                        x["verified"] == y["verified"]
                        for x, y in zip(left, right, strict=True)
                    ),
                    sum(
                        all(x[k] == y[k] for k in ("workshop", "access", "mage"))
                        for x, y in zip(left, right, strict=True)
                    ),
                    *map(int, shift),
                ]
            )
    data = {
        **store.files(),
        "cases.csv": table(cases),
        "groups.csv": table(groups),
        "net.csv": table(deltas),
        "plan.json": encode(trials.schedule(False)),
    }
    meta = {
        "rankEligible": False,
        "primary": PRIMARY,
        "conditions": len(pins),
        "versions": [versions[k] for k in (False, True)],
        "episodes": len(cases) - 1,
        "receipts": digest(pins),
        "files": {k: sha(b) for k, b in data.items()},
        "code": {
            n: sha((HERE / n).read_bytes())
            for n in (
                "table_report.py",
                "draw_controls.py",
                "passage_audit.py",
                "passage_score.py",
                "aftermath_scores.py",
                "passage_evidence.py",
                "passage_targets.json",
            )
        },
    }
    data["summary.json"] = encode(meta)
    return data


def verify(folder=PUBLIC):
    data = render(restore(folder))
    require(
        {p.name for p in folder.iterdir()} == set(data)
        and all((folder / n).read_bytes() == b for n, b in data.items()),
        "changed table",
    )
    return json.loads(data["summary.json"])


def generate(work, out):
    require(
        not out.exists() and not out.resolve().is_relative_to(ROOT),
        "use external fresh directory",
    )
    data = render(raw(work))
    for k, b in data.items():
        write(out / k, b)
    return json.loads(data["summary.json"])


if __name__ == "__main__":
    args = argparse.ArgumentParser()
    args.add_argument("--generate", nargs=2, type=Path)
    args.add_argument("--verify", type=Path, default=PUBLIC)
    options = args.parse_args()
    meta = generate(*options.generate) if options.generate else verify(options.verify)
    print(meta["conditions"], meta["episodes"])
