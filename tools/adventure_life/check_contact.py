"""Read through the fork and first contact. Unseen or unimplemented returns have no score."""

import gzip
import json
import os
from collections import Counter, defaultdict
from fractions import Fraction
from functools import lru_cache
from pathlib import Path

from strength.adventure import town_loss
from strength.adventure.chain_catalog import require
from strength.adventure.cordon_grants import roll
from strength.adventure.scout_verify import roll_check
from strength.adventure.validation import digest, encode, verify_bundle

root = Path(os.environ["LC"])


def read(name, index):
    return json.loads(
        gzip.decompress((root / name / (str(index) + ".gz")).read_bytes())
    )


@lru_cache(maxsize=1)
def authoritative():
    package = root / "level-one"
    tag = (package / "address").read_text().strip()
    verify_bundle(package / tag, tag)
    return json.loads((package / tag / "packet.json").read_bytes())["selections"]


def verify_caster(x, by, name, bill, channel):
    slots = {"Healing Word": "bonus", "Cure Wounds": "main", "Shield": "reaction"}
    require(name in slots and slots[name] == channel, "unknown action channel")
    tag = x["picks"][int(by.removeprefix("seat"))]
    source = authoritative().get(tag)
    require(source is not None, "no class spell authority")
    actor, selection, grant = json.loads(bill)
    require((actor, selection) == (by, source["sourceId"]), "wrong spell source")
    spec = source["rules"].get(grant)
    prepared = source["profile"]["known"]
    require(
        spec
        and "slot" in spec["families"]
        and name in prepared
        and any(
            g["resource"] == name and g["id"] == grant and g["route"] == "prepared"
            for g in source["access"]["planner"]["grants"]
        ),
        "unselected spell",
    )
    return source


