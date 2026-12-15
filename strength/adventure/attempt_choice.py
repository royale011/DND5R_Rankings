"""Spend one already available Magic action before a voluntary departure."""

import argparse
import json
from pathlib import Path

from . import attempt_follow as follow
from . import attempt_trials as first
from . import stone_days as driver
from .aid_edition import seal
from .cove_eye_edition import install
from .field_profiles import require
from .harbor_trials import clone
from .live_pilot import HERE, ROOT, sha, write
from .validation import digest, encode, verify_bundle

ORDERS = (("courier", 6), ("fetch", 18))


def chosen(q):
    s = q["world"]["situation"]
    return s["strategy"] == "recover" and (s["rescue"], s["delay"]) in ORDERS


def bind(body):
    # Only the offer list and the existing withdrawal decision determine
    # whether to pull. No initiative lookahead, target HP or hidden cargo.
    install(
        body,
        "contest_day.mjs",
        [
            ("const boundaries=[];", "const boundaries=[]; let deferred=null;"),
            (
                """          flee = true;
          return ticket;""",
                """          const pull = v.attempts.find(d=>d.adapterId==='draw-sapphire');
          if (strategy==='recover' && id===pilot && pull && !deferred) {
            deferred={at:clock(),id,passenger:friend.id,feet:b.distance(u,friend),
              rank:ticket.rank,source:reach.report().hand.id,index:b.reveal().tape.length};
            return pull;
          }
          flee = true;
          return ticket;""",
            ),
            (
                "checkpoints:()=>structuredClone({boundaries,examined:aid.examined})",
                "checkpoints:()=>structuredClone({boundaries,examined:aid.examined,deferred})",
            ),
        ],
    )


def label():
    return {
        "parent": follow.label(),
        "orders": list(map(list, ORDERS)),
        "code": sha((HERE / "attempt_choice.py").read_bytes()),
        "rankEligible": False,
    }


def run(work, dest, workers):
    require(
        not dest.is_relative_to(ROOT)
        and not dest.is_relative_to(work)
        and not (dest / "sealed.json").exists(),
        "isolated choice study required",
    )
    original = follow.original(work)
    specs = []
    dest.mkdir(parents=True, exist_ok=True)
    for (mode, control), (uid, native, jobs, _rows) in original.items():
        clone(work, dest, native)
        body = first.parent.reach_edition.load(work / uid)
        follow.corrected(body)
        bind(body)
        program = seal(dest, body)
        batch = [q for q in jobs if chosen(q)]
        require(len(batch) == 192 * len(ORDERS), "subset drift")
        pins = []
        for i in range(0, len(batch), 64):
            requests = batch[i : i + 64]
            file = dest / f"{program.name}-{i}.json"
            if not file.exists():
                result = driver.jobs(
                    [*driver.NODE, str(program / "contest_observer.mjs")],
                    requests,
                    workers,
                    2 if control else 1,
                )
                write(file, encode([digest(requests), digest(result), result]))
            k, pin, rows = json.loads(file.read_bytes())
            require(
                digest(requests) == k
                and digest(rows) == pin
                and len(rows) == len(requests),
                "different choice batch",
            )
            pins.append(pin)
            print(
                mode,
                control,
                i + len(requests),
                sum(bool(r["stopEvidence"]["deferred"]) for r in rows),
                flush=True,
            )
        verify_bundle(program, program.name)
        specs.append([mode, control, uid, program.name, pins])
    write(dest / "sealed.json", encode([digest(label()), specs]))


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("work", type=Path)
    p.add_argument("dest", type=Path)
    p.add_argument("--workers", type=int, default=1)
    a = p.parse_args()
    run(a.work.resolve(), a.dest.resolve(), a.workers)
