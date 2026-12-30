"""Same visible opening, same deadline. Does ending the delay decouple the two targets?"""

import gzip
import json
import sys
from pathlib import Path

from strength.storage import ROOT

from . import grid_policy as grid
from . import recontact_trials as trial
from . import recontact_watch as watch
from .chain_catalog import require
from .validation import digest, encode, verify_bundle

DELAYS = {"now": 0, "one": 1}


def questions(who, gate):
    return [
        {**q, "gate": gate, "hold": DELAYS[gate]}
        for batch in ("prior", "repeat")
        for q in trial.questions(who, batch)
        if q["hand"] == "current" and not q.get("arrangement") and not q["openCover"]
    ]


def run(root, out, n, gate="now"):
    require(
        not out.resolve().is_relative_to(ROOT)
        and not out.exists()
        and not root.resolve().is_relative_to(ROOT),
        "external workspace",
    )
    out.mkdir()
    program = trial.driver(out)
    for who, actor in trial.entry.actors(root).items():
        rows = trial.entry.outer.core.prior.field.execute(program, actor, questions(who, gate), n)
        verify_bundle(actor, actor.name)
        (out / (who + ".json.gz")).write_bytes(gzip.compress(encode(rows), mtime=0))
        print(who, digest(rows), flush=True)
    verify_bundle(program.parent, program.parent.name)


def audit(early, conventional, tables, gate):
    checks = {m: {} for m in grid.MODES}
    hashes = {}
    for who in trial.entry.outer.SUBJECTS:
        prev = {}
        for batch in ("prior", "repeat"):
            data = json.loads(gzip.decompress((conventional / (who + "-" + batch + ".json.gz")).read_bytes()))
            for b in data:
                p = b["q"]
                if p["hand"] == "current" and not p.get("arrangement") and not p["openCover"]:
                    prev[p["seed"], p["grid"]] = (batch, b)
        rows = json.loads(gzip.decompress((early / (who + ".json.gz")).read_bytes()))
        hashes[who] = digest(rows)
        require([v["q"] for v in rows] == questions(who, gate), "different arrival")
        for b in rows:
            p = b["q"]
            m = p["grid"]
            s = p["seed"]
            name, old = prev.pop((s, m))
            require(
                {**old["q"], "gate": gate, "hold": DELAYS[gate]} == p
                and b["prefix"]["response"]["volley"] == old["prefix"]["response"]["volley"]
                and b["prefix"]["at"] == old["prefix"]["at"]
                and b.get("begin") == old.get("begin"),
                "changed before door",
            )
            watch.validate(b)
            checks[m][who, s] = b
            for stage, current in (("two", old), (gate, b)):
                if gate == "one" and stage == "two":
                    continue
                masks, _ = watch.judge(current)
                tables["entry"].append(
                    {
                        "sample": name,
                        "who": who,
                        "seed": s,
                        "mode": m,
                        "gate": stage,
                        "loss": int("loss" in current["prefix"]["response"]),
                        **masks,
                    }
                )
        require(not prev, "missing gate")
    return {"raw": hashes, "grid": grid.choose(checks, watch.check_lane)}


if __name__ == "__main__":
    run(Path(sys.argv[1]), Path(sys.argv[2]), int(sys.argv[3]), *sys.argv[4:])
