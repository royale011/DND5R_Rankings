"""Plan a first call on the two signed crews. Keep the pilots, no stopping on a score."""

import sys
import time
from collections import defaultdict
from dataclasses import asdict
from itertools import batched
from pathlib import Path

import batch
import dependencies as dep
import exercise as e
import policy_costs as costs

from strength.adventure.chain_catalog import require
from strength.adventure.validation import digest, encode, verify_bundle
from strength.physical_workers import run_jobs

PROGRAM = "2d63cd139c111d0bc1df03913b106e8c111557f59a1bdb7737c71e4f8b998290"
CARDS = {
    "2A": "c1ac679793698659f843604bb35f19d919e5783503cc85f746bd52ab5bac04bc",
    "3A": "eafb67e24eea718df5a2df6140c601f74f610fecb2febeb9253590eb8b7afbc2",
}
POLICY = {"2A": "brief", "3A": "team"}
TAGS = frozenset(
    ("caster", "equipment", "orders", "response", "payment", "party", "timing")
)


def contract(day, program, original, *, effects=TAGS):
    # Explicit allowlist, not a claim that a table hit covers new behaviour.
    return costs.Coverage(
        program == PROGRAM and original == CARDS[day], TAGS, TAGS, effects
    )


def partition(day, sheets):
    # Each group uses the *same* opening, condition, ruler and seed.
    pieces = {}
    for ids in batch.cases(day):
        groups = dep.group(sheets, day, ids, POLICY[day])
        for entries in groups:
            # Always counted at individual weights, never at a bucket average.
            lead = entries[0][0]
            pieces[ids, lead] = tuple(entries)
    return pieces


def layout(day, parts):
    # Four balanced contrasts. No replacement of a contact by a separate draw.
    # 2A: for each ruler and batch, take two neighbouring seeds. Include both
    # regular and reserve crews. 3A: same seed, deployment and route pair,
    # different warlock hands. Repeat with opposite method assignment.
    early = {}
    for token in parts:
        ids, hand = token
        i = ids[0]
        if day == "2A":
            wave, offset = divmod(i % 96, 24)
            if offset < 2:
                early[token] = (wave, (offset + wave) % 2)
        else:
            wave = (i >= 556) * 2 + ((i - 500) % 56) // 2
            if ((i - 500) % 56) < 4 and hand[2] in (0, 1):
                early[token] = (wave, (hand[2] + wave) % 2)
    require({wave for wave, _ in early.values()} == set(range(4)), "pilot coverage")
    return early


def jobs_for(day, parts, which):
    result = []
    owners = {}
    for token, grouped in which.items():
        ids, leader = token
        members = parts[token]
        for card, mass in members:
            chosen = leader if grouped else card
            for j in ids:
                require((j, card) not in owners and mass > 0, "bad identity")
                owners[j, card] = chosen
            if card == chosen:
                result.append((ids, card))
    return result, owners


def calibration(cache, store, dest, day, groups, plan):
    rows, _ = e.library.validate(cache, day, e.branch.CACHE)
    trials = defaultdict(list)
    config = e.play.read(store / "setup.json")
    for token, (wave, side) in plan.items():
        trials[wave, side].append(token)
    jobs = []
    for (wave, side), tokens in sorted(trials.items()):
        launches, owners = jobs_for(day, groups, dict.fromkeys(tokens, side))
        parts = defaultdict(list)
        for ids, hand in launches:
            request = [
                e.config(
                    rows[i],
                    i,
                    hand,
                    POLICY[day],
                    batch.file(dest, i, hand),
                    store / config["units"][rows[i]["unit"]],
                )
                for i in ids
            ]
            parts[rows[ids[0]]["unit"]].append(request if day == "3A" else request[0])
        size = 4 if day == "3A" else 8
        for unit, commands in parts.items():
            for packet in batched(commands, size):
                jobs.append(
                    e.task(store, day, unit, packet, f"{wave}-{side}-{len(jobs)}")
                )
    # Alternating the two sides avoids a fixed warm-up order.
    jobs = sorted(
        jobs,
        key=lambda j: (int(j.key[0]) % 2, int(j.key.split("-")[-1]) // 4, j.key[2]),
    )
    t = time.perf_counter()
    finished = run_jobs(jobs, 16)
    elapsed = time.perf_counter() - t
    times = defaultdict(list)
    for q in finished:
        require(
            not q.error
            and not q.timed_out
            and q.exitcode == 0
            and not q.stdout_truncated,
            (q.key, q.stderr.decode(errors="replace")[-712:]),
        )
        times[tuple(map(int, q.key.split("-")[:2]))].append(q.elapsed)
    receipts = []
    for wave in range(4):
        pair = []
        for side in range(2):
            launches, owners = jobs_for(
                day, groups, dict.fromkeys(trials[wave, side], side)
            )
            pair.append(
                [len(owners), sum(len(i) for i, h in launches), times[wave, side]]
            )
        require(pair[0][0] == pair[1][0], "unmatched effort")
        receipts.append(pair)
    return receipts, elapsed


def pick(bound, times, rest, possible):
    summaries = [tuple(sum(clock) / n for n, starts, clock in pair) for pair in times]
    choice = costs.choose(bound, summaries, possible, remaining=rest)
    return choice


def schedule(f, store, inputs, run, day):
    batch.check(run)
    started = time.perf_counter()
    raw = dep.cards(inputs, day)
    spec = e.play.read(store / "setup.json")
    evidence = contract(day, digest(spec), digest(raw))
    if not evidence.compatible():
        # No skip is authorised for a new card or controller version.
        raise ValueError(
            "unknown inputs: run the updated independent simulator before admitting any reuse"
        )
    for name in spec["units"].values():
        verify_bundle(store / name, name)
    sheets = dep.compile_cards(raw, day)
    blocks = partition(day, sheets)
    early = layout(day, blocks)
    run.mkdir()
    center = run / "pilot"
    center.mkdir()
    setup = time.perf_counter() - started
    times, wall = calibration(f, store, center, day, blocks, early)
    tail = run / "tail"
    live = {k: v for k, v in blocks.items() if k not in early}
    remaining = sum(len(k[0]) * len(block) for k, block in live.items())
    savings = sum(len(k[0]) * (len(block) - 1) for k, block in live.items())
    selection = pick(evidence, times, remaining, savings)
    estimate = (
        remaining
        * (selection.checked if selection.use_table else selection.ordinary)
        / 16
    )
    print("decision", day, selection, wall, remaining, estimate, flush=True)
    later, _rest = jobs_for(day, blocks, dict.fromkeys(live, selection.use_table))
    # Batch late jobs at the same physical width as the independent run.
    info = batch.execute(
        f, store, tail, day, POLICY[day], later, 4 if day == "3A" else 8
    )
    finish = time.perf_counter() - started
    meta = {
        "program": digest(spec),
        "setup": setup,
        "times": times,
        "pilot": wall,
        "tail": info,
        "choice": asdict(selection),
        "possible": savings,
        "remaining": remaining,
        "forecast": estimate,
        "elapsed": finish,
        "rankEligible": False,
    }
    (run / "summary.json").write_bytes(encode(meta))
    print("schedule", day, finish, flush=True)


if __name__ == "__main__":
    schedule(*map(Path, sys.argv[1:5]), sys.argv[5])
    print("complete")
