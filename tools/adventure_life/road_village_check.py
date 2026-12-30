"""Keep all independent starts through this conditional 1A policy. No grade."""

import sys
from collections import Counter, defaultdict
from pathlib import Path

from strength.adventure.chain_catalog import require
from strength.adventure.grid_policy import MODES, choose
from strength.adventure.validation import digest, encode

from area_slope import check as splash
from den_care_check import verify as treatment
from den_check import entrance, stage
from den_delivery import account
from den_pools_check import observe
from den_stair_check import check as stairs
from den_supply_check import verify as supplies
from den_terms_check import inspect as terms
from road_care_check import pack
from village_facts import config
from west_care_check import check_again, check_transport
from west_check import arrival, entry, packet, read, source, stamp
from west_check import verify as reviewWest
from west_geometry import scene


# Event order is checked even for journeys with no credited outcomes.
def audit(
    r, earlier, f, v, *, poolsGone=(), chiefGone=(), offered=None, current_load=None
):
    keys = set(["west", "move", "upper"])
    status = Counter(starts=1)

    def done(why):
        require(set(v) == keys, "bad branch")
        status["end-" + why] += 1
        return status

    a, m, z = [v[k] for k in ("west", "move", "upper")]
    approach = {k: x for k, x in a.items() if k not in ("battle", "choosing")}
    arrival(approach, r, earlier, True)
    reviewWest(r, a, approach, True)
    if "battle" in a:
        scene(r, a)
        splash(a)
        status["onSlope"] += 1
    check_transport(a, m, r)
    check_again(r, a, m, z, "shared")
    if "follow" in z:
        scene(r, dict(battle=z["follow"]))
    receipt = bool(
        earlier[0]["priorReceipt"] or earlier[0].get("wagon", {}).get("confirmed")
    )
    require(not receipt or r["result"] == "road-clear", "detached receipt")
    status["signed"] += int(receipt)
    status["first"] += int(bool(earlier[0]["priorReceipt"]))
    status["paidLater"] += int(bool(earlier[0].get("wagon", {}).get("confirmed")))
    status["roadKO"] += int(any(q[3] == "harm" and q[4][-1] for q in r["tape"]))
    status["roadHelp"] += int(any(q[3] == "combat-first-aid" for q in r["tape"]))
    status["robbery"] += int(r["result"] == "robbed")
    status["split"] += int(earlier[0]["mode"] == "split")
    status["atPost"] += int("initial" in f)
    status["noActor"] += int(f["stop"] == "no-actor")
    status["firstHeld"] += int(f["stop"] == "post-held")
    status["wolfOpen"] += int(f["stop"] == "wolf-released")
    if z["reason"] not in ("already-up", "returned-upper"):
        if z["reason"] == "before-west":
            if a["stop"] == "no-complete-departure":
                return done("first/" + earlier[0]["status"] + "/" + f["stop"])
            return done("approach/" + a["stop"])
        return done("slope/" + z["reason"])
    keys.add("gate")
    status["upper"] += 1
    gate = v["gate"]
    entrance(r, a, z, gate)
    require(gate["cargo"] == receipt, "earlier cargo changed")
    if gate["reason"] != "at-door":
        return done("entrance/" + gate["reason"])
    keys.add("phase")
    b = v["phase"]
    s = stage(r, gate, b, "den-view")
    status["inside"] += 1
    status["dangerDen"] += int(s["falls"] > 0)
    if b["fight"]["reason"] not in ("parley", "hearing"):
        return done("den/" + b["fight"]["reason"])
    keys.update(["after", "pact"])
    after = v["after"]
    pact = v["pact"]
    treatment(r, b, after)
    terms(r, gate, b, after, pact)
    status["parley"] += 1
    if pact["reason"] != "can-continue":
        return done("pact/" + pact["reason"])
    keys.add("issued")
    stock = v["issued"]
    supplies(r, gate, a, pact, stock, offered=offered)
    if stock["reason"] != "provisioned":
        return done("gear/" + stock["reason"])
    keys.add("water")
    water = v["water"]
    observe(r, stock, water, absent=poolsGone)
    status["water"] += 1
    if water["reason"] != "cleared":
        return done("water/" + water["reason"])
    keys.add("high")
    high = v["high"]
    passage = stairs(r, water, high, False, absent=chiefGone)
    status["upperFight"] = passage["entered"]
    status["clearedChief"] = passage["proofPossible"]
    if not passage["proofPossible"]:
        return done("H8/" + ("escaped" if passage["fled"] else high["reason"]))
    keys.add("home")
    end = v["home"]
    y = account(r, high, gate, pact, stock, end, current_load=current_load)
    status["released"] = y["freed"]
    status["delivered"] = y["escorted"]
    status["living"] = y["allOriginal"]
    status["both"] = y["both"]
    require(status["both"] == status["delivered"] * status["signed"], "borrowed result")
    return done("return/" + end["reason"])


