"""Replay all qualifying openings, including pre-existing successes. No retroactive tactic selection."""

import json
import sys
from collections import defaultdict
from pathlib import Path

from strength.storage import ROOT

from . import bargain_probe, handoff_audit, handoff_report
from .captive_report import data
from .chain_catalog import require
from .chapter_trials import save
from .handoff_study import full
from .live_pilot import sha
from .validation import digest, encode

HERE = Path(__file__).parent
PUBLIC = ROOT / "docs/work-notes/negotiation-20261223"
CODE = "5cdb15a7fc0e5bb4d6fbbc47fcd3f8e6e373023d449ce97eae4527830405ef63"


def check(v, prior, label):
    handoff_audit.gate(v)
    require(
        v["rankEligible"] is False
        and v["q"] == prior["q"] | {"plan": label}
        and v["earlier"] == prior["earlier"]
        and v["line"] == prior["line"]
        and v["passage"] == prior["passage"]
        and v["code"] == CODE
        and v["driver"] == digest(bargain_probe.driver()),
        "changed approach",
    )
    eligible = bool(prior["phases"]) or prior["stop"] == "Phaia did not bargain"
    terms = v["terms"]
    if not terms:
        require(
            not eligible
            and not v["leverage"]
            and all(
                v[k] == prior[k]
                for k in (
                    "spells",
                    "salvos",
                    "stop",
                    "actors",
                    "final",
                    "receipts",
                    "phases",
                    "passed",
                    "halted",
                    "at",
                    "care",
                )
            ),
            "unrelated route changed",
        )
        return dict(
            eligible=0,
            entered=0,
            accepted=0,
            helper=0,
            fallback=0,
            slot2=0,
            wizardActions=0,
            confirmed=0,
            route=0,
            nodes=0,
            dead=sum(t["dead"] for t in v["final"]),
            down=sum(not t["dead"] and not t["hp"] for t in v["final"]),
        )
    start = terms[0][0]
    require(
        terms[0][1:] == ["wizard", "phaia-assesses"]
        and [e for e in v["spells"] if e[0] < start]
        == [e for e in prior["spells"] if e[0] < start]
        and [e for e in v["salvos"] if e[0] < start]
        == [e for e in prior["salvos"] if e[0] < start],
        "changed combat",
    )
    spells = [s for s in v["spells"] if s[5] == "phaia"]
    first = spells[0]
    helper = [s for s in spells if s[1] != "wizard"]
    require(
        first == [start, "wizard", "cast-magic-missile", 5, "slot", "phaia"]
        and len(helper) <= int(label == "team")
        and all(
            e[0] >= start
            and e[0] < start + 12
            and e[3:5] == [0, "cantrip"]
            and e[2]
            == {"cleric": "cast-sacred-flame", "warlock": "cast-eldritch-blast"}[e[1]]
            for e in helper
        ),
        "not an offered attack",
    )
    hp = 66
    for t, i, a, d, b in v["leverage"]:
        require(
            a == hp
            and a > 33
            and b == max(0, a - d)
            and any(s[0] == t and s[1] == i for s in spells),
            "missing or extra attack",
        )
        hp = b
    accepted = terms[-1][2] == "phaia-bargain"
    require(
        (not accepted or (0 < hp <= 33 and terms[-1][0] >= v["leverage"][-1][0] + 6))
        and (accepted or not v["phases"] and not v["passed"]),
        "unearned clue",
    )
    return dict(
        eligible=int(eligible),
        entered=1,
        accepted=int(accepted),
        helper=int(bool(helper)),
        fallback=int(
            any(s[1] == "wizard" and s[3] in (0, 1, 2, 5) for s in spells[1:])
        ),
        slot2=int(any(s[1] == "wizard" and s[3] == 2 for s in spells)),
        wizardActions=len(spells) - len(helper),
        confirmed=int(full(v)),
        route=int(v["passed"]),
        nodes=len(v["halted"]),
        dead=sum(p["dead"] for p in v["final"]),
        down=sum(not p["hp"] and not p["dead"] for p in v["final"]),
    )


