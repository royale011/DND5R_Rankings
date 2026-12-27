"""L20 timing control from the inner platform. Never extrapolate this policy to a full chapter."""

import itertools
import json
import sys
import time
from collections import Counter
from pathlib import Path

from strength.adventure import chapter_endings, grid_policy, inputs
from strength.adventure.chain_catalog import document, require
from strength.adventure.validation import digest, encode
from strength.physical_workers import Job, run_jobs
from strength.storage import ROOT

HERE = Path(__file__).parent


def material():
    source = next(
        q
        for q in document("bestiary/bestiary-wow.json")["monster"]
        if q["name"] == "Lich King Arthas"
    )
    ally = next(
        q
        for q in document("bestiary/bestiary-icc.json")["monster"]
        if q["name"] == "Tirion Fordring"
    )
    original = document("adventure/adventure-icc.json")["adventureData"][0]["data"][5]
    require(
        digest(source) == "c758d34888f9b1a5df125cab94e33668a213605a3c38366b2ad8f5ca6c103178"
        and digest(ally) == "67b1ac81d7df4c72c3a6a4bf65d439eea1060814ed9489cdcaf83a0b1de9dd9e"
        and digest(original) == "42b88a2f4b1f35063783857276c37196890ec7ad0647eb0883a74bc2ee80b5fd",
        "changed point of entry",
    )
    spells = [
        q
        for q in document("spells/spells-xphb.json")["spell"]
        if q["name"]
        in {"Aid", "Death Ward", "Bless", "Heal", "Healing Word", "Mass Heal", "Counterspell"}
    ]
    rewards = [
        q
        for q in document("rewards.json")["reward"]
        if q["source"] == "ICC" and q["name"] in ("Strength of Wrynn", "Hellscream's Warsong")
    ]
    require(
        len(spells) == 7 and len(rewards) == 2 and rewards[0]["entries"] == rewards[1]["entries"],
        "changed spell pool",
    )
    group = {}
    for key, n in (("Cleric", 18), ("Barbarian", 2), ("Rogue", 1), ("Fighter", 1), ("Ref", 1)):
        deck = inputs.produce(key, 20)["profiles"]
        require(len(deck) == n and all(len(v["alternatives"]) == 1 for v in deck), "different hand")
        group[key] = [{"profile": x["alternatives"][0], "weight": x["weight"]} for x in deck]
        require(sum(round(m["weight"] * 10**12) for m in group[key]) == 10**12, "shares")
    require(group["Barbarian"][0]["weight"] == 0.875, "different supply")
    pin = digest([original, source, ally, spells, rewards])
    require(
        pin == "5c55aba76db2261803df68a034cb5920883c8dec410e93f10db093395901eabb"
        and digest(group) == "a23f47af86ac1483340f36f1c624a1a5788d39bc80230fa438920de550d67b31",
        "different policy inputs, review the action projection",
    )
    return group, pin


