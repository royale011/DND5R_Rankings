"""Compare the limited numerical kernel. Identity, approvals and raw receipts stay separate."""

import lzma
import sys
import time
from pathlib import Path

import audit_cases
import batch
import dependencies as dep
import play
import receipts
import schedule

from strength.adventure.chain_catalog import require
from strength.adventure.validation import digest, encode


def collect_town(z):
    v = z["value"]
    r = v["record"]
    obs, _ = audit_cases.city(v)
    lo, hi = obs["bounds"]["residents"]
    relic = obs["bounds"]["relic"]
    secure = obs["bounds"]["secure"]
    actions = r["budget"]["choices"]
    used = [e for e in actions if e["spell"] == "Ray of Frost"]
    require(
        all(
            e["cantrip"]
            and e["first"] <= 1
            and e["reason"] == "conserve"
            and z["policy"] == "last"
            for e in used
        ),
        "wrong conservation",
    )
    return [
        lo,
        hi,
        *relic,
        *secure,
        obs["deaths"],
        *obs["bounds"]["message"],
        obs["at"],
    ], [
        len(actions),
        len(used),
        sum(1 for e in r["events"] if e["action"] == "Aid"),
        sum(
            1
            for _, _, cells in r["paid"]
            for a, k, n in cells
            if a == "cleric" and n > 0
        ),
        sum(1 for a in r["orders"] if a[1] == "cleric"),
        sum(
            q[2]
            for t, a, p in r["paid"]
            for q in p
            if q[0] == "wizard" and q[1] == "Magic Missile"
        ),
        len(r["budget"]["payments"]),
    ]


def collect_road(z):
    v = z["value"]
    r = v["record"]
    light = receipts.check_light(v)
    require(v["proof"]["count"] >= v["proof"]["encounterEvents"] > 0, "missing clock")
    return receipts.road_value(r), [
        z["policy"],
        *light,
        len(v["journal"]["paid"]),
        len(r["moves"]),
        len(v["probe"]),
    ]


def extract(path, i, card, day, policy, requests):
    return measure(play.data(path), i, card, day, policy, requests)


def measure(z, i, card, day, policy, requests):
    q = z["value"]["q"]
    require(
        q == requests[i]["request"] and day == requests[i]["day"], "different question"
    )
    if day == "2A":
        require(
            (i < 96) == q["control"]
            and z["identity"][1][1] == ("Ref" if i < 96 else "Cleric"),
            "seat mismatch",
        )
        start = z["value"]["record"]["begin"]
        actor = start["team"][1]
        available = (
            actor[1] == "Cleric"
            and {"Aid", "Healing Word"} <= set(start["prepared"][1])
            and actor[-1][0] > 0
            and actor[-1][1] > 0
        )
        expected = "last" if policy == "brief" and not available else "spend"
        require(z["policy"] == expected, "unannounced support")
        measures, paid = collect_town(z)
    else:
        require(z["value"]["journal"]["mode"] == policy, "different enrolment")
        measures, paid = collect_road(z)
    require(
        all(isinstance(k, str) and len(k) == 64 for k in (z["signature"], z["id"])),
        "missing comparison",
    )
    r = z["value"]["record"]
    return [
        i,
        card,
        z["id"],
        z["signature"],
        digest([z["identity"], z["labels"]]),
        measures,
        paid,
        digest(
            [
                z["value"]["journal"],
                r["paid"] if day == "2A" else r["treatment"]["fees"],
            ]
        ),
        digest(r["end"] if day == "2A" else r["report"]["actors"]),
    ]


def normal(row):
    # The actor class, equipment, team policy and every registered opportunity
    # have to agree before trying this comparison.
    return row[2], row[5:]


def collect(root, cache, folder, day, limit=None):
    start = time.monotonic()
    sheets = dep.compile_cards(dep.cards(root, day), day)
    requests = play.read(cache / "catalog.json")
    evidence = []
    deviations = []
    tables = schedule.partition(day, sheets)
    for (ids, leader), values in tables.items():
        for i in ids:
            if limit and i >= limit:
                continue
            check = None
            for card, mass in values:
                f = batch.file(root / folder, i, card)
                r = extract(f, i, card, day, schedule.POLICY[day], requests)
                if check is None:
                    check = normal(r)
                if normal(r) != check:
                    deviations.append((i, card, leader))
                evidence.append(r)
        if len(evidence) % 512 == 0:
            print(
                day,
                len(evidence),
                round(time.monotonic() - start, 1),
                len(deviations),
                flush=True,
            )
    print(day, "end", len(evidence), len(deviations), deviations[:4], flush=True)
    stem = "partial" if limit else "original"
    (root / f"{day}-{stem}.xz").write_bytes(
        lzma.compress(encode(sorted(evidence)), preset=1)
    )
    require(not deviations, "distinct observations cannot be shared")
    return evidence


if __name__ == "__main__":
    collect(
        Path(sys.argv[1]),
        Path(sys.argv[2]),
        *sys.argv[3:5],
        int(sys.argv[5]) if len(sys.argv) > 5 else None,
    )
