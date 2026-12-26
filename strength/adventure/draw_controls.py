"""Proofs for the social replays and a census of the original entry points."""

import json
from collections import Counter
from hashlib import sha256

from . import draw_inventory as inventory
from . import draw_social as social
from .decision_trials import table
from .field_profiles import require
from .live_pilot import HERE, ROOT, sha
from .validation import digest, encode, verify_bundle


def xorshift(x):
    x ^= (x << 13) & 0xFFFFFFFF
    x ^= x >> 17
    return (x ^ ((x << 5) & 0xFFFFFFFF)) & 0xFFFFFFFF


def inspect(root):
    data = {}
    for day in inventory.BINDINGS:
        home = root / day
        folder = home / (home / "entry.txt").read_text()
        verify_bundle(folder, folder.name)
        data[day] = [folder.name, json.loads((home / "uses.json").read_bytes())]
    return data


def census(items):
    require(set(items) == set(inventory.BINDINGS), "missing adventure")
    results = [
        [
            "day",
            "probe",
            "calls",
            "sites",
            "streamsUsed",
            "multipleSites",
            "edition",
            "testSha256",
            "builderSha256",
        ]
    ]
    for day, build in inventory.BINDINGS.items():
        version, record = items[day]
        sites = record["sites"]
        users = record["instances"]
        actual = Counter(dict(sites))
        require(
            len(version) == 64
            and len(actual) == len(sites) > 0
            and all(v > 0 for k, v in sites),
            "missing calls",
        )
        require(
            {x for path, n in users for x in path.split("|")} == set(actual)
            and all(n > 0 for path, n in users),
            "incorrect stream index",
        )
        require(
            len(record["draws"]) == len(actual)
            and {r[0] for r in record["draws"]} == set(actual),
            "missing trial",
        )
        for label, state, this, next0 in record["draws"]:
            require(
                this == xorshift(state) and next0 == xorshift(this) and this != next0,
                "different native algorithm",
            )
        probe = "adventure_" + inventory.PROBE.get(day, build) + ".mjs"
        results.append(
            [
                day,
                probe,
                sum(actual.values()),
                len(sites),
                sum(n for path, n in users),
                sum(n for path, n in users if "|" in path),
                version,
                sha((ROOT / "tests" / probe).read_bytes()),
                sha((HERE / (build + "_edition.py")).read_bytes()),
            ]
        )
    return {"inventory.csv": table(results), "inventory.json": encode(items)}


def social_raw(root):
    spec = json.loads((root / "cases.json").read_bytes())
    for c, h in spec["assemblies"]:
        for path, v in [("city", c), ("parley", h)]:
            verify_bundle(root / path / v, v)
    rows = [
        json.loads((root / (m + "-" + str(n) + ".json")).read_bytes())
        for m in spec["arms"]
        for n in social.SEEDS
    ]
    require(
        list(map(digest, rows)) == json.loads((root / "done.json").read_bytes()),
        "wrong social receipt",
    )
    return [spec, rows]


def die(day, seed, parts, index=0, sides=20):
    for retry in range(32):
        raw = encode(["day/check/v1", day, seed, parts, 1, index, retry])
        x = int.from_bytes(sha256(raw).digest()[:4], "big")
        if x < 2**32 - 2**32 % sides:
            return 1 + x % sides
    raise ValueError("failed to draw")


def social_results(raw):
    spec, rows = raw
    require(
        spec["seeds"] == list(social.SEEDS)
        and spec["arms"] == ["shared", "separate"]
        and spec["rankEligible"] is False
        and spec["caller"] == sha((HERE / "draw_social.mjs").read_bytes())
        and spec["draws"] == sha((HERE / "draw_jobs.mjs").read_bytes()),
        "unbound test",
    )
    tests = [
        [
            "method",
            "seed",
            "fogFaces",
            "atLeastOneMemory",
            "appealFaces",
            "appealOutcome",
            "wizardFaces",
            "tradeWizard",
            "bardFaces",
            "tradeBard",
        ]
    ]
    for (arm, seed), item in zip(
        ((arm, seed) for arm in spec["arms"] for seed in social.SEEDS),
        rows,
        strict=True,
    ):
        paired = arm == "separate"
        a, b = item["fog"]
        require(
            seed == item["seed"]
            and a["search"] is None
            and b["search"]
            and b["ready"] == a["ready"] + 6
            and b["ready"] < 47040,
            "lost action",
        )
        for x in (a, b):
            when, faces, mod, total, success = x["appeal"]
            require(
                len(x["checks"]) == 2
                and x["at"] == 47100
                and when == 140418
                and len(faces) == 2
                and mod == 3
                and max(faces) + mod == total
                and (total >= 16) == success,
                "different hearing",
            )
            require(
                x["parts"] == [0, True if success else None]
                and x["state"] == ("accepted-correction" if success else "hostile"),
                "premature failure",
            )
            for person, face, bonus, failed in x["checks"]:
                require(
                    (face + bonus < 16) == failed
                    and (not paired or face == die("2C", seed, ["fog", person])),
                    "wrong memory",
                )
            if paired:
                require(
                    faces == [die("2C", seed, ["seek-peace"], j) for j in range(2)],
                    "wrong appeal",
                )
        if paired:
            require(
                b["search"][0] == [die("2C", seed, ["search-treeline"])],
                "wrong investigation",
            )
        metrics = [
            a["checks"] != b["checks"],
            any(i[-1] != j[-1] for i, j in zip(a["checks"], b["checks"], strict=True)),
            a["appeal"][1] != b["appeal"][1],
            a["appeal"][-1] != b["appeal"][-1],
        ]
        for who in ("Wizard", "Bard"):
            u, v = item[who]
            require(not u["members"] and len(v["members"]) == 4, "wrong alarm")
            for x in (u, v):
                faces, modifier, floor, total, success = x["roll"]
                require(
                    x["at"] == 28890
                    and modifier == (-1 if who == "Wizard" else 17)
                    and floor == 1
                    and len(faces) == 1
                    and faces[0] + modifier == total
                    and (total >= 16) == success == x["parts"][0],
                    "wrong trade",
                )
                if paired:
                    require(
                        faces == [die("4B", seed, ["urge", "trade-authority", "trade"])]
                        and all(
                            face == die("4B", seed, ["alarm", p])
                            for p, face in x["members"]
                        ),
                        "wrong office",
                    )
            metrics.extend(
                [u["roll"][0] != v["roll"][0], u["parts"][0] != v["parts"][0]]
            )
        require(not paired or not any(metrics), "foreign act changed social outcome")
        tests.append([arm, seed, *map(int, metrics)])
    return {"social.csv": table(tests), "social.json": encode(raw)}