def distance(a, b, alt):
    x, y = sorted(abs(i - j) for i, j in zip(a, b, strict=True))
    return 5 * (y + int(alt) * (x // 2))


def path_cost(step, phase, alt):
    pos = step["start"]
    cost = 0
    for part in step["path"]:
        to = part["point"]
        dx, dy = [abs(a - b) for a, b in zip(pos, to, strict=True)]
        require(max(dx, dy) == 1 and to[0] <= 10, "step outside the checked bank")
        diag = dx * dy
        amount = 5 * (1 + int(alt) * diag * (phase % 2))
        require(part["step"] == amount, "diagonal price")
        phase += diag
        cost += amount
        pos = to
    require(step["end"] == pos and step["paid"] == cost == step["need"], "overrun")
    return cost, phase


def audit_post(x, t, look, shot):
    counts = Counter(starts=1)
    k = x["slot"]
    require(
        t["start"] < t["at"]
        and t["mileage"] <= 28800
        and all(t["driver"] not in a[4] and a[5] <= 28800 for a in t["legs"]),
        "stale crew",
    )
    require(t["mode"] == "split" or t["driver"] is None, "unauthorized driver")
    roster = {m["id"]: m for m in t["after"]}
    require(
        all(a["id"] != t["driver"] for a in t["before"] + t["after"]), "driver was used"
    )
    cash = 4000 if t["mode"] == "deliver" else 0
    for at, action, payload in t["memo"]:
        if action in ("purchase", "Sickle"):
            require(payload[0] in roster and t["mode"] == "deliver", "stock")
            if action == "purchase":
                require(
                    payload[1] < 20
                    and payload[1] == payload[3]
                    and payload[2] == 20
                    and payload[4] == 100,
                    "ammunition",
                )
            else:
                require(payload[1:] == [100, 200], "sickle")
            cash -= 100
        if action in ("snare", "pit") and payload["result"] != "guided":
            require(
                payload["roll"] == roll(x["seed"], 20, "1A-road", action, "notice"),
                "observed later trap",
            )
            seen = payload["roll"] + payload["perception"] >= 15
            require(
                seen == (payload["result"] == "seen")
                and seen == ("save" not in payload),
                "sight before save",
            )
            if not seen:
                require(
                    payload["save"] == roll(x["seed"], 20, "1A-road", action, "save")
                    and (payload["save"] + payload["dex"] >= 10)
                    == (payload["result"] == "saved"),
                    "wrong save",
                )
        if action in ("land", "fall"):
            where, key = ("snare", "drop") if action == "land" else ("pit", "damage")
            require(payload[2] == roll(x["seed"], 6, "1A-road", where, key), "fall")
    require(t["lootCp"] == cash >= 0, "payment mismatch")
    if t["stop"] != "mouth":
        require(
            t["stop"] == look["earlier"] == shot["stop"] and t["mode"] == "robbed",
            "unknown pause",
        )
        counts["beforeEntry"] += 1
        return counts
    m = {v["id"]: v for v in look["members"]}
    require(
        t["at"] == look["start"]
        and set(m) == set(roster)
        and all(
            m[w]["hp"] == r["life"][0]
            and m[w]["max"] == r["life"][1]
            and m[w]["ac"] == r["armor"]
            for w, r in roster.items()
        ),
        "unearned restoration",
    )
    lead = look["lead"]
    expected = max(
        m.values(), key=lambda a: (a["stealth"], Fraction(a["hp"], a["max"]), a["ac"])
    )
    require(lead == expected["id"], "wrong departure order")
    noticed = roll_check(x["seed"], m[lead], look["outgoing"], False)
    alternate = x["ruler"] == "alternating"
    require(
        len(look["steps"]) == 1 + int("incoming" in look)
        and look["at"] == look["start"] + 6 * len(look["steps"]),
        "time",
    )
    require(
        look["help"] == bool(look["promises"])
        and all(o["by"] != lead and o["by"] in m for o in look["promises"]),
        "absent or self rescue",
    )
    for promise in look["promises"]:
        if promise["path"]:
            require(
                sum(v["step"] for v in promise["path"]) <= m[promise["by"]]["speed"]
                and distance(promise["path"][-1]["point"], [11, 13], alternate) <= 5,
                "not reachable",
            )
    support = look["help"] and not look["atDistance"]
    counts["moreOptions"] += support
    counts["changedPlan"] += look["previous"] != look["request"]
    contact = (
        "outbound"
        if noticed
        else "chosen"
        if look["request"] == "commit"
        else "inbound"
        if roll_check(x["seed"], m[lead], look["incoming"], True)
        else "unseen"
    )
    require(contact == look["origin"], "outgoing and return confused")
    if contact == "unseen":
        require(shot["stop"] == "back-with-report", "unearned contact")
        counts["away"] += 1
        return counts
    require(
        shot["stop"] == "turn-two" and shot["at"] == look["at"] + 6,
        "wrong observation window",
    )
    counts["contact"] += 1
    counts["extraContact"] += support
    timeline = shot["entry"]
    positions = {name: j for j, (name, *_) in enumerate(timeline)}
    require(
        set(positions) == set(m) | {"watch-a", "watch-b", "watch-chief"}
        and len(timeline) == len(positions),
        "wrong attendance",
    )
    require(
        [v[2] for v in timeline] == sorted((v[2] for v in timeline), reverse=True),
        "initiative order",
    )
    actions = shot["logs"]
    before = {v[0]: v for v in shot["before"]}
    after = {v[0]: v for v in shot["after"]}
    hp = {w: v[1] for w, v in before.items()}
    slots = {w: list(v[6]) for w, v in before.items()}
    lay = {w: v[7] for w, v in before.items()}
    moving = {w: v[8] for w, v in before.items()}
    distances = Counter()
    phases = Counter()
    fees = Counter()
    reactions = Counter()
    paid_action = set()
    require(set(before) == set(after) == set(m), "replaced actor")
    for who, st in before.items():
        previous = roster[who]
        require(
            (st[1], st[6], st[7])
            == (previous["life"][0], previous["slots"], previous["stock"][2]),
            "opening resource change",
        )
    for sec, by, target, name, route, rank, opening, end, grant, channel in shot[
        "bills"
    ]:
        require(
            by in m
            and target in m
            and slots[by] == opening
            and route == "slot"
            and rank == 1
            and opening[0] > 0
            and json.loads(grant)[0] == by,
            "custody",
        )
        verify_caster(x, by, name, grant, channel)
        tick = sec - x["arrival"]
        require(
            look["at"] <= tick < shot["at"] and (by, channel, tick) not in paid_action,
            "unbound payment time",
        )
        paid_action.add((by, channel, tick))
        slots[by][0] -= 1
        require(end == slots[by], "expenditure mismatch")
        if name != "Shield":
            fees[by, target, name, tick] += 1
        else:
            require(channel == "reaction" and target == by, "wrong shield")
            reactions[by, tick] += 1
    cleared = 0
    first = None
    second = None
    # Six seconds are divided among up to seven turns. Initiative order
    # distinguishes a trigger before the owner's turn from one after it.
    guarded = set()
    past = -1
    for s, who, k, r in actions:
        require(positions[who] >= past, "reversed initiative")
        past = positions[who]
        require(
            s == look["at"] + 6 * positions[who] // len(positions),
            "out-of-order effect",
        )
        if k == "attack":
            (
                person,
                kind,
                ran,
                faces,
                number,
                ac,
                firstHit,
                landed,
                amount,
                old,
                new,
                dead,
            ) = r
            require(
                hp[person] == old > 0
                and max(0, old - amount) == new
                and (amount > 0) == landed
                and (not landed or firstHit),
                "bad damage",
            )
            natural = number - (2 if kind == "Javelin" else 4)
            require(
                natural in faces
                and len(faces) in (1, 2)
                and all(1 <= v <= 20 for v in faces),
                "different attack die",
            )
            phase = (person, positions[who] > positions[person])
            require(ac == m[person]["ac"], "base AC changed")

            def hits(shield, natural=natural, number=number, ac=ac):
                return natural == 20 or (
                    natural != 1 and number >= ac + 5 * int(shield)
                )

            require(firstHit == hits(phase in guarded), "stale or missing Shield")
            if firstHit and natural < 20 and reactions[person, s]:
                require(phase not in guarded, "second reaction before next turn")
                reactions[person, s] -= 1
                guarded.add(phase)
            require(landed == hits(phase in guarded), "reaction changed wrong attack")
            hp[person] = new
            if person == lead and not new and first is None:
                first = positions[who]
        elif k == "save":
            require(hp[who] == 0, "a standing actor rolled for death")
            hp[who] = r[3]
        elif k in ("approach", "vacate"):
            path = r[1] if k == "approach" else r[2]
            require(
                path["start"] == moving[who]
                and path["end"] not in [v for w, v in moving.items() if w != who],
                "blocked landing",
            )
            paid, phases[who] = path_cost(path, phases[who], alternate)
            distances[who] += paid
            require(distances[who] <= m[who]["speed"], "speed exceeded")
            moving[who] = path["end"]
            if k == "vacate":
                cleared += 1
        elif k == "healed":
            patient, name, paid, restored, final = r
            require(
                not hp[patient]
                and 0 < hp[who]
                and final == min(m[patient]["max"], restored),
                "heal",
            )
            require(
                distance(moving[who], moving[patient], alternate)
                <= (60 if name == "Healing Word" else 5),
                "healing range",
            )
            if name == "Lay on Hands":
                lay[who] -= paid
                require(restored == paid and lay[who] >= 0, "paladin pool")
            else:
                require(
                    name in ("Cure Wounds", "Healing Word") and paid == 1,
                    "bad paid effect",
                )
                sides = 4 if name == "Healing Word" else 8
                n = sum(
                    roll(x["seed"], sides, "post-entry", "restore", who, patient, i)
                    for i in (0, 1)
                )
                pick = x["picks"][int(who.removeprefix("seat"))]
                require(
                    n + authoritative()[pick]["profile"]["prime"] == restored,
                    "wrong healing dice",
                )
                fees[who, patient, name, s] -= 1
            hp[patient] = final
            if patient == lead and second is None:
                second = positions[who]
    for w, v in after.items():
        require(
            (v[1], v[6], v[7], v[8]) == (hp[w], slots[w], lay[w], moving[w]),
            (
                "post state diverged",
                x["index"],
                x["role"],
                x["edition"],
                x["ruler"],
                w,
                v,
                (hp[w], slots[w], lay[w], moving[w]),
            ),
        )
    require(all(v == 0 for v in fees.values()), "unbalanced spells")
    require(not +reactions, "missing reaction trigger")
    counts["steppedAside"] += bool(cleared)
    counts["leadRaised"] += second is not None
    if support and first is not None:
        counts["drop"] += 1
        if second is not None:
            require(first < second, "reversed aid")
            counts["restored"] += 1
            counts["uprightAtRoundEnd"] += bool(hp[lead])
            if second < positions[lead]:
                ownEvent = next((r[2] for r in actions if r[1] == lead), None)
                require(
                    ownEvent in ("stand", "save", None), "unobserved recovery timing"
                )
                counts["stoodForOwnTurn" if ownEvent == "stand" else "lostAgain"] += 1
            counts[
                "beforeOwn"
                if first < second < positions[lead]
                else "afterLostTurn"
                if first < positions[lead]
                else "actedBeforeHit"
            ] += 1
        elif all(positions[who["by"]] < first for who in look["promises"]):
            counts["rescuersActed"] += 1
        else:
            counts["other"] += 1
    return counts


def run():
    rows = defaultdict(Counter)
    fingerprints = []
    require(town_loss.prices()["Sickle"]["cp"] == 100, "changed shop price")
    for j in range(572):
        group = zip(
            read("road-2", j)["rows"],
            read("to-entrance-3", j),
            read("scouting-2", j),
            read("shots-2", j),
            strict=True,
        )
        for n, (r, t, s, shot) in enumerate(group):
            stats = audit_post(r, t, s, shot["result"])
            key = (r["edition"], r["ruler"], r["role"])
            for wave in ("all", 1 + j // 286):
                rows[key + (wave,)].update(stats)
            fingerprints.append((j, n, digest(r), digest(t), digest(s), digest(shot)))
    public = [[a, b, c, w, q] for (a, b, c, w), q in rows.items()]
    if os.environ.get("LIFE_FORK") != "close":
        trial = os.environ.get("LIFE_ROAD_AID", "historical")
        if trial == "historical":
            original_examples(rows)
        else:
            require(trial in ("next", "nearby", "reach"), "unknown first aid policy")
            # Historical regression cases are an assertion about a particular
            # road result, not a target to reproduce after changing that result.
            require(
                all(q.get("firstAid") == trial for q in read("road-2", 209)["rows"]),
                "unmatched policy",
            )
            previous = json.loads(
                (root.parent / ("road-care-" + trial + ".json")).read_bytes()
            )
            old = Path(os.environ["LIFE_ROAD_BASE"])
            archive = json.loads((old / "contact.json").read_bytes())
            require(
                previous["primary"] == "square"
                and not previous["quarantined"]
                and previous["case"] == trial
                and not previous["eligible"]
                and previous["observed"]
                == json.loads((root / "road.json").read_bytes())["receipts"]
                and previous["old"]
                == json.loads((old / "road.json").read_bytes())["receipts"]
                and archive["proof"]
                == digest(
                    json.loads(
                        gzip.decompress((old / "contact-inputs.json.gz").read_bytes())
                    )
                ),
                "unregistered previous result",
            )
            prior = {(e, g, r, w): Counter(v) for e, g, r, w, v in archive["summary"]}
            original_examples(prior, old)
    finish(fingerprints, public)


def original_examples(rows, prior=root):
    compare = rows["XMM", "square", "Ref", "all"]
    require(
        [
            compare[k]
            for k in (
                "moreOptions",
                "changedPlan",
                "drop",
                "restored",
                "rescuersActed",
                "stoodForOwnTurn",
            )
        ]
        == [168, 126, 63, 24, 39, 8],
        "revisit field comparison",
    )
    item = json.loads(gzip.decompress((prior / "shots-2/209.gz").read_bytes()))[1][
        "result"
    ]
    require(
        [x[1] for x in item["logs"] if x[2] == "vacate"] == ["seat3", "seat0"]
        and item["after"][1][1] == 10
        and item["after"][2][6][0] == 1,
        "recovery regression",
    )


def finish(fingerprints, public):
    assert len(fingerprints) == 4576 and len(public) == 24
    for k in public:
        v = k[-1]
        require(
            v["starts"] == v["contact"] + v["beforeEntry"] + v["away"], "missing field"
        )
        if k[3] == "all":
            print(k[:3], v)
    (root / "contact.json").write_bytes(
        encode(dict(eligible=False, summary=public, proof=digest(fingerprints)))
    )
    (root / "contact-inputs.json.gz").write_bytes(
        gzip.compress(encode(fingerprints), mtime=0)
    )


if __name__ == "__main__":
    run()
