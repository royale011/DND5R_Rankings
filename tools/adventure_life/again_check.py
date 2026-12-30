"""Second authorized visit. A dropped guard cannot revive at the post.
The controller learns alarm history only through actual encounters.
"""

import json
import sys

from post_verify import (
    Counter,
    base,
    defaultdict,
    digest,
    encode,
    examine,
    read,
    require,
    roll,
    roster,
    rows,
    stamp,
    target,
)


def verify(r, i, old, first, meeting, back, proof):
    require(
        back["prior"] == stamp(meeting)
        and meeting["parent"] == stamp(first)
        and back["key"] == first["key"] == meeting["key"]
        and not back["eligible"],
        "lost chronology",
    )
    stop = back["stop"]
    m = Counter(starts=1)
    m[stop] += 1
    if stop == "no-full-meeting":
        require(
            meeting["status"] != "whole-reunion" and "seed" not in back,
            "unobserved return",
        )
        return m
    require(
        meeting["status"] in ("whole-reunion", "village-return", "four-returned")
        and len(meeting["after"]) == 4
        and meeting["post"]
        in ("out-of-sight", "tending", "post-held", "back-with-report"),
        "missing reunion",
    )
    m["allFour"] += 1
    watch = back["watch"]
    original = first.get("guard")
    known = {q[0]: q for q in watch["roster"]}
    if original:
        live = {m[0]: m for m in original if m[1]}
        require(
            set(known) == set(live) and len(known) == len(watch["roster"]),
            "guard reappeared",
        )
        for key, t in known.items():
            own = live[key]
            require(t[1] == own[1] and t[3:] == own[3:], "sentry reset")
            patterns = [path for name, path in watch["paths"] if key == name]
            if patterns:
                (move,) = patterns
                require(
                    move["start"] == own[2]
                    and move["end"] == t[2]
                    and move["paid"] == move["need"] <= 600,
                    "unfunded move",
                )
            else:
                require(own[2] == t[2], "guard teleported")
    else:
        require(
            meeting["post"] == "back-with-report" and len(known) == 3,
            "assumed a fresh watch",
        )
    arrived = meeting["alert"]
    require(
        watch["earlierReport"] == (None if arrived is None else arrived - r["arrival"]),
        "prior message reset",
    )
    relay = watch["actions"]
    if relay:
        owner = relay[0][0]
        require(
            "watch-chief" in known and owner in known and owner != "watch-chief",
            "no one at post",
        )
        require(
            any(
                x[1] == "watch-chief" and x[2] == "attack"
                for x in old["result"]["logs"]
            )
            or any(
                e[2] == "watch-chief" and e[3] == "incoming" for e in first["history"]
            ),
            "unseen intruders",
        )
        now = meeting["start"] + 120
        position = "threshold"
        for event, (to, span) in zip(
            relay,
            [("h7", 60), ("h8", 12), ("h8", 6), ("h7", 12), ("threshold", 60)],
            strict=True,
        ):
            require(
                event == [owner, position, to, now, now + span], "unpaid guard report"
            )
            now += span
            position = to
        first_at = (
            relay[2][-1]
            if arrived is None
            else min(arrived - r["arrival"], relay[2][-1])
        )
        require(now <= meeting["at"] and watch["alert"] == first_at, "early warning")
        m["relay"] += 1
        m["newReport"] += int(arrived is None)
    else:
        require(watch["alert"] == watch["earlierReport"], "no reason to inspect")
    if "hold" in watch:
        require(stop == watch["hold"] and "next" not in back, "unconfirmed return")
        return m
    start = meeting["at"]
    balances = {}
    for earlier, fresh in zip(meeting["after"], back["before"], strict=True):
        require(
            [earlier[k] for k in (0, 1, 4, 5, 6, 7, 3)] == fresh[:7],
            "new health or gear",
        )
        balances[fresh[0]] = fresh[2]
    for paid in back["armor"]:
        t, who, dest, name, family, rank, prior, left, grant, channel = paid
        k = r["picks"][int(who[-1])]
        owner, sheet, entry = json.loads(grant)
        require(
            sheet == proof[k]["sourceId"]
            and entry in proof[k]["rules"]
            and json.loads(entry)[-1] == name == "Mage Armor"
            and t == r["arrival"] + start
            and family == "slot"
            and rank == 1
            and owner == who == dest
            and channel == "main"
            and prior == balances[who]
            and prior[0] > 0
            and left == [prior[0] - 1, *prior[1:]],
            "invalid second departure",
        )
        balances[who] = left
        start += 6
        m["armor"] += 1
    require(start == back["depart"] == back["arrive"] - 6000, "unexpected transport")
    for w0, w1 in zip(back["before"], back["arrived"], strict=True):
        require(w1 == w0[:2] + [balances[w0[0]]] + w0[3:], "reset in transit")
    if not known:
        require(stop == "cleared-return" and not watch["actions"], "stale encounter")
        return m
    seed = roll(r["seed"], 1073741823, "post-visit", 2)
    require(back["seed"] == seed != r["seed"], "old initiative")
    eye = back["view"]
    lead = next(v for v in eye["members"] if v["id"] == eye["lead"])
    require(set(known) == {g["id"] for g in eye["report"]}, "opponent drift")
    for view in [eye["outgoing"]] + ([eye["incoming"]] if eye.get("incoming") else []):
        prefix = "return-" if view["phase"] == "back" else ""
        faces = [
            roll(seed, 20, "post-entry", prefix + "move", lead["id"], index)
            for index in range(1 + lead["mail"])
        ]
        require(
            faces == view["faces"] and min(faces) + lead["stealth"] == view["total"],
            "unearned stealth",
        )
        require(
            set(known) == {w["id"] for w in view["watch"]}
            and view["seen"] == any(q["alert"] for q in view["watch"]),
            "unconfirmed alarm",
        )
        for q in view["watch"]:
            require(
                q["raw"] == roll(seed, 20, "post-entry", prefix + "notice", q["id"])
                and q["alert"] == (q["raw"] + q["mod"] >= view["total"]),
                "wrong guard",
            )
    if "next" not in back:
        require(
            stop == "back-with-report" and eye["origin"] == "unseen",
            "premature completion",
        )
        return m
    phase = back["contact"]["result"]
    second = back["next"]
    require(
        second["stop"] == stop and len(phase["entry"]) == 4 + len(known),
        "missing participant",
    )
    for shooter, hp, where, left, _, _, arrows in second["firstGuards"]:
        source = known[shooter]
        uses = sum(
            q[1] == shooter and q[2] == "attack" and q[3][1] != "Scimitar"
            for q in phase["logs"]
        )
        require(
            source[1:3] == [hp, where]
            and arrows == source[-1] + uses
            and left == (None if source[3] is None else source[3] - uses),
            "refill",
        )
    for v in phase["before"]:
        require(v[6] == balances[v[0]], "first move has new slot")
    for when, by, to, name, method, rank, was, left, gr, ch in phase["bills"]:
        actor, source, basis = json.loads(gr)
        card = proof[r["picks"][int(by[-1])]]
        require(
            actor == by
            and source == card["sourceId"]
            and basis in card["rules"]
            and json.loads(basis)[-1] == name
            and method == "slot"
            and rank == 1
            and balances[by] == was
            and was[0] > 0
            and left == [was[0] - 1, *was[1:]],
            "first-round cast",
        )
        balances[by] = left
    require(all(v[6] == balances[v[0]] for v in phase["after"]), "lost slot")
    checks = examine(
        {**r, "seed": seed},
        i,
        back["contact"],
        dict(crew=list(balances), driver=None, mode="reunion"),
        eye,
        second,
        proof,
    )
    require(checks["entered"] and checks["people"] == 4, "wrong crew")
    m["secondBattle"] += 1
    for k in ("dead", "aid", "laterAction", "spent"):
        m[k] += checks[k]
    return m