def check(batch, policy, old=None):
    anchor = read(entry / "symmetric-report.json")
    require(
        policy in ("historical", "next")
        and not anchor["eligible"]
        and read(batch / "sources.json") == config(),
        "unexpected basis",
    )
    timetable = read(source / "full-queue.json")["openings"]
    shots = read(entry / "travel-report.json")
    truce = read(entry / "return-one-report.json")
    revisit = read(entry / "revisit-report.json")
    require(
        digest(shots) == truce["source"]
        and digest(truce) == revisit["parent"]
        and digest(revisit) == anchor["parent"],
        "bad prior",
    )
    summary = defaultdict(Counter)
    markers = defaultdict(Counter)
    failed = {}
    tags = {}
    for side, g in (
        ("ranged", source),
        ("close", source / "history-first/near-travel"),
    ):
        root = batch / side
        sign = read(root / "manifest.json")
        require(
            not sign["eligible"]
            and sign["scenario"] == policy
            and sign["side"] == side
            and sign["source"] == digest(anchor)
            and sign["config"] == digest(config())
            and sign["actors"] == (g / "level-one/address").read_text(),
            "bad proof",
        )
        marks = []
        track = defaultdict(list)
        for j in range(sign["first"], sign["last"]):
            rows = pack(batch, side, j)
            road = pack(g, "road-2", j)["rows"]
            marks.append([j, digest(rows)])
            data = {}
            for tag in ("travel", "return-one", "revisit", "symmetric"):
                data[tag] = packet(entry, tag, side, j)
                track[tag].append([j, digest(data[tag])])
            require(
                len(road) == len(rows) == 8 and all(len(v) == 8 for v in data.values()),
                "partial",
            )
            state = {}
            group = {m: {} for m in MODES}
            for i, r in enumerate(road):
                require(
                    r["index"] == j
                    and timetable[j][0] == r["seed"]
                    and r.get("firstAid", "historical") == policy,
                    "wrong person",
                )
                group[r["ruler"]][r["role"], r["edition"]] = i

            def verify(
                mode,
                key,
                i,
                side=side,
                road=road,
                rows=rows,
                data=data,
                j=j,
                state=state,
            ):
                try:
                    x = audit(
                        road[i],
                        [data[k][i] for k in ("return-one", "revisit", "symmetric")],
                        data["travel"][i],
                        rows[i],
                    )
                    if old:
                        reference = old / "west-results"
                        for layer, task in zip(
                            (
                                "west",
                                "move",
                                "upper",
                                "gate",
                                "phase",
                                "after",
                                "pact",
                                "issued",
                                "water",
                                "high",
                                "home",
                            ),
                            (
                                "torches-rested",
                                "move-rested",
                                "shared-rested",
                                "den-ready",
                                "den-view",
                                "den-rescue",
                                "terms-after",
                                "leave-den",
                                "pools-standard",
                                "stairSecure",
                                "escortDirect",
                            ),
                            strict=True,
                        ):
                            if layer in rows[i]:
                                require(
                                    stamp(packet(reference, task, side, j)[i])
                                    == stamp(rows[i][layer]),
                                    "unmatched " + layer,
                                )
                except Exception:
                    print(policy, side, j, i, flush=True)
                    raise
                for wave in ("all", 1 + j // 286):
                    summary[side, key[1], mode, key[0], wave].update(x)
                state[mode, *key] = x

            result = choose(group, verify)
            if result["quarantined"]:
                failed[f"{side}-{j}"] = result["quarantined"]
                continue
            for metric in MODES:
                for book in ("XMM", "MM"):
                    a, b = [state[metric, w, book] for w in ("Cleric", "Ref")]
                    for field in (
                        "signed",
                        "released",
                        "delivered",
                        "both",
                        "upper",
                        "inside",
                        "water",
                        "upperFight",
                        "firstHeld",
                        "atPost",
                    ):
                        markers[side, book, metric, field][
                            str(a[field]) + str(b[field])
                        ] += 1
        require(digest(marks) == sign["proof"], "unsealed expedition")
        if sign["first"] == 0 and sign["last"] == 572:
            require(
                digest(track["symmetric"]) == anchor["receipts"][side]
                and digest(track["return-one"]) == truce["receipts"][side]
                and digest(track["travel"]) == shots["source"][side]
                and digest(track["revisit"])
                == read(entry / "revisit-report.json")["source"][side],
                "earlier branch invalid",
            )
        tags[side] = sign["proof"]
    for k, c in summary.items():
        require(
            c["starts"] == sum(n for s, n in c.items() if s.startswith("end-"))
            and c["signed"] == c["first"] + c["paidLater"],
            "unbalanced",
        )
        if k[:3] == ("ranged", "XMM", "square") and k[-1] == "all":
            print(k, c)
    doc = dict(
        eligible=False,
        policy=policy,
        primary="alternating" if failed else "square",
        quarantined=failed,
        receipts=tags,
        source=digest(anchor),
        summaries=[[*k, v] for k, v in summary.items()],
        pairs=[[*k, v] for k, v in markers.items()],
    )
    with (batch / "proof.json").open("xb") as f:
        f.write(encode(doc))
    print(digest(doc))


if __name__ == "__main__":
    check(
        Path(sys.argv[1]), sys.argv[2], Path(sys.argv[3]) if len(sys.argv) > 3 else None
    )
