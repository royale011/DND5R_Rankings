"""Check payment and recovered state separately for each selection; never pool by equal score."""

from fractions import Fraction
from itertools import combinations

import families
import ledger
import play

from strength.adventure.chain_catalog import require
from strength.adventure.validation import digest

WEIGHTS = (480, 165, 105, 160, 55, 35)


def summary(full):
    r = full["record"]
    actions = [
        [e["at"], e["away"]]
        for e in r["banish"]
        if isinstance(e, dict) and e.get("by") == "cleric" and e["kind"] == "exile-attempt"
    ]
    return [digest(r["actors"]), actions, digest(r["spells"]), r["actors"][1][2], digest(r["aims"])]


def collect(work):
    catalog = play.read(work / "families/catalog.json")
    trials = [play.read(work / f"six{n}/index.json") for n in range(2)]
    witness = []
    for n, i, c, mark in trials[0]["items"]:
        observations = []
        for k, mode in enumerate(("parent", "team")):
            raw = [
                play.data(work / f"six{phase}" / f"{n}-{i}" / (mode + ".gz")) for phase in (0, 1)
            ]
            require(
                raw[0] == raw[1]
                and ledger.identify(raw[0]) == c[k]["h"]
                and digest(raw[0]["journal"]) == c[k]["j"],
                "crossed histories",
            )
            observations.append(summary(raw[0]))
        witness.append([n, i, observations])
    return {
        "catalog": catalog,
        "reference": trials[0],
        "shared": trials[1],
        "other": witness,
        "paired": play.read(work / "paired/index.json"),
        "forced": play.read(work / "force/index.json"),
    }


def geometry(data, results, rows):
    scans = distance = second = changed = 0
    for force, tag in ((False, "paired"), (True, "forced")):
        run = data[tag]
        require(
            not run["rankEligible"]
            and run["seconds"] > 0
            and run["workers"] == 16
            and run["force"] == force
            and run["driver"] == data["paired"]["driver"],
            "different controller",
        )
        requested = [245] if force else range(244, 308)
        require(
            [(n, i) for n, i, *rest in run["items"]]
            == [(n, i) for n in range(6) for i in requested],
            "missing lane or scaled-down test",
        )
        for n, i, version, info, claims in run["items"]:
            left = rows[i]["request"]
            require(
                left["lane"] == "alternating"
                and rows[i + 64]["request"] == left | {"lane": "square"},
                "different information",
            )
            require(
                info["separate"] == (info["changed"] or force)
                and 0 <= info["distances"] <= info["checks"],
                "missed range boundary",
            )
            versions = {v for j, k, v, p, c in data["paired"]["items"] if j == n}
            require(versions == {version}, "different program")
            require(
                claims
                == [
                    [results[n, z, k][0][f] for f in ("h", "j")]
                    for z in (i, i + 64)
                    for k in (0, 1)
                ],
                "lost geometry result",
            )
            if not force:
                scans += info["checks"]
                distance += info["distances"]
                second += info["separate"]
                for k in (0, 1):
                    a = results[n, i, k]
                    b = results[n, i + 64, k]
                    require(
                        a[1:4] == b[1:4] and a[5:] == b[5:] and a[0] | {"h": b[0]["h"]} == b[0],
                        "decision or resource changed",
                    )
                    changed += a[4] != b[4]
    return {
        "scans": scans,
        "distances": distance,
        "separate": second,
        "changedRecords": changed,
        "time": data["paired"]["seconds"],
    }


