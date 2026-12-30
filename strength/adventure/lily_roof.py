"""Check the separate T11 roof route, only where the original crew did not open a door."""

import json
from pathlib import Path

from strength.adventure import lily_roles
from strength.adventure.chain_catalog import require
from strength.adventure.live_pilot import ROOT
from strength.adventure.validation import digest, encode
from strength.physical_workers import Job, run_jobs

if __package__:
    from . import lily_rights as access
else:
    import lily_rights as access

HERE = Path(__file__).parent


def run(people, volume, doses, out, n, *, ids=None, complete=False):
    require(
        type(n) is int
        and 1 <= n <= 16
        and not out.exists()
        and not any(
            x.resolve().is_relative_to(ROOT.resolve())
            for x in (people, volume, doses, out)
        ),
        "external files only",
    )
    cards, _ = access.grants(people, volume)
    schedule = list(range(570)) if ids is None else ids
    require(
        len(set(schedule)) == len(schedule) > 0
        and all(type(i) is int and 0 <= i < 570 for i in schedule),
        "incorrect roster",
    )
    contract = doses / "contracts"
    require(
        digest(json.loads(contract.read_bytes()))
        == json.loads(
            (
                lily_roles.sim.race.sim.contact.previous.old.PUBLIC / "evidence.json"
            ).read_bytes()
        )["assignments"],
        "unknown cantrips",
    )
    main, driver = access.prepare(out)
    (out / "grants").write_bytes(encode(cards))
    jobs = []
    for mode in lily_roles.policy.MODES:
        for i in range(0, len(schedule), 20):
            group = mode + str(i)
            jobs.append(
                Job(
                    group,
                    [
                        "node",
                        str(HERE / "lily_stranded.mjs"),
                        str(volume),
                        str(people / "party.json"),
                        str(main),
                        str(driver),
                        str(contract),
                        json.dumps(schedule[i : i + 20]),
                        mode,
                        "all" if complete else "limited",
                        str(out / (group + ".part")),
                    ],
                    timeout=720,
                )
            )
    for q in run_jobs(jobs, n):
        require(
            not q.error and not q.timed_out and q.exitcode == 0,
            q.key + " " + q.stderr.decode()[-900:],
        )
