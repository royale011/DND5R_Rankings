"""Observe who is ready under each permission without merging a hypothetical loan."""

import gzip
import json
from collections import Counter, defaultdict

from den_check import chapter, span
from west_care_check import people
from west_check import digest, encode, home, packet, read, require, roll, source, stamp

from strength.adventure.grid_policy import MODES, choose, consistent


def inspect(raw, gate, phase, after, event):
    require(
        event["key"] == gate["key"] == phase["key"] == after["key"]
        and not event["eligible"],
        "history key",
    )
    c = Counter(starts=1)
    why = event["reason"]
    c[why] += 1
    if why == "earlier-stop":
        require(
            event["prior"] == stamp(after)
            and phase.get("fight", {}).get("reason") not in ("hearing", "parley"),
            "early agreement",
        )
        return c
    aid = after["care"]
    b = phase["fight"]
    require(
        event["source"] == stamp(aid)
        and b["reason"] in ("hearing", "parley")
        and event["origin"] == b["reason"]
        and event["start"] == aid["at"]
        and event["captive"] == "bound"
        and b["prisoner"]["bound"]
        and event["stock"] == 1,
        "false release",
    )
    pts = {}
    slots = {}
    lay = {}
    hp = {}
    hd = {}
    cards = people(raw)
    seed = gate["seed"]
    grid = raw["ruler"]
    speaker = event["speaker"]
    last = event["start"]
    require(
        len(event["before"]) == 4
        and event["chief"] == next(g[1] for g in b["ranks"] if g[0] == "Yeemik") > 0
        and speaker in aid["awake"],
        "missing envoy",
    )
    for a, t in zip(aid["after"], event["before"], strict=True):
        k = a["id"]
        require(all(a[q] == v for q, v in t.items()), "different wounds")
        pts[k] = t["point"]
        slots[k] = t["slots"][:]
        lay[k] = t["lay"]
        hp[k] = t["hp"]
        hd[k] = t["hd"]
    require(
        event["plan"][:2]
        == [[speaker, last, "listen"], [speaker, last + 6, "undertake"]]
        and event["accepted"]
        and event["termsAt"] == last + 12,
        "premature pact",
    )
    last += 12
    c["accepted"] += 1
    if why == "depleted":
        require(
            bool(aid["dead"])
            and not event["paid"]
            and event["before"] == event["after"]
            and last == event["at"],
            "false replacement",
        )
        return c
    require(not aid["dead"] and not aid["pending"], "false crew")
    restored = set()
    fees = event["paid"][:]
    for j in event["urgent"]:
        by = j["by"]
        name = j["way"]
        k = j["patient"]
        path = j["path"]
        v = cards[by]
        require(
            hp[by] > 0
            and hp[k] == 0
            and k in aid["stable"]
            and j["at"] == last
            and j["prior"] == [lay[by], slots[by]],
            "wrong patient",
        )
        if path:
            spent = 0
            n = 0
            for p, q in zip(path["path"], path["path"][1:]):
                delta = [abs(x - y) for x, y in zip(p, q, strict=True)]
                consistent(
                    max(delta) == 1
                    and (not delta[2] or p[0] == q[0] == 3)
                    and q in chapter()["floor"] + chapter()["entry"],
                    "invalid step",
                )
                spent += span(p, q, grid, n)
                n += sum(delta) > 1
            consistent(
                pts[by] == path["path"][0]
                and path["p"] == path["path"][-1]
                and spent == path["paid"]
                and spent + j["rise"] <= v["profile"]["speed"],
                "missing approach",
            )
            pts[by] = path["p"]
        consistent(
            span(pts[by], pts[k], grid)
            == j["feet"]
            <= (60 if name == "Healing Word" else 5),
            "distance",
        )
        if name == "Lay on Hands":
            require(lay[by] > 0 and not j["dice"], "invalid pool")
            n = min(5, lay[by])
            lay[by] -= n
        else:
            require(
                fees and name in ("Healing Word", "Cure Wounds"), "unpaid treatment"
            )
            q = fees.pop(0)
            owner, source_id, label = json.loads(q[8])
            require(
                q[:6] == [raw["arrival"] + last, by, k, name, "slot", 1]
                and q[6] == slots[by]
                and slots[by][0] > 0
                and owner == by
                and source_id == v["sourceId"]
                and label in v["rules"]
                and json.loads(label)[-1] == name
                and "slot" in v["rules"][label]["families"],
                "incorrect spell",
            )
            slots[by][0] -= 1
            require(q[7] == slots[by], "incorrect debit")
            require(
                j["dice"]
                == [
                    roll(
                        seed,
                        4 if name == "Healing Word" else 8,
                        "den-late",
                        by,
                        name,
                        k,
                        i,
                    )
                    for i in range(2)
                ],
                "different cure",
            )
            n = sum(j["dice"]) + v["profile"]["prime"]
            c["slots"] += 1
        hp[k] = min(cards[k]["profile"]["hp"], n)
        require(
            j["amount"] == n
            and hp[k] == j["hp"]
            and j["after"] == [lay[by], slots[by]],
            "different healing",
        )
        restored.add(k)
        last += 6
        c["treated"] += 1
    require(
        last == event["immediate"]
        and not fees
        and all(hp[v["id"]] == v["hp"] for v in event["direct"]),
        "unpaid time",
    )
    c["mobileNow"] += int(all(hp.values()))
    c["beforeExtraAid"] += int(len(aid["awake"]) == 4)
    clock = {}
    for _, t, actor, what, *x in b["events"]:
        if what == "foe-attack" and not x[15]:
            clock.pop(x[1], None)
        if what == "death" and x[6]:
            clock[actor] = t
        if what == "heal":
            clock.pop(x[0], None)
        if what == "aid" and x[2]:
            clock[x[0]] = t
    for _, _, t, actor, what, *x in aid["rows"]:
        if what == "dying" and x[6]:
            clock[actor] = t
        if what == "restore":
            clock.pop(x[0], None)
        if what == "aid" and x[3]:
            clock[x[0]] = t
    require(
        {r[0] for r in event["wakes"]} == set(aid["stable"]) - restored, "unattended"
    )
    for k, then, hours, due in event["wakes"]:
        require(
            not hp[k]
            and clock[k] == then
            and then <= event["start"]
            and hours == roll(seed, 4, "den-wake", k, then)
            and due == then + 3600 * hours >= last,
            "impossible wake",
        )
        if due >= 259200:
            require(why == "observation" and event["at"] == last, "expired watch")
            return c
        hp[k] = 1
        last = due
    require(
        event["awake"] == last
        and all(hp[v["id"]] == v["hp"] > 0 for v in event["onFeet"]),
        "no awakening",
    )
    wait = last - event["immediate"]
    c["waited"] += int(bool(wait))
    c["beyondHour"] += int(wait > 3600)
    c["waitSeconds"] += wait
    pause = event["pause"]
    need = [
        k
        for k in hp
        if hp[k] * 2 <= cards[k]["profile"]["hp"]
        and hp[k] + 2 < cards[k]["profile"]["hp"]
        and hd[k] > 0
    ]
    require(bool(pause) == bool(need), "unearned short rest")
    if pause:
        require(
            pause["need"] == need
            and pause["start"] == pause["since"] == last
            and last + 3600 == pause["end"]
            and len(pause["payments"]) == 4
            and {q[0] for q in pause["payments"]} == hp.keys(),
            "earlier restoration",
        )
        c["rested"] += 1
        last += 3600
        for k, faces, con, before, dice, z, kind in pause["payments"]:
            a = cards[k]["profile"]
            require(
                before[:3] == [hp[k], hd[k], slots[k]]
                and before[5] == lay[k]
                and con == a["stat"][2]
                and faces == a["hitDieFaces"]
                and dice
                == [
                    roll(raw["seed"], faces, "H6-shelter", k, n)
                    for n in range(len(dice))
                ]
                and len(dice) == int(hp[k] + 2 < a["hp"] and hd[k] > 0),
                "unknown rest die",
            )
            hp[k] = min(a["hp"], hp[k] + sum(max(1, f + con) for f in dice))
            hd[k] -= len(dice)
            require(
                z[:2] == [hp[k], hd[k]] and z[5] == lay[k] and z[9:11] == before[9:11],
                "invalid recovery",
            )
            if z[2] != slots[k]:
                require(
                    a["cls"] == "Warlock"
                    or a["cls"] == "Wizard"
                    and not before[11]
                    and dict(before[10]).get("Spellbook"),
                    "invented resources",
                )
                require(
                    len(z[2]) > 0
                    and z[2][1:] == slots[k][1:]
                    and z[2][0] == slots[k][0] + 1,
                    "extra slot",
                )
                c["returnedSlot"] += 1
            slots[k] = z[2][:]
            c["dice"] += len(dice)
    if why == "observation":
        require(last == event["at"] >= 259200, "wrong terminal time")
        return c
    last += 6
    low = [k for k in hp if hp[k] * 2 <= cards[k]["profile"]["hp"]]
    require(
        bool(low) == bool(event.get("request")) == bool(event.get("loan")),
        "unfounded offer",
    )
    if low:
        q = event["request"]
        pawn = event["loan"]
        k = q["patient"]
        require(
            k in low
            and q["by"] == speaker
            and q["at"] == last
            and q["before"] == hp[k],
            "imagined offer",
        )
        last += 6
        dice = [roll(seed, 4, "den-loan", k, z) for z in [1, 2]]
        add = min(sum(dice) + 2, cards[k]["profile"]["hp"] - hp[k])
        require(
            pawn
            == dict(
                requestedAt=last,
                at=last + 12,
                dice=dice,
                recipient=k,
                owner="Yeemik",
                remaining=0,
                hp=hp[k] + add,
                gained=add,
            ),
            "unpaid draught",
        )
        c["asked"] += 1
        c["extraOnly"] += add
    require(
        why == "can-continue"
        and event["at"] == last
        and event["lightLeft"] == max(0, gate["source"]["until"] - last),
        "unpaid clock",
    )
    for before, v in zip(event["before"], event["after"], strict=True):
        k = before["id"]
        require(
            v["id"] == k
            and v["hp"] == hp[k]
            and hd[k] == v["hd"]
            and lay[k] == v["lay"]
            and slots[k] == v["slots"]
            and v["ammo"] == before["ammo"]
            and v["gear"] == before["gear"],
            "unfunded resources or loan",
        )
    c["noLight"] += int(not event["lightLeft"])
    c["throughHour"] += int(last - event["termsAt"] <= 3600)
    return c