def check(data, rows, by):
    catalog = data["catalog"]
    require(
        not catalog["rankEligible"] and catalog["base"] == rows[244]["unit"].split("/")[-1],
        "not the bound scenario",
    )
    refs = catalog["catalog"]
    require(len(refs) == len({d["source"] for d in refs}) == 6, "selection missing")
    positions = [(n, i) for n in range(6) for i in families.IDS]
    for n, sel in enumerate(refs):
        require(
            sel["key"] == families.FAMILIES[n]
            and Fraction(str(sel["weight"])) == Fraction(WEIGHTS[n], 1000)
            and sel["dc"] == (16 if n % 3 == 2 else 17),
            "weights or ability changed",
        )
        require(
            sel["known"]
            == (["Banishment", "Dispel Magic", "Aid"] if n < 3 else []) + ["Healing Word"],
            "different preparation",
        )
    for k in ("reference", "shared"):
        record = data[k]
        require(
            not record["bad"]
            and not record["rankEligible"]
            and record["workers"] == 16
            and record["shared"] == (k == "shared")
            and record["seconds"] > 0
            and [(n, i) for n, i, c, mark in record["items"]] == positions,
            "scope changed",
        )
    results = {}
    for direct, projected, extra in zip(
        data["reference"]["items"], data["shared"]["items"], data["other"], strict=True
    ):
        n, i, vector, cut = projected
        require(
            direct == [n, i, vector, None]
            and extra[:2] == [n, i]
            and len(vector) == len(extra[2]) == 2,
            "outcome or earlier log changed",
        )
        for k, m in enumerate(("parent", "team")):
            v = vector[k]
            require(
                v["passed"] in (True, False)
                and len(v["h"]) == len(v["j"]) == 64
                and (
                    (
                        cut is None
                        and v["tests"] == v["paid"] == 0
                        and v["trigger"] is None
                        and vector[0]["h"] == vector[1]["h"]
                    )
                    or (
                        cut is not None
                        and cut["offset"] == 0
                        and cut["at"] == v["trigger"]
                        and cut["before"] > 0
                        and v["tests"] > 0
                    )
                ),
                "missing or shifted trigger",
            )
            require(k or v["paid"] == v["healed"] == v["own"] == 0, "unpaid privilege")
            if n == 0:
                h, j, *_ = by[i, m, 0]
                require([v["h"], v["j"]] == [h, digest(j)], "old team changed")
            body, banish, spells, slots, aims = extra[2][k]
            require(
                len(body) == len(spells) == 64 and (n < 3 or not banish) and len(slots) == 9,
                "illegal access",
            )
            results[n, i, k] = (v, body, banish, spells, aims, slots)
    table = []
    counters = []
    for n, sel in enumerate(refs):
        counts = []
        for k in (0, 1):
            section = [results[n, i, k] for i in families.IDS]
            counts.append(
                {
                    "passed": sum(r["passed"] for r, *_ in section),
                    "banish": sum(bool(a) for _, _, a, *_ in section),
                    "early": sum(
                        any(r["trigger"] is not None and t < r["trigger"] for t, success in a)
                        for r, _, a, *_ in section
                    ),
                }
            )
        initial, other = counts
        table.append(
            {
                "family": n,
                "mass": sel["weight"],
                "dc": sel["dc"],
                "rows": len(families.IDS),
                "ordinary": initial["passed"],
                "life": other["passed"],
                "noDecision": sum(results[n, i, 1][0]["trigger"] is None for i in families.IDS),
                "cast": other["banish"],
                "before": other["early"],
                "changed": sum(
                    results[n, i, 1][0]["trigger"] != results[0, i, 1][0]["trigger"]
                    for i in families.IDS
                ),
            }
        )
    for k in (0, 1):
        pairs = endpoint = wrong = identical = joint = distinct = 0
        for i in families.IDS:
            for n, m in combinations(range(6), 2):
                left = results[n, i, k]
                right = results[m, i, k]
                a, b = left[0], right[0]
                pairs += 1
                if (a["passed"], a["stop"], a["at"]) == (b["passed"], b["stop"], b["at"]):
                    endpoint += 1
                    if left[1] != right[1]:
                        wrong += 1
                    if a["j"] == b["j"]:
                        joint += 1
                        if left[1] != right[1]:
                            distinct += 1
                if a["h"] == b["h"] and a["j"] == b["j"]:
                    identical += 1
        counters.append(
            {
                "total": pairs,
                "end": endpoint,
                "resource": wrong,
                "endAndJournal": joint,
                "stillDifferent": distinct,
                "same": identical,
            }
        )
    return {
        "inputs": table,
        "rulers": geometry(data, results, rows),
        "pairs": counters,
        "example": [results[n, 245, 1] for n in (0, 3)],
        "reference": data["reference"]["seconds"],
        "shared": data["shared"]["seconds"],
    }
