"""Actual grants and the exact question/deadline are independent checks."""

import gzip
import json
import os
import sys
from collections import Counter, defaultdict
from fractions import Fraction as F
from pathlib import Path

from strength.adventure.chain_catalog import read, require
from strength.adventure.cordon_grants import roll
from strength.adventure.validation import digest, encode, verify_bundle

root = Path(os.environ["PHASE"])


def family(d):
    return {g["id"]: g for g in d}


def costs(u, options):
    for k in ("intervention", "wish", "wishArcanum", "grand"):
        casters = sorted(x for x, route in options if route == k)
        if casters:
            return casters[roll(u, len(casters), "room7", "first", k) - 1], k
    return None, None


def key(i):
    return "seat" + str(i)


def evaluate(home, limit=572):
    facts = json.loads((root / "forms.json").read_bytes())
    packet = Path(os.environ["LC"]) / "bound" / facts["edition"]
    verify_bundle(packet, facts["edition"])
    chars = json.loads((packet / "packet.json").read_bytes())
    hd = chars["selections"]
    manifest = json.loads((packet / "adventure/lineup.json").read_bytes())
    source = read(
        "adventure/adventure-wdmm.json",
        "/adventureData/0/data/23/entries/3/entries/8/entries",
    )
    require(
        "Speaking Melair's name" in source[6]
        and "Melair" in source[5]
        and "1 minute" in source[6],
        "review destination",
    )
    focus = {k: family(t) for k, t in facts["groups"].items()}
    focus["Ref"] = {
        "Ref": dict(
            weight="1", old={"ordinary": {"key": manifest["picks"]["Ref"][0][0]}}
        )
    }
    bands = defaultdict(Counter)
    markers = []
    num = 0
    applications = Counter()
    for j in range(limit):
        test = json.loads(gzip.decompress((home / f"{j}.gz").read_bytes()))
        seed, slot, partners = manifest["companions"][j]
        has_peer = bool(facts["companions"][j][-1])
        expected = {
            (owner, n, initial, peer)
            for owner, v in focus.items()
            for n in v
            for initial in ([None] if owner == "Ref" else [0, 1])
            for peer in ([0, 1] if has_peer else [None])
        }
        for case in test:
            who, n, delay, peer = (
                case["name"],
                case["id"],
                case["ownDelay"],
                case["allyDelay"],
            )
            code = (who, n, delay, peer)
            require(code in expected, "missing or repeated case")
            expected.remove(code)
            g = focus[who][n]
            p = F(g["weight"])
            require(
                g["weight"] == case["w"]
                and (case["seed"], case["index"], case["hero"]) == (seed, j, slot),
                "mispaired seed or mass",
            )
            cards = partners.copy()
            cards[slot] = g["old"]["ordinary"]["key"]
            require(cards == case["picks"], "party changed")
            warlock = None
            eligible = []
            balance = []
            for pos, card in enumerate(cards):
                v = hd.get(card, chars["control"])
                body = v["profile"]
                cls = body["cls"]
                due = delay if pos == slot else peer
                if cls == "Warlock":
                    require(
                        "Contact Other Plane" in body["known"]
                        and "Contact Other Plane" in body["free"],
                        "no initial free contact",
                    )
                    warlock = key(pos)
                if cls == "Cleric" and due == 0:
                    eligible.extend([[key(pos), "intervention"], [key(pos), "grand"]])
                if "Wish" in body["known"] and body["slots"][8]:
                    eligible.append([key(pos), "wish"])
                balance.append(
                    [
                        bool(cls == "Cleric" and due == 0),
                        list(body["slots"]),
                        due if cls == "Cleric" else 0,
                    ]
                )
            require(
                case["before"] == balance and sorted(case["legal"]) == sorted(eligible),
                "missing legal option or stale card",
            )
            if warlock:
                require(
                    case["patron"]
                    == dict(
                        owner=warlock,
                        rule="XPHB:5etools-src/data/class/class-warlock.json#/classFeature/26",
                        elapsed=60,
                    ),
                    "wrong patron",
                )
            else:
                require(case["patron"] is None, "invented answer")
            payer, route = costs(seed, eligible)
            require(
                route in (None, "intervention", "wish"), "unneeded greater intervention"
            )
            if payer:
                pos = int(payer[-1])
                if route == "intervention":
                    balance[pos][0] = False
                    balance[pos][2] = 1
                else:
                    balance[pos][1][8] -= 1
            require(case["after"] == balance, "non-payer changed")
            all_labels = set()
            for item in case["branches"]:
                label = item["case"]
                all_labels.add(label)
                direct = (
                    label == "memory"
                    or label == "informed-patron"
                    and warlock is not None
                )
                use = bool(payer and not direct)
                discussed = bool(warlock and label != "memory")
                require(item["patronUsed"] == discussed, "wrong provenance")
                if use:
                    by, cost, grant = item["payment"]
                    seat, uid, local = json.loads(grant)
                    src = hd[cards[int(by[-1])]]
                    require(
                        payer == by == seat
                        and cost == route
                        and src["sourceId"] == uid
                        and json.loads(local) == ["party-feature", route, "Divination"]
                        and route in src["rules"][local]["families"],
                        "unbound payer",
                    )
                else:
                    require(not item["payment"], "fabricated cost")
                done = bool(direct or use and label != "obscure-reply")
                require(
                    item["time"] == 60 * discussed + 6 * use + 30 * done
                    and bool(item["opening"]) == done,
                    "lost time or unverified reply",
                )
                if done:
                    z = item["opening"]
                    require(
                        z["reply"] == "Melair"
                        and z["spoke"] == 6
                        and z["arrivals"] == [[key(i), 12 + i * 6] for i in range(4)],
                        "unsigned arrival",
                    )
                for support in [peer] if has_peer else [0, 1]:
                    for wave in (0, 1 + j // 286):
                        b = bands[who, delay, support, label, wave]
                        b["starts"] += p
                        b["arrived"] += p * done
                        b["asked"] += p * use
                        b["patron"] += p * discussed
                        b["ninth"] += p * (use and route == "wish")
                        b["own"] += p * (use and payer == key(slot))
                        b["companionDI"] += p * (
                            use and payer != key(slot) and route == "intervention"
                        )
            require(
                all_labels
                == {"memory", "informed-patron", "unclear-patron", "obscure-reply"}
                and len(case["branches"]) == 4,
                "missing information condition",
            )
            applications[route or "none"] += 1
            num += 1
        require(not expected, "partial rotation")
        markers.append([seed, digest(test)])
    rows = []
    for k, d in bands.items():
        who, delay, by, label, wave = k
        if limit == 572:
            require(d["starts"] == (572 if not wave else 286), "wrong denominator")
        rows.append([who, delay, by, label, wave, {m: str(v) for m, v in d.items()}])
        if not wave and label == "unclear-patron":
            print(k, d["arrived"], d["own"], d["companionDI"], d["ninth"])
    if limit == 572:
        require(num == 17600, "changed count")
        result = dict(
            cases=num,
            methods=applications,
            proof=digest(markers),
            target=facts["source"]["4D"],
            tables=rows,
            eligible=False,
        )
        (root / (home.name + "-results.json")).write_bytes(encode(result))
        print(num, digest(result))


if __name__ == "__main__":
    evaluate(root / sys.argv[1], int(sys.argv[2]) if len(sys.argv) > 2 else 572)
