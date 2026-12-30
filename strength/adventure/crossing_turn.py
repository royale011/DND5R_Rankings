"""At the visible bars, pay for moving to cover on the same turn. No extra turn on arrival."""

import gzip
import json
import sys
from pathlib import Path

from strength.adventure.chain_catalog import require
from strength.adventure.continuity_edition import opened, seal
from strength.adventure.convoy_edition import change
from strength.adventure.live_pilot import ROOT
from strength.adventure.validation import encode
from strength.physical_workers import Job, run_jobs

if __package__:
    from . import foyer_return as prior
else:
    import foyer_return as prior


def build(root):
    original = prior.build(root)
    require(
        original.name
        == "f8ba3861d5b2e0f7a7a6f1688b374c4f2c4c5b904318df43ad7275b2d0e27f91",
        "other plan",
    )
    payload = opened(original)
    change(
        payload,
        prior.pantry_trial.TURN,
        [
            (
                "   if(target==='camp'){\n    if(['secret'",
                """   // A predeclared response to bars, not to a particular monster or DC.
   const crossing=corridor===west&&r.node==='falseHoard'&&target==='portWest';
   const withdraw=corridor===west&&r.node==='lowerNorth'&&target==='camp';
   if((crossing||withdraw)&&!frame.main&&budget===currentSpeed(r)&&budget===30&&
         distance(r.xy,geometry.points[r.node])<EPS){
      const start=[...r.xy], end=crossing?'lowerNorth':'falseHoard';
      own(r,'cross the east edge',ref('Dash'),()=>{
        const speed=currentSpeed(r);
        navigate(r,['portWest',end],budget+speed);
        return {start,end,base:budget,extra:speed,finish:[...r.xy],active:able(r.actor),hidden:r.hidden};
      });
      return true;
   }
   if(target==='camp'){
    if(['secret'""",
            )
        ],
    )
    return seal(root / "units", payload)


def driver(root):
    old = prior.driver(root)
    entry = "'workroom','change course'"
    require(old.count(entry) == 1, "history shifted")
    return old.replace(entry, "'workroom','cross the east edge','change course'")


def execute(out, n):
    require(
        1 <= n <= 16
        and not out.resolve().is_relative_to(ROOT.resolve())
        and not out.exists(),
        "external",
    )
    out.mkdir()
    program = build(out)
    print(program.name, flush=True)
    path = out / "dash.mjs"
    path.write_text(driver(out))
    items = []
    for t in prior.pantry_trial.road_probe.subjects("probe"):
        code = "dash-" + str(t["q"]["seed"]) + "-" + t["q"]["scenario"]["variant"]
        items.append(
            Job(
                code,
                ["node", "--v8-pool-size=1", str(path), str(program), json.dumps(t)],
                env={
                    "D33_APPROACH": "west",
                    "D33_RECONSIDER": "undisturbed",
                    "D33_LATCH": "ordinary",
                    "UV_THREADPOOL_SIZE": "1",
                    "CONTACT_CONTROL": "continue",
                },
                timeout=720,
            )
        )
    require(len(items) == 16, "missing openings")
    for j in range(0, len(items), n):
        for result in run_jobs(items[j : j + n], n):
            require(
                not (
                    result.exitcode
                    or result.error
                    or result.stdout_truncated
                    or result.timed_out
                ),
                str(result.stderr[-657:]),
            )
            (out / (result.key + ".json")).write_bytes(
                encode(json.loads(gzip.decompress(result.stdout)))
            )


if __name__ == "__main__":
    execute(Path(sys.argv[1]), int(sys.argv[2]))
