"""From a paid release through investigation, cargo and verified rescue."""

import re
import sys
from collections import Counter, defaultdict
from functools import cache
from pathlib import Path

from strength.adventure import responder_physical as grid
from strength.adventure.grid_policy import MODES, choose, consistent
from strength.adventure.kennel_audit import DOGS
from strength.adventure.responder_verify import ORIGINS, PRIORITY

from area_legs import post
from meet_check import verify as return_check
from pack_run import bind, cases
from post_verify import (
    base,
    digest,
    draws,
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
from west_care_check import kits

EGRESS = {(x, y) for y in range(19, 44) for x in range(5, 9)}


@cache
def ground():
    return set.union(
        EGRESS,
        grid.STREAM,
        grid.base.WALK,
        *(grid.base.gate.cells(k) for k in grid.base.AREAS),
    )


def touch(x, y):
    if (
        max(abs(a - b) for a, b in zip(x, y)) != 1
        or x not in ground()
        or y not in ground()
    ):
        return False
    if x[0] != y[0] and x[1] != y[1] and not {(x[0], y[1]), (y[0], x[1])} <= ground():
        return False
    if x in EGRESS or y in EGRESS:
        return True
    return grid.extended(x, y)


def witness(
    r, idx, first, trail, look, prior, z, actors, shipment=None, *, current_load=None
):
    require(
        prior["stop"] == "wolf-released"
        and z["key"] == prior["key"]
        and not z["eligible"],
        "not an actual release",
    )
    for k in ("initial", "firstGuards", "order", "start", "release"):
        require(z[k] == prior[k], "different initiative")
    for k in ("places", "history", "native", "peers", "bill", "payments", "dice"):
        require(z[k][: len(prior[k])] == prior[k], "rewritten contact")
    examine(r, idx, first, trail, look, z, actors, wolves=prior)
    post(z, r["ruler"], r["seed"])
    d = draws(z, r["seed"])
    police = z["pack"]
    t0 = prior["at"]
    rule = z["rule"]
    require(police["rule"] == rule and z["at"] >= t0, "wrong response")
    c = Counter(starts=1, loose=1)
    c[z["stop"]] += 1
    after = z["history"][len(prior["history"]) :]
    require(
        after[0][:4] == [prior["round"], t0, prior["release"]["who"], "free"],
        "off-turn release",
    )
    position = (
        {q["id"]: q["point"] for q in prior["final"]}
        | {q[0]: q[2] for q in prior["guard"]}
        | {k: list(q) for k, q in DOGS.items()}
    )
    hp = (
        {q["id"]: q["hp"] for q in prior["final"]}
        | {q[0]: q[1] for q in prior["guard"]}
        | dict.fromkeys(DOGS, 11)
    )
    snapshots = {q["id"]: q for q in prior["final"]}

    def adj(a, b):
        return grid.distance(r["ruler"], position[a], position[b]) == 5 and touch(
            tuple(position[a]), tuple(position[b])
        )

    def view(a, b):
        x, y = [tuple(position[k]) for k in (a, b)]
        return (
            grid.visible(x, y, True)
            if max(x[1], y[1]) <= 18
            else not any(q[0] >= 13 and q[1] <= 12 for q in (x, y))
        )

    moves = iter(z["places"][len(prior["places"]) :])
    spent = Counter()
    freed = set()
    unlock = []
    attack = None
    requests = 0
    attempt = None
    bites = {}
    sober = False
    chained = unlocked = False
    tested = set()
    last_step = {}
    for rd, t, k, action, *v in after:
        require(t0 <= t <= z["at"], "wrong clock")
        if action == "on-scene":
            require(v[0] not in position, "double guard")
            position[v[0]] = v[1]
            hp[v[0]] = v[2]
        if action == "move":
            row = next(moves)
            plan = row[4]
            if k in DOGS:
                consistent(
                    k in freed
                    and not sober
                    and hp[k] > 0
                    and row[6] <= 40
                    and row[8] == 1,
                    "chained movement",
                )
                if (k, rd) in last_step:
                    require(last_step[k, rd] == row[6], "free second move")
                last_step[k, rd] = row[7]
                start = plan["start"]
                for q in plan["path"]:
                    to = q["point"]
                    consistent(
                        to != [15, 10] and touch(tuple(start), tuple(to)), "kennel wall"
                    )
                    start = to
                c["wolfMoves"] += 1
            position[k] = plan["end"]
            if row[9]:
                position[row[9]] = (
                    plan["path"][-2]["point"]
                    if len(plan["path"]) > 1
                    else plan["start"]
                )
        elif action == "free":
            tick, number, who, target, g, w = v
            require(
                [t, rd, k] == [tick, number, who]
                and target in DOGS
                and target not in freed
                and hp[k] > 0
                and k in ("watch-a", "watch-b")
                and g == position[k]
                and w == position[target],
                "invalid release",
            )
            consistent(touch(tuple(g), (15, 10)), "remote chain")
            spent[k, rd] += 1
            freed.add(target)
            unlock.append(v)
        elif action == "pulled":
            require(v[0] not in freed and chained and unlocked, "chains")
            freed.add(v[0])
            unlock.append([t, rd, "stake", v[0], None, position[v[0]]])
        elif action == "chain-test":
            value, flag = v
            dc = 10 if chained else 15
            unlocked = chained and value + 1 >= dc
            require(
                flag["dc"] == dc
                and flag["pass"] == (value + 1 >= dc)
                and flag["free"] == unlocked,
                "bad chain check",
            )
            require(
                rd not in tested and value == d[rd, k, "chains", "", 0], "extra chain"
            )
            tested.add(rd)
            chained = chained or flag["pass"]
        elif action == "wolf-fight":
            by, other, due = v
            require(
                not attack
                and by == k
                and due == t + 12
                and (k in freed or other in freed),
                "false alarm",
            )
            attack = dict(rd=rd, at=t, by=k, target=other)
        elif action == "incoming":
            name = v[0]
            if k in DOGS:
                require(
                    k in freed
                    and not sober
                    and attack
                    and hp[k] > 0
                    and hp[name] > 0
                    and v[2] == "Bite"
                    and v[1] == 0,
                    "unavailable attack",
                )
                consistent(adj(k, name) and view(k, name), "bite through wall")
                spent[k, rd] += 1
                crit = 2 if (max(v[5]) if v[4] > 0 else min(v[5])) == 20 else 1
                n = 2 * crit if r["edition"] == "MM" else crit
                total = (
                    2 + sum(d[rd, k, "0-damage", name, i] for i in range(n))
                    if v[10]
                    else 0
                )
                require(v[11] == total, "bite damage")
                if v[10]:
                    bites[k, rd, name] = any(
                        w != k and hp[w] > 0 and adj(w, name)
                        for w in ((set(position) - set(snapshots) - set(DOGS)) | freed)
                    )
                c["bites"] += 1
                c["landed"] += int(v[10])
            else:
                spent[k, rd] += 1
            hp[name] = v[13]
        elif action == "wolf-trip":
            zed, pack, save, extra, bonus, prone = v
            mod = r["edition"] == "XMM"
            require(
                pack == bites.pop((k, rd, zed))
                and save
                == (None if mod or not hp[zed] else d[rd, k, "bite-save", zed, 0])
                and bonus
                == actors[
                    r["picks"][int(zed[-1])]
                    if not r["picks"][int(zed[-1])].startswith("Ref:")
                    else "Ref"
                ]["profile"]["save"][0]
                and extra == d.get((rd, k, "bite-bless", zed, 0), 0)
                and prone == (save is None or save + extra + bonus < 11),
                "wrong trip",
            )
            c["prone"] += prone
        elif action == "death-check":
            hp[k] = v[1]
        elif action == "wind":
            hp[k] = v[1]
        elif action == "heal":
            hp[v[0]] = v[4]
        elif action == "impact":
            hp[v[0]] = v[4]
        elif action == "handle":
            a = v[0]
            target = a["target"]
            require(
                not attempt
                and rule in ("calm", "food")
                and target in freed
                and hp[target]
                and hp[k]
                and a["who"] == k
                and t == a["at"]
                and rd == a["rd"],
                "unobserved hound",
            )
            consistent(view(k, target), "cannot see hound")
            w = snapshots[k]
            pick = r["picks"][int(k[-1])]
            sheet = actors["Ref" if pick.startswith("Ref:") else pick]["profile"]
            require("Animal Handling" not in sheet["trained"], "unmapped skill")
            days = 5 + (r["arrival"] + t + 86399) // 86400
            carried = 0
            for item, n in w["gear"]:
                match = re.search(
                    r"(\d+) days of \{@item Rations", kits().get(item, "")
                )
                if n and match:
                    carried += int(match[1])
            require(
                a["ration"] == carried
                and a["days"] == days
                and a["spent"] == int(a["food"])
                and a["remaining"] == carried - a["spent"],
                "inventory",
            )
            if a["food"]:
                require(
                    rule == "food" and carried > days and adj(k, target),
                    "unfunded ration",
                )
            dc = 10 if a["food"] else 15
            rollset = [d[rd, k, "calm", target, j] for j in (0, 1)]
            sober = min(rollset) + sheet["stat"][4] >= dc
            require(
                rollset == a["faces"]
                and a["score"] == sheet["stat"][4]
                and a["dc"] == dc
                and a["passed"] == sober,
                "wrong difficulty",
            )
            spent[k, rd] += 1
            attempt = a
            c["attempts"] += 1
            c["food"] += a["food"]
            c["calmed"] += sober
        elif action == "investigate":
            x = v[0]
            requests += 1
            require(
                attack
                and (t, rd, k) == (attack["at"] + 12, attack["rd"] + 2, attack["by"])
                and x == police["respond"]
                and (z["stop"] == "responders-due" or "reinforcements" in z),
                "early investigators",
            )
            require(
                x["count"] == roll(r["seed"], 4, "post-kennel", "responders")
                and [e["id"] for e in x["plan"]]
                == list(PRIORITY["reserve"][: x["count"]]),
                "wrong potential responders",
            )
            for opt in x["plan"]:
                require(tuple(opt["path"][0]) == ORIGINS[opt["id"]], "wrong origin")
            c["wanted"] += x["count"]
    require(
        not bites and next(moves, None) is None and spent and max(spent.values()) == 1,
        "repeated action",
    )
    require(
        police["fight"] == attack
        and police["releases"] == unlock
        and police["attempt"] == attempt
        and police["calm"] == (attempt["at"] if sober else None)
        and police["due"] == (attack["at"] + 12 if attack else None)
        and requests
        == int(
            "respond" in police
            if "reinforcements" in z
            else z["stop"] == "responders-due"
        ),
        "evidence",
    )
    c["released"] += len(freed)
    c["fought"] += int(bool(attack))
    c["pending"] += int(bool(attack) and not requests)
    c["up"] += int(any(q["hp"] > 0 and not q["out"] for q in z["final"]))
    c["noOne"] += int(not any(q["hp"] for q in z["final"]))
    c["dead"] += sum(q["dead"] for q in z["final"])
    c["checks"] += len(tested)
    if "reinforcements" in z:
        from pack_columns import walks

        c.update(walks(r, z))
        if shipment is not None:
            event = {}
            for k, q in z.items():
                if k in ("meeting", "eligible", "rule", "beyond"):
                    continue
                if k == "pack":
                    event["earlier"] = {
                        n: v for n, v in prior.items() if n not in ("key", "peers")
                    }
                event[k] = q
            retry = z["meeting"]
            ahead = z["reinforcements"]
            okay = len(ahead["joined"]) == len(ahead["diverted"]) or z["stop"] not in (
                "post-held",
                "tending",
            )
            require(bool(retry) == okay, "unknown fields of fire")
            c["priorSigned"] += int(bool(shipment["actual"]))
            if retry:
                old = return_check(retry, r, trail, shipment, event)
                c["newReceipt"] += old["returned-cargo"]
                c["receipt"] += old["signed"]
                c["observedReunion"] += old["whole-reunion"]
                beyond = z.get("beyond")
                require(
                    beyond
                    and not beyond["eligible"]
                    and beyond["key"] == event["key"]
                    and beyond["proof"] == stamp(retry),
                    "unbound return",
                )
                onward = (
                    z["stop"] in ("post-held", "tending")
                    and not any(w["dead"] for w in z["final"])
                    and retry["status"]
                    in ("whole-reunion", "team-at-post", "returned-cargo")
                )
                if not onward:
                    require("result" not in beyond, "new group appeared")
                else:
                    pool = [k for k, t, *_ in ahead["diverted"] if t == "h7"]
                    high = [
                        "panelA"
                        for k, t, *_ in ahead["diverted"]
                        if t == "h8" and k == "guard-a"
                    ]
                    require(
                        not any(v[1] for v in ahead["remaining"])
                        and beyond["missing"] == dict(pools=pool, chief=high),
                        "double duty",
                    )
                    if "courier" in pool:
                        require(
                            beyond["stop"] == "no-pool-watch"
                            and not beyond.get("result"),
                            "unknown water operator",
                        )
                    else:
                        from road_village_check import audit

                        link = beyond["redirect"]
                        require(
                            beyond["stop"] == "continued"
                            and link["key"] == retry["key"]
                            and link["from"] == stamp(event)
                            and link["remaining"] == ahead["remaining"]
                            and link["clearedAt"] == z["at"],
                            "unlinked post",
                        )
                        require(
                            beyond["chosen"]
                            == {
                                "key": retry["key"],
                                "same": True,
                                "from": stamp(link),
                                "missing": beyond["missing"],
                            },
                            "earlier journey",
                        )
                        outcome = audit(
                            r,
                            [retry, link, beyond["chosen"]],
                            event,
                            beyond["result"],
                            poolsGone=pool,
                            chiefGone=high,
                            current_load=current_load,
                            offered=attempt["who"]
                            if attempt and attempt["food"]
                            else None,
                        )
                        require(outcome["signed"] == old["signed"], "lost cargo")
                        c["continued"] += 1
                        for what in (
                            "inside",
                            "water",
                            "upperFight",
                            "released",
                            "delivered",
                            "both",
                            "living",
                        ):
                            c["later-" + what] += outcome[what]
                        if outcome["water"]:
                            c["goneAtPools"] += len(pool)
                        if outcome["upperFight"]:
                            c["goneAtChief"] += len(high)
            else:
                c["receipt"] += int(bool(shipment["actual"]))
    return c


def run(directory):
    from village_facts import config

    actors = roster()
    require(read(directory / "field.json") == config(), "new site")
    totals = defaultdict(Counter)
    faults = {}
    witnesses = {}
    for side, folder in (
        ("ranged", base),
        ("close", base / "history-first/near-travel"),
    ):
        source = directory / side
        proof = read(source / "proof.json")
        items, signature = cases(target, side)
        require(
            all(
                ("reinforcements" in z) == proof.get("march", False)
                for j in items
                for z in rows(directory, side, j)
            ),
            "mixed response",
        )
        require(
            proof["field"] == digest(config())
            and proof["side"] == side
            and proof["prior"] == signature
            and not proof["test"]
            and proof["indices"] == list(items)
            and proof["chapter"] == bind()
            and not proof["eligible"]
            and proof["actor"] == (folder / "level-one/address").read_text(),
            "unknown release cohort",
        )
        signals = []
        for j in range(572):
            originals = rows(target / "travel", side, j)
            people = rows(folder, "road-2", j)["rows"]
            require(len(people) == len(originals) == 8, "incomplete group")
            legs = initial = search = bills = None
            more = {}
            if j in items:
                parts = rows(directory, side, j)
                signals.append([j, digest(parts)])
                require(
                    len(parts) == len(items[j])
                    and all(v["rule"] == proof["rule"] for v in parts),
                    "different control",
                )
                more = {q["key"][1]: q for q in parts}
                require(set(more) == set(items[j]), "wrong arm")
                legs = rows(folder, "to-entrance-3", j)
                bills = rows(folder, "intake-2", j)
                initial = rows(target / "expiry", side, j)
                search = rows(folder, "scouting-2", j)
            group = {m: {} for m in MODES}
            for i, r in enumerate(people):
                group[r["ruler"]][r["edition"], r["role"]] = i

            def audit(
                mode,
                key,
                i,
                side=side,
                j=j,
                people=people,
                more=more,
                legs=legs,
                initial=initial,
                search=search,
                originals=originals,
                bills=bills,
            ):
                try:
                    if i in more:
                        v = witness(
                            people[i],
                            i,
                            initial[i],
                            legs[i],
                            search[i],
                            originals[i],
                            more[i],
                            actors,
                            bills[i],
                        )
                    else:
                        v = Counter(starts=1)
                except Exception:
                    print(directory.name, side, j, i, flush=True)
                    raise
                for wave in ("all", 1 + j // 286):
                    totals[side, mode, *key, wave].update(v)

            q = choose(group, audit)
            if q["quarantined"]:
                faults[str((side, j))] = q["quarantined"]
        require(digest(signals) == proof["proof"], "mutated response")
        witnesses[side] = proof["proof"]
    for k, v in totals.items():
        if k[:3] == ("ranged", "square", "XMM") and k[-1] == "all":
            print(directory.name, k[3], v, flush=True)
    result = dict(
        eligible=False,
        source=digest(read(target / "travel-report.json")),
        policy=proof["rule"],
        chapter=bind(),
        witnesses=witnesses,
        primary="alternating" if faults else "square",
        quarantined=faults,
        groups=[[*k, v] for k, v in totals.items()],
    )
    with (directory / "summary.json").open("xb") as handle:
        handle.write(encode(result))


if __name__ == "__main__":
    for tag in sys.argv[1:]:
        run(Path(tag))
