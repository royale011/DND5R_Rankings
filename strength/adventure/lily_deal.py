"""Stratified, paired level-five openings. No conditional receipt can issue a grade."""

import json
from collections import defaultdict
from itertools import product
from pathlib import Path

from strength.adventure import lily_forecast as sim
from strength.adventure import lily_rights, lily_roles
from strength.adventure.chain_catalog import require
from strength.adventure.validation import digest, encode
from strength.physical_workers import Job, run_jobs

HERE = Path(__file__).parent


def run(
    people,
    volume,
    doses,
    out,
    n,
    *,
    focus=None,
    seed=53000000,
    limit=48,
    sets=1,
    overlay=None,
):
    require(
        type(n) is int
        and 1 <= n <= 16
        and not out.exists()
        and not any(
            t.resolve().is_relative_to(sim.ROOT.resolve())
            for t in (people, volume, doses, out)
        ),
        "new external workspace only",
    )
    require(
        seed in (53000000, 56000000) and 1 <= limit <= 64 and sets in (1, 16), "cohort"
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
    plan = json.loads((volume / "engines.json").read_bytes())
    packet = json.loads((people / "party.json").read_bytes())
    batches = defaultdict(list)
    for i, row in enumerate(packet["rows"]):
        if focus is None or i in focus:
            batches[tuple(plan[i])].append((i, len(row[3])))
    require(
        len(packet["rows"]) == 570
        and len(packet["teams"]) == 286
        and sum(len(r[3]) for r in packet["rows"]) == 2278,
        "starting profiles",
    )
    game, driver = sim.prepare(out)
    script = HERE / "lily_deal.mjs"
    if overlay is not None:
        # The sources and spells above are checked before deriving any control.
        volume, script = overlay(volume, script, out)
        require(
            all(p.resolve().is_relative_to(out.resolve()) for p in (volume, script)),
            "derived trial only",
        )
    (out / "grants").write_bytes(encode(manifest))
    orders = []
    for blocks in batches.values():
        group = []
        total = 0
        for i, weight in blocks:
            if group and total + weight > limit:
                orders.append((total, group))
                group = []
                total = 0
            group.append(i)
            total += weight
        if group:
            orders.append((total, group))
    jobs = []
    for size, subset in sorted(orders, reverse=True):
        for m, extra in product(lily_roles.policy.MODES, range(sets)):
            tag = m + "-" + str(subset[0]) + (f"-{extra:02d}" if sets > 1 else "")
            jobs.append(
                Job(
                    tag,
                    [
                        "node",
                        str(script),
                        str(volume),
                        str(people / "party.json"),
                        str(game),
                        str(driver),
                        str(contract),
                        json.dumps(subset),
                        m,
                        str(seed + 1000 * extra),
                        str(out / (tag + ".part")),
                    ],
                    timeout=1100,
                )
            )
    for t in run_jobs(jobs, n):
        require(
            not t.error and not t.timed_out and t.exitcode == 0,
            t.key + " " + t.stderr.decode()[-850:],
        )
