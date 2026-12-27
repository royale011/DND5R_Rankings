"""Morning windows and voluntary short rests. No assigned frequency."""

import json
from pathlib import Path

from strength.adventure import lily_rights, lily_roles
from strength.adventure.chain_catalog import require
from strength.adventure.live_pilot import ROOT
from strength.adventure.validation import digest, encode
from strength.physical_workers import Job, run_jobs

if __package__:
    from . import lily_forecast as sim
else:
    import lily_forecast as sim

HERE = Path(__file__).parent
CHOICES = (
    "guard",
    "normalBreak",
    "middle",
    "highOnly",
    "multiple",
    "hunt",
    "once",
    "singleUse",
    "low",
    "high",
    "mirror",
    "reverse",
    "late",
)


def run(people, volume, doses, out, n, reps=16):
    require(
        type(n) is int
        and 1 <= n <= 16
        and reps in (1, 16)
        and not out.exists()
        and not any(
            t.resolve().is_relative_to(ROOT.resolve())
            for t in (people, volume, doses, out)
        ),
        "new external workspace only",
    )
    manifest, _ = lily_rights.grants(people, volume)
    contract = doses / "contracts"
    require(
        digest(json.loads(contract.read_bytes()))
        == json.loads(
            (
                lily_roles.sim.race.sim.contact.previous.old.PUBLIC / "evidence.json"
            ).read_bytes()
        )["assignments"],
        "spell choices",
    )
    game, driver = sim.prepare(out)
    patch = lily_rights.prior.sim.race.sim.patch
    patch(
        game,
        [
            (
                "import {incoming,focus}",
                "import {reserve} from './lily_morning.mjs';\nimport {incoming,focus}",
            ),
            (
                "  if (!terms(c,out,conditions))",
                "  if(!reserve(c,out,conditions.forecast.delay)){out.limited=0;return end('time-lost');}\n  if (!terms(c,out,conditions))",
            ),
        ],
    )
    (game.parent / "lily_morning.mjs").write_bytes(
        (HERE / "lily_morning.mjs").read_bytes()
    )
    d = out / "extension.mjs"
    d.write_text(
        (sim.HERE / "lily_forecast.mjs")
        .read_text()
        .replace("from './lily_", "from '" + sim.HERE.as_uri() + "/lily_")
    )
    patch(
        d,
        [
            (
                "const profiles = ['none', ...JSON.parse(list)]",
                "const profiles=['guard',...JSON.parse(list)]",
            ),
            ("  n: 0,", "  waits:0,added:0,late:0,delays:0,n:0,"),
            (
                "  const [root, p, src,",
                "  const {settings}=await import('./scene/lily_morning.mjs');\n  const [root, p, src,",
            ),
            (
                "forecast = new Foresight(seed, holder, arm);",
                "forecast=new Foresight(seed,holder,settings[arm].style);forecast.delay=arm;",
            ),
            (
                "                n: 1,",
                "                waits:ep.intro.waits,added:ep.intro.added,late:Number(ep.intro.missed),delays:Number(ep.intro.waits>0),n:1,",
            ),
            ("if (arm === 'none') no[k] = result;", "if(arm==='guard')no[k]=result;"),
        ],
    )
    (out / "grants").write_bytes(encode(manifest))
    i = next(
        j
        for j, t in enumerate(lily_roles.identities()[0])
        if t["identity"] == sim.WITCH
    )
    jobs = []
    for mode in lily_roles.policy.MODES:
        for j in range(1, len(CHOICES), 2):
            tag = mode + str(j)
            jobs.append(
                Job(
                    tag,
                    [
                        "node",
                        str(d),
                        str(volume),
                        str(people / "party.json"),
                        str(game),
                        str(driver),
                        str(contract),
                        str(i),
                        mode,
                        "warlock",
                        json.dumps(CHOICES[j : j + 2]),
                        str(reps),
                        str(out / (tag + ".part")),
                    ],
                    timeout=600,
                )
            )
    for t in run_jobs(jobs, n):
        require(
            not t.error and t.exitcode == 0 and not t.timed_out,
            t.key + " " + t.stderr.decode()[-720:],
        )
