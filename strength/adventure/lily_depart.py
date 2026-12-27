"""Recreate T17 in the original engine. The large checkpoint shards stay outside the repository."""

import json
from pathlib import Path

from strength.adventure import lily_mind as sim
from strength.adventure.chain_catalog import require
from strength.adventure.live_pilot import ROOT
from strength.adventure.validation import digest
from strength.physical_workers import Job, run_jobs

HERE = Path(__file__).parent


def prepare(out):
    game = sim.prepare(out)
    driver = out / "driver.mjs"
    driver.write_text(
        (sim.HERE / "lily_fighter.mjs")
        .read_text()
        .replace("from './lily_", "from '" + sim.HERE.as_uri() + "/lily_")
    )
    sim.race.sim.patch(
        driver, [("const row = () => ({", "export const row = () => ({")]
    )
    sim.race.sim.patch(
        game.parent / "lily_panel.mjs",
        [
            (
                "return { ...res, seen: seen.seen,",
                "return { ...res, songs:who.present.map(a=>a&&a.inspired>0&&a.expires>who.now?[a.inspired,a.expires]:[0,0]),seen: seen.seen,",
            )
        ],
    )
    return game, driver


def run(people, volume, doses, out, n, ids=None, times=16):
    ids = list(range(570)) if ids is None else ids
    require(
        type(n) is int
        and 1 <= n <= 16
        and not out.exists()
        and not any(
            q.resolve().is_relative_to(ROOT.resolve())
            for q in (people, volume, doses, out)
        ),
        "new external work",
    )
    require(
        len(ids) == len(set(ids)) > 0
        and all(type(i) is int and 0 <= i < 570 for i in ids)
        and type(times) is int
        and 1 <= times <= 16,
        "bad sample",
    )
    old = sim.race.sim.contact.previous.old
    roster = old.old.roster
    require(
        roster.signature(volume, roster.hands.lily_people.load(people))
        == roster.audit(),
        "unknown team",
    )
    contract = doses / "contracts"
    require(
        digest(json.loads(contract.read_bytes()))
        == json.loads((old.PUBLIC / "evidence.json").read_bytes())["assignments"],
        "changed spells",
    )
    game, driver = prepare(out)
    jobs = []
    for mode in sim.race.clock.policy.MODES:
        (out / mode).mkdir()
        for j in range(0, len(ids), 4):
            part = ids[j : j + 4]
            jobs.append(
                Job(
                    mode + str(j),
                    [
                        "node",
                        str(HERE / "lily_depart.mjs"),
                        str(volume),
                        str(people / "party.json"),
                        str(game),
                        str(driver),
                        str(contract),
                        json.dumps(part),
                        mode,
                        str(times),
                        str(out / mode),
                    ],
                    timeout=600,
                )
            )
    for t in run_jobs(jobs, n):
        require(
            t.exitcode == 0 and not t.error and not t.timed_out,
            t.key + " " + t.stderr.decode()[-725:],
        )