def compare(get):
    table = defaultdict(list)
    lessons = defaultdict(dict)
    for old in bargain_probe.subjects():
        q = old["q"]
        values = {}
        for label in ("self", "team"):
            variant = get(digest(q | {"plan": label}))
            values[label] = check(variant, old, label)
            lessons[q["seed"], q["level"], label][q["tactic"]] = variant
            for block in ("both", "A" if q["seed"] < 1000 else "B"):
                table[q["tactic"], label, block].append((old, values[label]))
    rows = []
    for (tactic, label, batch), pairs in sorted(table.items()):
        rows.append(
            dict(
                tactic=tactic,
                plan=label,
                batch=batch,
                replayed=len(pairs),
                before=sum(full(r) for r, x in pairs),
                added=sum(not full(r) and x["confirmed"] for r, x in pairs),
                lost=sum(full(r) and not x["confirmed"] for r, x in pairs),
                **{k: sum(x[k] for r, x in pairs) for k in pairs[0][1]},
            )
        )
    matched = []
    for label in ("self", "team"):
        for block in ("both", "A", "B"):
            pairs = [
                (v["chase"], v["defend-chase"])
                for (s, l, m), v in lessons.items()
                if m == label
                and (block == "both" or block == ("A" if s < 1000 else "B"))
            ]
            require(
                len(pairs) == (128 if block == "both" else 64)
                and all(a["earlier"] == b["earlier"] for a, b in pairs),
                "mismatched choices",
            )
            matched.append(
                dict(
                    plan=label,
                    batch=block,
                    n=len(pairs),
                    firstOnly=sum(full(a) and not full(b) for a, b in pairs),
                    secondOnly=sum(full(b) and not full(a) for a, b in pairs),
                    both=sum(full(a) and full(b) for a, b in pairs),
                    neitherConfirmed=sum(not full(a) and not full(b) for a, b in pairs),
                )
            )
    return rows, matched


def pins():
    return dict(
        schema="threat-and-resources-v1",
        code=CODE,
        driver=digest(bargain_probe.driver()),
        scoresWritten=False,
        rankEligible=False,
        parent=sha((handoff_report.PUBLIC / "evidence.json").read_bytes()),
        files={
            k: sha((HERE / k).read_bytes())
            for k in ("bargain_probe.py", "bargain_report.py")
        },
    )


def verify(out=PUBLIC):
    handoff_report.verify()
    h = json.loads((out / "evidence.json").read_bytes())
    meta = h.pop("tables")
    require(
        h == pins()
        and [t[0] for t in meta] == ["receipts.csv.gz", "plans.csv", "pairs.csv"]
        and all(
            sha((out / t).read_bytes()) == s and len(data(out / t)) == n
            for t, n, s in meta
        ),
        "bad evidence",
    )
    records = iter(data(out / meta[0][0]))

    def get(k):
        x = next(records, None)
        require(
            x and x["key"] == k and x["stamp"] == digest(json.loads(x["payload"])),
            "record order",
        )
        return json.loads(x["payload"])

    rows, matched = compare(get)
    require(next(records, None) is None and meta[0][1] == 512, "wrong replay count")
    for (name, _, _), table in zip(meta[1:], (rows, matched), strict=True):
        require(
            data(out / name) == [{k: str(v) for k, v in z.items()} for z in table],
            "wrong comparison",
        )
    return rows


def emit(root, out):
    require(
        not root.resolve().is_relative_to(ROOT.resolve())
        and not out.resolve().is_relative_to(ROOT.resolve())
        and not out.exists(),
        "external",
    )
    require(bargain_probe.build(root).name == CODE, "changed code")
    records = []

    def get(key):
        source = (root / "parley" / (key + ".json")).read_bytes()
        v = json.loads(source)
        require(
            encode(v) == source and b"/home/" not in source and b"/tmp/" not in source,
            "unsafe path",
        )
        records.append(dict(key=key, stamp=digest(v), payload=source.decode()))
        return v

    rows, matched = compare(get)
    out.mkdir(parents=True)
    h = pins() | dict(
        tables=[
            save(out, "receipts", records, compress=True),
            save(out, "plans", rows),
            save(out, "pairs", matched),
        ]
    )
    (out / "evidence.json").write_text(json.dumps(h, sort_keys=True, indent=2) + "\n")
    print(len(verify(out)))


if __name__ == "__main__":
    if len(sys.argv) == 1:
        verify()
    else:
        emit(*map(Path, sys.argv[1:]))
