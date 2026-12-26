"""Reconstruct the information set before selecting the actor, separately for both sides."""

import json
import subprocess
from functools import lru_cache
from itertools import product
from pathlib import Path

from . import convoy_policy as policy
from . import convoy_runs as trial
from . import priority_audit as a
from . import priority_report as prior
from .chain_catalog import require
from .ritual_trials import load
from .validation import digest, verify_bundle

j = a.j
PEOPLE = trial.ed.PEOPLE
BLOCKS = a.runs.BLOCKS
SIDES = a.SIDES
MODES = j.grid.MODES
HERE = Path(__file__).parent


@lru_cache(maxsize=4)
def sheet(clock, level, side):
    code = load(clock, "pursue-links")["main" if side == "full" else str(level)]
    folder = clock / "programs" / code
    verify_bundle(folder, code)
    request = next(t for t in j.run.cases(side, "pursue", None) if t["level"] == level)
    script = """
      const {openAmbush}=await import(process.argv[1]+'/ambush.mjs');
      const {begin}=await import(process.argv[1]+'/well_dice.mjs');
      const q=JSON.parse(process.argv[2]);begin(q.seed,'event');
      const t=openAmbush({level:q.level,seed:q.seed,deal:q});
      console.log(JSON.stringify(Object.fromEntries(t.party.actors.map(({id,actor:a})=>[id,{
        kind:a.p.cls,first:a.p.stat[1],save:a.p.save[1],hp:a.p.hp,armor:a.p.ac,
        perception:a.p.mod.Perception,persuasion:a.p.mod.Persuasion,stealth:a.p.mod.Stealth,
        missile:a.prepared.has("Magic Missile"),word:a.prepared.has("Healing Word")
      }]))));
    """
    data = json.loads(
        subprocess.check_output(
            [
                "node",
                "--v8-pool-size=1",
                "--input-type=module",
                "-e",
                script,
                str(folder / "adventure"),
                json.dumps(request),
            ]
        )
    )
    require(
        tuple(data) == PEOPLE and data["wizard"]["kind"] == ("Wizard" if side == "full" else "Ref"),
        "different seats",
    )
    return data


@lru_cache(maxsize=4)
def observations(old, new, source, side):
    source_data = old / "day/probe" if source == "archive" else new / "hold"
    values = load(source_data, side if source == "archive" else "probe-" + side)
    refs = json.loads(((j.PUBLIC if source == "archive" else prior.PUBLIC) / "evidence.json").read_bytes())
    require(
        (refs["runs"]["probe/" + side] if source == "archive" else refs["raw"]["probe-" + side])
        == [len(values), digest(values)],
        "unbound snapshot",
    )
    indexed = {a.addr(x): x for x in values}
    require(len(indexed) == len(values) == 1024, "incomplete")
    return indexed


def decisions(snapshot, sheet):
    if not snapshot["won"]:
        return {k: ("lost", "road") for k in policy.MODES}
    # End the first choice before making any request for post-rest facts.
    pre = snapshot["pre"]
    first = j.audit.independently(pre, "unknown", "regular")
    if first == "deliver":
        return {k: ("deliver", "restFirst") for k in policy.MODES}
    require(first == "short", "unexpected immediate threat")
    state = policy.brief(snapshot["rested"], sheet)
    base = j.audit.independently(snapshot["rested"], "unknown", "regular")
    return {mode: policy.decide(state, base, mode) for mode in policy.MODES}


def build(old, new):
    meta = a.runs.gate.public()
    prior.public()
    require(load(old / "clock", "pursue-links") == meta["clock"]["pursue"], "unreviewed profiles")
    result = []
    for src, side, lv in product(BLOCKS, SIDES, (1, 2)):
        current = sheet(old / "clock", lv, side)
        for key, o in observations(old, new, src, side).items():
            if key[0] != lv:
                continue
            labels = decisions(o, current)
            if o["won"]:
                require(labels["noSplit"][0] == j.audit.declared(o)["regular", "unknown"], "reference drift")
            seen = o.get("pre", {})
            pre = seen and j.audit.independently(seen, "unknown", "regular") == "short"
            post = o["rested"] if pre else {}
            row = {
                "source": src,
                "level": lv,
                "grid": key[2],
                "side": side,
                "seed": key[1],
                "won": int(o["won"]),
                "located": int(bool(seen.get("location"))),
                "trail": int(bool(seen.get("dragged"))),
                "guide": int(bool(seen.get("volunteer"))),
                "observedAt": post.get("at"),
                "snapshot": digest(o),
            }
            for policy_id, (arm, reason) in labels.items():
                row[policy_id] = arm
                row[policy_id + "Reason"] = reason
            for i, v in enumerate(PEOPLE):
                p = post["members"][i] if post else None
                if p:
                    require(p["id"] == v and (not p["word"] or current[v]["word"]), "unavailable rescue")
                row.update(
                    {
                        v + "_hp": p["hp"] if p else None,
                        v + "_hd": p["hd"] if p else None,
                        v + "_slots": sum(p["slots"]) if p else None,
                        v + "_kit": p["kit"] if p else None,
                        v + "_heal": int(bool(p["word"])) if p else None,
                    }
                )
            result.append(row)
    return result


if __name__ == "__main__":
    import sys
    from collections import Counter

    out = build(Path(sys.argv[1]), Path(sys.argv[2]))
    for lv, s in product((1, 2), SIDES):
        data = [r for r in out if r["level"] == lv and r["side"] == s and r["grid"] == "square"]
        print(lv, s, Counter(r["regular"] for r in data), Counter(r["regularReason"] for r in data))
