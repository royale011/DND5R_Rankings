"""Verify movement allowances and reported check modifiers against the bound hands.
This complements the event-level checks, which need only the small public witnesses.
"""

import sys
from collections import Counter
from pathlib import Path

import rotate13
from care_revision import D, prepare, read_batch
from shaft_check import outcome
from support_check import read, table

from strength.adventure.chain_catalog import require
from strength.adventure.validation import digest, encode


def audit(cards, v):
    post = v["post"]
    members = [card.kit.apply().hand for card in cards]
    state = v["land"][4]
    helper = post[3]
    pos = [r[6][0] for r in state]
    prone = {r[0] for r in state if not r[2]}
    active = {r[0] for r in state if r[1] == "inside" and not r[6][2]}
    active.add(helper)
    awake = {r[0] for r in state if r[2]}
    counts = Counter()
    for at, i, op, *args in post[10]:
        hand = members[i]
        if op == "move":
            a, b, fee, allowed = args
            limit = hand.entry.seat.speed
            if b < a and i not in prone:
                limit *= 2
            require(allowed == limit and fee <= limit, "wrong allowance")
            prone.discard(i)
            pos[i] = b
            counts["moves"] += 1
        elif op == "outside":
            active.discard(i)
            counts["exits"] += 1
        elif op == "look":
            active.add(i)
        elif op == "medicine":
            patient, face, total = args
            stat = hand.entry.seat.actor["Medicine"]
            require(max(face, stat.floor) + stat.modifier == total, "wrong medicine")
            counts["medicine"] += 1
        elif op == "death":
            # A new source of Aura of Protection requires checking sight too.
            require(
                not any(
                    members[h].aura
                    for h in active & awake
                    if abs(pos[h] - pos[i]) <= 10
                )
                and args[1] == 0,
                "review active aura",
            )
            if args[2]:
                awake.add(i)
            counts["saves"] += 1
        elif op == "wait":
            awake.add(i)
            counts["waits"] += 1
        elif op == "heal":
            awake.add(next(a[2] for a in v["actions"] if a[0] == "rescue"))
            counts["paidHealing"] += 1
    return counts


def match(source, root, base, main, retry, out):
    pack, seal = prepare(source, root, base)
    env, choices, _, _, cases, meta = pack
    parent = table(base)
    first = read(main / "accepted.json")
    more = read(retry / "complete.json")
    require(
        first["link"] == seal
        and len(first["evidence"]) == 572
        and digest(first["evidence"])
        == read(D / "shaft-return.json")["observed"]
        == more["prior"]
        and digest(more["records"]) == read(D / "shaft-retry.json")["new"],
        "different evidence",
    )
    evidence = []
    count = Counter()
    seen = set()
    for retried, series, folder in [
        (False, first["evidence"], main),
        (True, more["records"], retry),
    ]:
        for j, fingerprint in series:
            rec = read_batch(folder, j)
            require(
                digest(rec) == fingerprint and rec[:2] == [j, parent[2][j]],
                "unbound branch",
            )
            for key, _, _, detail in rec[2]:
                observations = (
                    [i["exit"] for i in (detail or {}).get("cases", [])]
                    if retried
                    else [detail]
                )
                for idx, v in enumerate(observations):
                    if not v or "post" not in v:
                        continue
                    team, slot = rotate13.patrol.base.groups.crew(cases[j], env[1])
                    candidate, share, _ = choices[key[0]][key[1]]
                    require(
                        slot == meta["opening"][j][1] and share == key[2],
                        "target profile",
                    )
                    team[slot] = candidate
                    body = outcome(key, slot, v)
                    counts = audit(team, v)
                    count.update(counts)
                    count["retry" if retried else "first"] += 1
                    count["completed"] += body["newReceipt"]
                    seen.add(j)
                    evidence.append([j, retried, key, idx, digest(v), counts])
    record = dict(
        eligible=False,
        openings=sorted(seen),
        retries=sorted({k[0] for k in evidence if k[1]}),
        counts=count,
        original=first["link"],
        cases=digest(evidence),
    )
    with out.open("xb") as f:
        f.write(encode(record))
    print(record)


if __name__ == "__main__":
    match(*(Path(p) for p in sys.argv[1:]))
