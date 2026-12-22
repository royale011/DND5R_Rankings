"""One limited 1B counterfactual: a witnessed burst can change *later* spending."""

import json
import os
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from . import slot_evidence as audit
from . import slot_trials as trials
from .chain_catalog import require
from .continuity_edition import install, opened, seal
from .validation import digest


def build(root):
    origin = root / "engines/1B"
    version = json.loads((origin / "manifest.json").read_bytes())["regular"][1]
    files = opened(origin / version)
    install(
        files,
        "adventure/fungi_turns.mjs",
        [
            (
                "  const allocation=resourceDecisions();",
                "  const allocation=resourceDecisions();let warning=null;",
            ),
            (
                "      const targets=victims().filter(t=>near(t.xy,r.xy));",
                """      if(!warning&&able(day.party[0])&&!threshold(pc[0])&&near(pc[0],r.xy,60)){
        warning={at:frame.now,round:frame.boundary.round,distance:gap(pc[0],r.xy),witness:ids[0],source:r.id,prior:allocation.ledger().choices.length};
      }
      const targets=victims().filter(t=>near(t.xy,r.xy));""",
            ),
            (
                "round:frame.boundary.round,range:gap(v.point,foe.point),stage:",
                "round:frame.boundary.round,warning,range:gap(v.point,foe.point),stage:",
            ),
        ],
    )
    install(
        files,
        "adventure/slot_reaction.mjs",
        [
            (
                "const answer=response(plan,a.slots,cantrip,target,people,carrier);",
                """const adjust=t.warning&&t.kind==='Fume Drake'&&people.length;
    const answer=response(adjust?'two':plan,a.slots,cantrip,target,people,carrier);""",
            )
        ],
    )
    return seal(root / "observed", files)


def select(root):
    for q in trials.queries("1B"):
        if q["key"] != "regular":
            continue
        raw = trials.readout(trials.workpath(root, "1B", False), q)
        current = raw["rows"][raw["reuse"].get("press", "press")]
        if any(
            t["kind"] == "Fume Drake"
            and audit.reason("press", t) in ("pressure", "rescue")
            for t in current["budget"]["choices"]
        ):
            yield q, current


def script():
    return (
        trials.driver().decode().split("// One immutable case")[0]
        + """
process.env.ADVENTURE_RESERVE='press';
for(const {where,...q} of JSON.parse(raw)){
 const x=await runCave(q);
 writeFileSync(where,gzipSync(JSON.stringify({input:q,observation:x,rankEligible:false,edition:folder.split('/').at(-1)})),{flag:'wx'});
}
"""
    )


def launch(root, n):
    area = root / "observed"
    require(
        not root.resolve().is_relative_to(trials.ROOT.resolve()) and 1 <= n <= 16,
        "external only",
    )
    area.mkdir(exist_ok=True)
    parent = build(root)
    driver = area / "study.mjs"
    if not driver.exists():
        driver.write_text(script())
    require(driver.read_text() == script(), "foreign study")
    items = []
    for q, _ in select(root):
        name = area / (digest(q) + ".gz")
        if not name.exists():
            items.append(dict(q, where=str(name) + ".raw"))

    def run(batch):
        result = subprocess.run(
            [
                "node",
                "--v8-pool-size=1",
                str(driver),
                str(parent),
                "1B",
                json.dumps(batch),
            ],
            env=dict(os.environ, DRAW_RULE="separate", DRAW_CHECK="clean"),
            check=False,
            capture_output=True,
            timeout=200,
        )
        if result.returncode:
            raise ValueError(result.stderr.decode()[:1220])
        for q in batch:
            p = Path(q["where"])
            p.rename(p.with_suffix(""))

    print("candidate", len(items), flush=True)
    with ThreadPoolExecutor(max_workers=n) as pool:
        for i, _ in enumerate(
            pool.map(run, [items[j : j + 5] for j in range(0, len(items), 5)])
        ):
            if i % 20 == 0:
                print("studied", 5 * (i + 1), flush=True)
    print("studied all", flush=True)


if __name__ == "__main__":
    launch(Path(sys.argv[1]), int(sys.argv[2]))


def check(root):
    """Validate every changed choice; an unseen or late burst grants nothing."""
    where = root / "observed"
    code = build(root).name
    require((where / "study.mjs").read_text() == script(), "unchecked observer")
    for q, prior in select(root):
        raw = trials.readout(where, q)
        require(raw["edition"] == code, "changed warning")
        current = raw["observation"]
        audit.town.archive.verify_words(q, "separate", current["words"])
        audit.verify_cost(q, "witness", current)
        labels = current["budget"]["choices"]
        first = None
        seen = None
        for i, step in enumerate(labels):
            witness = step.get("warning")
            if witness:
                require(
                    (not seen or witness == seen)
                    and witness["at"] <= step["at"]
                    and witness["round"] <= step["round"]
                    and witness["witness"] == "wizard"
                    and witness["source"].startswith("drake-")
                    and witness["distance"] <= 60
                    and i >= witness["prior"]
                    and witness["source"] != step["target"],
                    "unseen burst",
                )
                seen = witness
            else:
                require(seen is None, "forgot warning")
            if first is None:
                original = prior["budget"]["choices"][i]
                require(
                    all(
                        original[k] == v
                        for k, v in step.items()
                        if k not in ("warning", "spell", "reason")
                    ),
                    "changed prior observation",
                )
                if original["spell"] != step["spell"]:
                    require(
                        witness
                        and step["kind"] == "Fume Drake"
                        and step["adjacent"]
                        and step["spell"] == "Ray of Frost",
                        "unqualified exception",
                    )
                    first = i
        if first is None:
            # Each module address is part of the native audit. Check the
            # complete outcome, all draws, decisions, and payment traces.
            require(
                all(
                    current[k] == prior[k]
                    for k in current
                    if k not in ("tape", "budget")
                )
                and current["budget"]["payments"] == prior["budget"]["payments"]
                and len(labels) == len(prior["budget"]["choices"]),
                "other intervention",
            )
        earlier, m = audit.outcome(q, prior)
        result, n = audit.outcome(q, current)
        yield {
            "seed": q["seed"],
            "block": q["block"],
            "geometry": q["geometry"],
            "policy": q["policy"],
            "armor": int(q["armor"]),
            "warning": int(bool(seen)),
            "changed": int(first is not None),
            "step": first if first is not None else "",
            "before": earlier,
            "after": result,
            "oldGift": m["gift"],
            "newGift": n["gift"],
            "oldFalls": m["othersDown"],
            "newFalls": n["othersDown"],
            "oldDeath": earlier[1:].count("D"),
            "newDeath": result[1:].count("D"),
            "original": prior["tape"],
            "tape": current["tape"],
        }
