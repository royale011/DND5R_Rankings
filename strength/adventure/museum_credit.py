"""An achieved 1C delivery survives a still-open pursuit. Keep the parent archive immutable."""

import json
import sys
from pathlib import Path

from strength.physical_workers import Job, run_jobs
from strength.storage import ROOT

from . import museum_signal_report as prior
from . import museum_sill
from .captive_report import data
from .chain_catalog import require
from .continuity_edition import opened, seal
from .convoy_edition import change
from .doomvault_approach_rules import bind_live_objectives
from .validation import digest, encode

HERE = Path(__file__).parent


def bind(parent):
    f = opened(parent)
    f["objectives.mjs"] = bind_live_objectives(f["objectives.mjs"])
    change(
        f,
        "museum.mjs",
        [
            (
                "import {evaluateObjectives}",
                "import {evaluateObjectives,observeApproachObjectives}",
            ),
            (
                "export function openMuseum(",
                (HERE / "museum_credit.js.inc").read_text()
                + "\nexport function openMuseum(",
            ),
            (
                "      goals:evaluateObjectives(session,bound),",
                """      awarded:credited(session,bound,evaluateObjectives(session,bound),
            watchRules.sight.some(e=>e[1]==='interior-pending')||!!encounter),
      goals:evaluateObjectives(session,bound),""",
            ),
        ],
    )
    return f


def build(root):
    parent = museum_sill.build(root)
    require(parent.name == prior.SILL, "changed window")
    return seal(root / "museum-code", bind(parent))


def driver():
    s = museum_sill.driver()
    require(s.count(" const info={q,phase:") == 1, "missing observer")
    return s.replace(
        " const info={q,phase:",
        """ const actual=r.events.find(e=>e.id===r.awarded.event);
 const witness=actual?[actual.at,actual.actorId,actual.adapterId,actual.type]:null;
 const info={q,witness,awarded:r.awarded,phase:""",
    )


def former():
    for r in data(prior.PUBLIC / "native.csv.gz"):
        if r["group"] == "sill":
            v = json.loads(r["payload"])
            require(
                r["stamp"] == digest(v)
                and r["key"] == digest(v["q"])
                and v["edition"] == prior.SILL,
                "old control drift",
            )
            yield v


def execute(root, n, code, label, script, options):
    require(
        1 <= n <= 16 and not root.resolve().is_relative_to(ROOT.resolve()),
        "external work required",
    )
    path = root / (label + ".mjs")
    if not path.exists():
        path.write_text(script)
    require(path.read_text() == script, "stale driver")
    out = root / label
    out.mkdir(exist_ok=True)
    stamp = digest(script)
    queue = []
    for q in options:
        file = out / (digest(q) + ".json")
        if not file.exists():
            queue.append(q)
            continue
        v = json.loads(file.read_bytes())
        require(
            v["q"] == q and v["edition"] == code.name and v["driver"] == stamp,
            "stale case",
        )
    print(label, code.name, len(queue), flush=True)
    size = 4
    jobs = [
        Job(
            str(i),
            ["node", str(path), str(code), json.dumps(queue[i : i + size])],
            timeout=180,
        )
        for i in range(0, len(queue), size)
    ]
    for j in range(0, len(jobs), n * 3):
        for r in run_jobs(jobs[j : j + n * 3], n):
            if r.error or r.exitcode or r.timed_out or r.stdout_truncated:
                raise ValueError((r.key, r.stderr[:1100]))
            group = [json.loads(t) for t in r.stdout.splitlines()]
            require(
                [v["q"] for v in group] == queue[int(r.key) : int(r.key) + size],
                "batch alignment",
            )
            for v in group:
                with (out / (digest(v["q"]) + ".json")).open("xb") as dst:
                    dst.write(encode(v | dict(edition=code.name, driver=stamp)))


def verify(old, v):
    require(v["q"] == old["q"] and v["rankEligible"] is False, "wrong replay")
    for k in old.keys() - {"stamp", "driver", "edition"}:
        require(old[k] == v[k], "window replay drift " + k)
    points = v["awarded"]
    paid = old["receipt"]
    require(
        points["rankEligible"] is False
        and points["handoff"] == (75 if paid else None)
        and points["free"] is None
        and points["total"] is None
        and (points["event"] is not None) == paid
        and v["witness"]
        == ([7572, v["route"]["courier"], "receipt", "completion"] if paid else None),
        "unearned credit",
    )


if __name__ == "__main__":
    root = Path(sys.argv[1])
    rows = list(former())
    execute(
        root, int(sys.argv[2]), build(root), "credit", driver(), [v["q"] for v in rows]
    )
    for old in rows:
        verify(
            old,
            json.loads((root / "credit" / (digest(old["q"]) + ".json")).read_bytes()),
        )
    print("verified", len(rows), sum(v["receipt"] for v in rows))