def run(label):
    proof = roster()
    table = defaultdict(Counter)
    sources = {}
    for mode, origin in (
        ("ranged", base),
        ("close", base / "history-first" / "near-travel"),
    ):
        stamps = []
        for j in range(572):
            raws = rows(origin, "road-2", j)["rows"]
            current = rows(target / label, mode, j)
            stamps.append([j, digest(current)])
            for i, (r, opening, post, meeting, revisit) in enumerate(
                zip(
                    raws,
                    rows(target / "expiry", mode, j),
                    rows(target / "travel", mode, j),
                    rows(target / "return-one", mode, j),
                    current,
                    strict=True,
                )
            ):
                try:
                    s = verify(r, i, opening, post, meeting, revisit, proof)
                except Exception:
                    print(mode, j, i, flush=True)
                    raise
                for wave in ("all", j // 286 + 1):
                    table[mode, r["edition"], r["ruler"], r["role"], wave].update(s)
        sources[mode] = digest(stamps)
        require(
            sources[mode] == read(target / label / mode / "complete.json")["signature"],
            "unverified branch",
        )
    doc = dict(
        eligible=False,
        source=sources,
        parent=digest(read(target / "return-one-report.json")),
        summary=[[*k, t] for k, t in table.items()],
    )
    (target / (label + "-report.json")).write_bytes(encode(doc))
    for k, v in table.items():
        if k[1:3] == ("XMM", "square") and k[-1] == "all":
            print(k, v)
    print(digest(doc))


if __name__ == "__main__":
    run(sys.argv[1])