def audit(mode, k, actual):
    units = [[(-1, 0)], [(0, 2)], [(2, 1)], [(1, -1)], [(-1, 2)], [(0, 0), (0, 1), (1, 0), (1, 1)]]

    def price(a, b):
        x, y = sorted([abs(s - t) for s, t in zip(a, b, strict=True)])
        return 5 * (y + (x // 2 if mode == "alternating" else 0))

    correct = [[min(price(a, b) for a in u for b in v) for v in units] for u in units]
    grid_policy.consistent(correct == actual, "non-equivalent reach")


def measure(out, condition, n, cards):
    tag = condition.split("-")[0]
    d = out / condition
    d.mkdir()
    jobs = [
        Job(
            str(i),
            [
                "node",
                "--v8-pool-size=1",
                str(HERE / "throne.mjs"),
                str(out / "hands.json"),
                str(d / f"{i}.json"),
                str(i),
                str(n),
                tag,
                "hold" if condition.endswith("-hold") else "repeat",
            ],
            timeout=300,
        )
        for i in range(n)
    ]
    start = time.perf_counter()
    done = run_jobs(jobs, n)
    wall = time.perf_counter() - start
    entries = []
    matrix = []
    for i, x in enumerate(done):
        require(
            x.exitcode == 0 and not x.timed_out and not x.error and not x.stdout_truncated,
            x.stderr.decode(errors="replace")[-480:],
        )
        receipts = json.loads(x.stdout)
        entries.append(receipts)
        matrix.extend(json.loads((d / f"{i}.json").read_bytes()))
    require(
        all(
            v["boards"] == entries[0]["boards"] and v["cards"] == entries[0]["cards"]
            for v in entries
        ),
        "split deployment",
    )
    rulers = grid_policy.choose({g: {0: m} for g, m in entries[0]["boards"].items()}, audit)
    require(rulers["primary"] == "square" and not rulers["quarantined"], "bad grid")
    require(
        len(matrix) == 1144
        and {(seed, g) for seed, g, s in matrix}
        == {
            (start + i, g)
            for start in (58222001, 60077001)
            for i in range(286)
            for g in grid_policy.MODES
        },
        "incomplete openings",
    )
    groups = entries[0]["cards"]
    counts = Counter()
    hashes = []
    public = []
    for seed, grid, rows in sorted(matrix):
        require(len(rows) == 19, "lost hand")
        spells = Counter()
        total = 0
        for k, (end, actions, events) in enumerate(rows):
            (
                hp,
                rnd,
                release,
                executor,
                crowned,
                custody,
                left,
                surge,
                rerolls,
                _luck,
                uses,
                quake,
                special,
                _curse,
                _bless,
                team,
            ) = end
            require(
                0 <= hp <= 500
                and 1 <= rnd <= 15
                and (hp == 0) == release
                and (executor is not None) == crowned
                and (not crowned or (release and team[executor][0] and not team[executor][2]))
                and events > 0
                and len(actions) == 64,
                "outcome drift",
            )
            require(
                0 <= uses <= 4
                and 0 <= surge <= 2
                and 0 <= rerolls <= 3
                and all(0 <= h[0] <= h[1] for h in team),
                "overspend",
            )
            if crowned:
                require(
                    len(custody) == 5
                    and custody[:2] == [["release"], ["take", executor]]
                    and custody[-2:] == [["accept", "Bolvar"], ["place", executor, "Bolvar"]],
                    "handoff unverified",
                )
                _, path, steps = custody[2]
                posts = [[-5, 0], [0, 10], [10, 5], [5, -5], [-5, 10]]
                require(
                    path[0] == posts[executor]
                    and path[-1] == [0, -15]
                    and steps > 0
                    and all(
                        pt not in posts and pt not in ([0, 0], [0, 5], [5, 0], [5, 5])
                        for pt in path[1:]
                    ),
                    "occupied",
                )
                require(
                    all(
                        sum(abs(x - y) for x, y in zip(a, b, strict=True)) == 5
                        for a, b in itertools.pairwise(path)
                    ),
                    "unpaid movement",
                )
                speed = (40 if executor == 1 else 30) - 5 * team[executor][4]
                require(
                    _curse is None and speed * (steps - 1) < (len(path) - 1) * 5 <= speed * steps,
                    "not enough time for transfer",
                )
            else:
                require(custody == ([["release"]] if release else []), "false handover")
            state = chapter_endings.throne(
                arthas_dead=release,
                bolvar_safe=release,
                successor_sworn=crowned,
                crowned="Bolvar" if crowned else None,
                closed=False,
            )["ended"]
            require((state is True) == crowned, "wrong endpoint")
            if k < 18:
                card = cards["Cleric"][k]
                require(
                    all(0 <= x <= y for x, y in zip(left, card["profile"]["slots"], strict=True)),
                    "spell pool overflow",
                )
                w = round(card["weight"] * 10**12)
                total += w
                spells[groups[k]] += w
                counts.update(
                    open=int(state is None),
                    quake=int(quake),
                    winter=int(special),
                    charge=int(executor is not None),
                    fallen=sum(h[2] for h in team),
                )
            hashes.append([seed, grid, k, actions])
        require(total == sum(spells.values()) == 10**12, "normalization drift")
        public.append([seed, grid, rows])
    runs = sum(v["count"] for v in entries)
    require(runs == 1144 * (len(set(groups)) + 1 if tag == "shared" else 19), "lost groups")
    timing = {
        "mode": tag,
        "workers": n,
        "wall": round(wall, 5),
        "loop": round(sum(t["duration"] for t in entries) / 1000, 5),
        "groups": len(set(groups)),
        "runs": runs,
        "rows": len(hashes),
        "events": digest(hashes),
        "complete": digest(public),
        "costs": dict(counts),
        "range": rulers,
        "rankEligible": False,
    }
    print(timing, flush=True)
    return timing


def main(out, n):
    require(
        not out.exists() and not out.resolve().is_relative_to(ROOT.resolve()) and 1 <= n <= 16,
        "new external results only",
    )
    out.mkdir()
    cards, source = material()
    (out / "hands.json").write_bytes(encode(cards))
    rows = [measure(out, k, n, cards) for k in ("full-1", "shared-1", "shared-2", "full-2")]
    require(len({row["complete"] for row in rows}) == 1, "turn or payment changed")
    contrast = [measure(out, k, n, cards) for k in ("shared-hold", "full-hold")]
    require(contrast[0]["complete"] == contrast[1]["complete"], "different secondary effect")
    (out / "timing.json").write_bytes(
        encode(
            {
                "rankEligible": False,
                "source": source,
                "cards": digest(cards),
                "measure": rows,
                "alternate": contrast,
            }
        )
    )


if __name__ == "__main__":
    main(Path(sys.argv[1]), int(sys.argv[2]))