def run():
    previous = read(home / "halt-aid.json")
    require(
        not previous["eligible"]
        and previous["primary"] == "square"
        and not previous["quarantined"],
        "bad parent",
    )
    totals = defaultdict(Counter)
    observation = {}
    defects = {}
    for side, origin in [
        ("ranged", source),
        ("close", source / "history-first/near-travel"),
    ]:
        tokens = defaultdict(list)
        for j in range(572):
            raw = json.loads(
                gzip.decompress((origin / "road-2" / f"{j}.gz").read_bytes())
            )["rows"]
            door = packet(home, "den-ready", side, j)
            for label, battle, aid in [
                ("terms-after", "den-view", "den-rescue"),
                ("terms-early", "den-talk", "den-rescue-talk"),
            ]:
                packs = {
                    tag: packet(home, tag, side, j) for tag in [battle, aid, label]
                }
                for tag, records in packs.items():
                    require(len(records) == 8, "missing party")
                    tokens[tag].append([j, digest(records)])
                byRule = {mode: {} for mode in MODES}
                for i, x in enumerate(raw):
                    byRule[x["ruler"]][x["edition"], x["role"]] = i

                def audit(
                    mode,
                    key,
                    i,
                    packs=packs,
                    label=label,
                    battle=battle,
                    aid=aid,
                    raw=raw,
                    door=door,
                    side=side,
                    j=j,
                ):
                    try:
                        c = inspect(
                            raw[i],
                            door[i],
                            packs[battle][i],
                            packs[aid][i],
                            packs[label][i],
                        )
                    except Exception:
                        print(side, j, i, label, flush=True)
                        raise
                    for wave in (j // 286 + 1, "all"):
                        totals[side, *key, mode, label, wave].update(c)

                v = choose(byRule, audit)
                if v["quarantined"]:
                    defects[f"{side}-{j}-{label}"] = v["quarantined"]
        for which, proof in tokens.items():
            key = side + "-" + which
            signature = digest(proof)
            m = read(home / which / side / "ready.json")
            require(
                not m["eligible"]
                and m["proof"] == signature
                and m["variant"] == side
                and (m["first"], m["last"]) == (0, 572)
                and m["chamber"]
                == (
                    "request"
                    if which in ("den-rescue-talk", "den-talk", "terms-early")
                    else "corners"
                ),
                "unaligned panel",
            )
            if not which.startswith("terms-"):
                require(previous["observed"][key] == signature, "different therapy")
            observation[key] = signature
    for k, q in totals.items():
        if k[-1] == "all" and k[1] == "XMM" and k[3] == "square":
            print(k, q)
    data = dict(
        eligible=False,
        earlier=digest(previous),
        observed=observation,
        quarantined=defects,
        primary="alternating" if defects else "square",
        summary=[[*k, q] for k, q in totals.items()],
    )
    (home / "den-terms.json").write_bytes(encode(data))
    print(digest(data))


if __name__ == "__main__":
    run()
