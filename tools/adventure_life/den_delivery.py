"""Independent custody, arrival and survival checks for the original commission."""

import gzip
import json
import sys
from collections import Counter, defaultdict
from functools import cache
from math import ceil

from strength.adventure.burden_sheets import kit
from strength.adventure.chain_catalog import read as src
from strength.adventure.grid_policy import MODES, choose, consistent

from den_check import span
from den_rays import area
from den_stair_check import path
from west_care_check import kits, people
from west_check import digest, encode, home, packet, read, require, roll, source, stamp

H = 3600
LIMIT = 72 * H


@cache
def chapter():
    text = src(
        "adventure/adventure-pabtso.json",
        "/adventureData/0/data/1/entries/7/entries/4/entries",
    )
    require(
        "rich ransom" in text[7]["entries"][5]
        and "head" in text[7]["entries"][5]
        and "1,700 cp, 150 sp" in str(text[9])
        and "40 gp" in str(text[9])
        and "two {@item Potion of Healing" in str(text[9]),
        "terms",
    )
    guide = next(
        x
        for x in src("bestiary/bestiary-pabtso.json", "/monster")
        if x["name"] == "Sildar Hallwinter"
    )
    require(
        guide["speed"]["walk"] == 30
        and guide["dex"] == 10
        and guide["hp"]["average"] == 27,
        "guide",
    )
    return digest([guide, text[7], text[9]])


@cache
def carry(name):
    v = kit(name, 1)
    return v["load100"], v["normal100"]


def check_path(walk, where, grid):
    require(walk["path"][0] == where and walk["path"][-1] == walk["p"], "lost owner")
    positions = area("H8")
    phase = 0
    cost = 0
    for a, b in zip(walk["path"], walk["path"][1:]):
        consistent(
            span(a, b, "square") == 5
            and positions.get(tuple(b[:2])) == b[2]
            and b != [23, 13, 0],
            "return wall or pit",
        )
        cost += span(a, b, grid, phase)
        phase += int(a[0] != b[0] and a[1] != b[1])
    consistent(phase == walk["phase"] and cost == walk["paid"], "unpaid return")
    return walk["p"]


def account(raw, opening, entry, terms, exit, row, *, current_load=None):
    out = Counter(starts=1)
    require(
        not row["eligible"]
        and row["key"] == opening["key"]
        and stamp(opening) == row["from"],
        "wrong opening",
    )
    if (
        opening["reason"] != "cleared"
        or opening["action"]["ranks"][0][1]
        or not any(w["hp"] and not w["dead"] for w in opening["after"])
    ):
        require(
            row["reason"] == "previous-stop" and not row.get("events"), "free recovery"
        )
        return out
    out["canSeek"] += 1
    require(
        row["start"] == opening["at"]
        and stamp(terms) == row["deal"]
        and terms["accepted"]
        and terms["chief"]
        and terms["captive"] == "bound"
        and row["cargo"] == entry["cargo"],
        "new bargain",
    )
    final = opening["after"]
    living = [w for w in final if not w["dead"]]
    party = [w["id"] for w in living]
    casualty = [w["id"] for w in final if w["dead"]]
    require(
        party == row["party"] and casualty == row["casualties"], "missing companions"
    )
    out["partyDeaths"] = len(casualty)
    out["priorCargo"] = int(row["cargo"])
    grid = raw["ruler"]
    hp = {w["id"]: w["hp"] for w in living}
    hp["Sildar"] = 1
    pos = {w["id"]: w["point"] for w in living}
    profiles = people(raw)
    pace = {k: s["profile"]["speed"] for k, s in profiles.items()}
    pace["Sildar"] = 30
    burden = []
    budget = {}
    for w in living:
        m, n = carry(w["job"])
        if current_load is not None:
            m = current_load[w["id"]]
            require(type(m) is int and 0 <= m <= n, "unverified load")
        budget[w["id"]] = n - m - 700
        burden.append([w["id"], m, n, n - m - 700])
    require(burden == row["carry"], "incorrect load")

    def face(n, *key):
        return roll(opening["scene"]["seed"], n, "H8-return", *key)

    lamp = opening["action"]["keeper"]
    light_end = opening["scene"]["source"]["until"]
    charge = {w["id"]: [w["lay"], w["slots"][:]] for w in living}
    gear = {w["id"]: dict(w["gear"]) for w in living}
    patient = None
    help_at = None
    items = {}
    sizes = dict(jade=100, coins=3700, evidence=1200)

    def move(item, old, new):
        require(
            items.get(item) == old and (old is not None or item not in items),
            "wrong holder",
        )
        mass = sizes.get(item, 100)
        if old in party:
            budget[old] += mass
        if new in party:
            require(hp[new] > 0 and budget[new] >= mass, "overloaded")
            budget[new] -= mass
        items[item] = new

    start = row["start"]
    step = 0
    watch = []
    rested = set()
    blade = False
    charged = False
    away = []
    crossing = exit["wing"]["debris"]
    t = start
    for e in row["events"]:
        act = e["name"]
        k = e.get("by")
        duration = e["at"] - e["from"]
        require(t == e["from"] and duration >= 0, "lost clock")
        t = e["at"]
        require(
            not k or k in party and hp[k] > 0 or k == "Sildar" and step == 5,
            "silent actor",
        )
        if k and "walk" in e:
            pos[k] = check_path(e["walk"], pos[k], grid)
            if "target" in e:
                consistent(span(pos[k], e["target"], grid) <= 5, "distant object")
            walk = 6 * ceil(e["walk"]["paid"] / pace[k])
            require(
                duration
                == walk
                + dict(regroup=0, search=60, evidence=60, potion=12, assist=6).get(
                    act, 6
                ),
                "unpaid action",
            )
        if act == "stand":
            require(
                duration == 6 and e["able"] == [v for v in party if hp[v]], "free turn"
            )
        elif act == "recover-light":
            require(
                step == 0
                and e["target"]
                == (
                    opening["action"]["lastLight"]
                    or next(w for w in final if w["id"] == lamp)["point"]
                ),
                "wrong lamp",
            )
            lamp = k
        elif act == "relight":
            v = e["choice"]
            name = v["method"]
            require(
                step == 0
                and v["id"] == k
                and v["from"] == t
                and t < v["until"]
                and e["prior"] == lamp,
                "free light",
            )
            if name in ("Light", "Produce Flame"):
                if name == "Light":
                    require(gear[k].get(v["carried"]) and not e["fees"], "no article")
                    grant = v["grant"]
                else:
                    (f,) = e["fees"]
                    require(
                        f[:6]
                        == [raw["arrival"] + e["from"], k, k, name, "cantrip", None]
                        and f[6] == f[7],
                        "no cantrip",
                    )
                    grant = f[8]
                owner, sid, key = json.loads(grant)
                require(
                    owner == k
                    and sid == profiles[k]["sourceId"]
                    and key in profiles[k]["rules"]
                    and json.loads(key)[-1] == name
                    and "cantrip" in profiles[k]["rules"][key]["families"],
                    "foreign source",
                )
            else:
                tag, pre, post = v["fuel"]
                donor = v.get("help", {}).get("donor", k)
                pack = v.get("help", {}).get("pack", v["carried"])
                old = dict(dict(opening["inventory"])[donor]).get(tag, 0)
                require(
                    gear[k].get(v["carried"])
                    and gear[donor].get(pack)
                    and (
                        pack == "Torch"
                        and tag == "Torch"
                        and gear[donor].get("Tinderbox")
                        and gear[donor].get(pack) == 10
                        or pack in kits()
                        and tag in kits()[pack]
                    )
                    and donor not in exit["wet"]
                    and pre == post + 1
                    and post >= 0
                    and pre + old in (7, 8, 10),
                    "invalid fuel",
                )
            require(
                v["until"] - t
                == {
                    "Light": 3600,
                    "Produce Flame": 600,
                    "Torch": 3600,
                    "Hooded Lantern": 21600,
                    "Lamp": 21600,
                }[name],
                "invented duration",
            )
            lamp = k
            light_end = v["until"]
            out["relit"] += 1
        elif act == "search":
            require(step == 0 and e["target"] == [25, 15, 0], "no chest")
            step = 1
            for item in ("jade", "bottle-a", "bottle-b"):
                move(item, None, k)
            if (
                row.get("loot")
                and dict(row["loot"]).get("coins") == k
                or dict(row["ownership"]).get("coins") == k
            ):
                move("coins", None, k)
            out["chest"] += 1
        elif act == "handover":
            require(e["target"] == pos[items["jade"]], "absent recipient")
            move("coins", None, k)
        elif act == "potion":
            z = e["to"]
            require(
                e["item"] in ("bottle-a", "bottle-b")
                and e["hp"] == hp[z]
                and (
                    z == "Sildar"
                    and step == 4
                    and duration == 12
                    or z in party
                    and step == 1
                    and not hp[z]
                    and pos[z] == e["target"]
                ),
                "wrong patient",
            )
            move(e["item"], k, None)
            dice = [face(4, e["item"], i) for i in (1, 2)]
            hp[z] = min(
                27 if z == "Sildar" else profiles[z]["profile"]["hp"],
                hp[z] + sum(dice) + 2,
            )
            require(e["dice"] == dice and hp[z] == e["toHP"], "wrong dose")
            out["healedGuide" if z == "Sildar" else "stabilizedRestored"] += 1
        elif act == "assist":
            require(step == 1, "wrong intervention")
            help_at = (k, e["target"])
        elif act == "relief":
            z = e["to"]
            name = e["method"]
            require(
                k != z
                and hp[k]
                and not hp[z]
                and duration == 6
                and e["before"] == charge[k]
                and (
                    (
                        step == 5
                        and e["field"]
                        and patient == z
                        and k not in away
                        and pace[k] >= 20
                    )
                    or step == 1
                    and not e["field"]
                    and help_at == (k, pos[z])
                ),
                "distant substitution",
            )
            if name == "Lay on Hands":
                amount = min(5, charge[k][0])
                charge[k][0] -= amount
                require(
                    amount > 0 and not e["commits"] and not e["dice"], "missing pool"
                )
            else:
                require(
                    name in ("Cure Wounds", "Healing Word") and charge[k][1][0] > 0,
                    "no cure",
                )
                (move_event,) = e["commits"]
                by, sid, key = json.loads(move_event[8])
                require(
                    by == k
                    and sid == profiles[k]["sourceId"]
                    and key in profiles[k]["rules"]
                    and json.loads(key)[-1] == name
                    and "slot" in profiles[k]["rules"][key]["families"],
                    "wrong healer",
                )
                require(
                    move_event[:7]
                    == [
                        raw["arrival"] + e["from"],
                        k,
                        z,
                        name,
                        "slot",
                        1,
                        charge[k][1],
                    ],
                    "wrong source or time",
                )
                charge[k][1][0] -= 1
                rolls = [
                    face(
                        8 if name == "Cure Wounds" else 4,
                        "relief",
                        "slope" if step == 5 else "lair",
                        k,
                        z,
                        i,
                    )
                    for i in range(2)
                ]
                require(
                    move_event[7] == charge[k][1] and rolls == e["dice"], "slot or dice"
                )
                amount = sum(rolls) + profiles[k]["profile"]["prime"]
            hp[z] = min(amount, profiles[z]["profile"]["hp"])
            require(
                hp[z] == e["hp"]
                and e["amount"] == amount
                and e["balance"] == charge[k],
                "incorrect care",
            )
            out["inField" if step == 5 else "inRoom"] += 1
        elif act == "blade":
            require(
                step == 1
                and not blade
                and any(
                    n == e["source"]
                    and n.startswith("panel")
                    and h == 0
                    and q == e["target"]
                    for n, h, q, *_ in opening["action"]["ranks"]
                ),
                "missing blade",
            )
            blade = k
        elif act == "evidence":
            require(
                step == 1
                and k == blade
                and e["target"] == opening["action"]["ranks"][0][2]
                and e["source"] == "Klarg",
                "wrong proof",
            )
            move("evidence", None, k)
            require(
                dict(row["loot"]) == items and budget == dict(row["beforeReturn"]),
                "custody",
            )
            out["evidence"] += 1
            step = 2
        elif act == "regroup":
            require(step == 2 and pos[k] == [22, 9, 0], "wrong stairs")
        elif act == "return":
            consistent(
                step == 2
                and all(pos[q] == [22, 9, 0] for q in party)
                and path(e["walk"], [22, 9, 0], grid) == [6, 5, 0]
                and duration
                == 12
                + 6
                * ceil(
                    (e["walk"]["paid"] + 5 * (len(party) - 1))
                    / min(pace[q] for q in party)
                ),
                "wrong bridge",
            )
            require(
                hp[lamp]
                and e["team"] == party
                and lamp == row["lamp"]
                and all(hp.values()),
                "left survivor",
            )
            step = 3
        elif act == "present":
            require(
                step == 3
                and not out["presented"]
                and duration == 6
                and row["presented"] == t
                and e["to"] == "Yeemik"
                and t - 6 < min(light_end, LIMIT),
                "no presentment",
            )
            move("evidence", k, "Yeemik")
            out["presented"] = 1
            proposal = row["demands"]
            speaker = proposal["speaker"]
            best = max(profiles[q]["profile"]["skills"][8] for q in party)
            require(
                speaker in party
                and proposal["mod"] == profiles[speaker]["profile"]["skills"][8] == best
                and proposal["offer"]
                == [face(20, "counter", speaker, i) for i in range(2)]
                and proposal["available"] == 4000 + 3200 * int("coins" in items),
                "fictional payment",
            )
            out["couldPay72"] += int(proposal["available"] == 7200)
            out["counter100Hostile"] += int(
                proposal["available"] == 7200 and min(proposal["offer"]) + best >= 15
            )
            out["counter100Ordinary"] += int(
                proposal["available"] == 7200 and proposal["offer"][0] + best >= 15
            )
        elif act == "jade":
            require(
                step == 3
                and out["presented"]
                and not charged
                and e["gp"] == 40
                and duration == 6
                and e["to"] == "Yeemik",
                "wrong payment",
            )
            move("jade", k, "Yeemik")
            charged = True
        elif act == "untie":
            require(
                step == 3
                and charged
                and duration == 12
                and t == row["released"]
                and hp["Sildar"] == e["hp"] == 1,
                "false release",
            )
            step = 4
            out["freed"] += 1
        elif act == "escort":
            require(
                step == 4
                and duration == 12
                and e["members"] == party + ["Sildar"]
                and e["hp"] == hp["Sildar"],
                "unaccompanied",
            )
            step = 5
        elif act == "ledge":
            require(
                step == 5 and k not in away and e["prior"] == crossing, "unsafe ledge"
            )
            away.append(k)
            rise = 0
            if not crossing:
                prof = profiles[k]["profile"] if k != "Sildar" else None
                bonus = prof["stat"][1] if prof else 0
                die = face(20, "balance", k)
                require(
                    e["check"] == [die, bonus] and ("rock" in e) == (die + bonus < 10),
                    "guessing collapse",
                )
                if "rock" in e:
                    crossing = True
                    impact = e["rock"]
                    d = [face(6, "collapse", k, i) for i in range(2)]
                    save = face(20, "save", k)
                    resist = prof["save"][1] if prof else 0
                    harm = sum(d) // 2 if save + resist >= 10 else sum(d)
                    before = hp[k]
                    temp = (
                        0
                        if not prof
                        else next(w for w in living if w["id"] == k)["temp"]
                    )
                    hp[k] = max(0, before - max(0, harm - temp))
                    require(
                        impact
                        == dict(
                            save=save,
                            resist=resist,
                            dice=d,
                            harm=harm,
                            hp=before,
                            tmp=temp,
                            after=hp[k],
                            left=max(0, temp - harm),
                        ),
                        "wrong rubble",
                    )
                    rise = ceil(pace[k] / 2) if save + resist < 10 else 0
                    out["fall"] += 1
            else:
                require(not e.get("rock") and not e.get("check"), "repeat collapse")
            if not hp[k]:
                require(
                    e["stopped"] == 20 and duration == 6 and not patient,
                    "unearned movement",
                )
                patient = k
                out["downAtLedge"] += 1
            else:
                consistent(
                    duration == 6 * ceil((e["distance"] + rise) / pace[k]),
                    "western distance",
                )
            consistent(
                e["distance"] == 65 + int(grid == "alternating") * 5, "actual map"
            )
        elif act == "death-save":
            require(
                step == 5
                and patient == e["patient"]
                and not hp[patient]
                and e["dying"] == face(20, "death-at-ledge", patient)
                and duration == 0,
                "false help",
            )
            if e["dying"] == 20:
                hp[patient] = 1
        elif act == "slope-dose":
            require(
                step == 5
                and e["to"] == patient
                and k not in away
                and pace[k] >= 20
                and not hp[patient]
                and duration == 6,
                "untimely care",
            )
            require(e["item"] in ("bottle-a", "bottle-b"), "wrong bottle")
            move(e["item"], k, None)
            dice = [face(4, e["item"], j) for j in (1, 2)]
            hp[patient] = min(profiles[patient]["profile"]["hp"], sum(dice) + 2)
            require(e["dice"] == dice and e["toHP"] == hp[patient], "false healing")
            out["slopeBottle"] += 1
        elif act == "walk-on":
            require(
                step == 5
                and k == patient
                and hp[k] > 0
                and duration
                == 6
                * ceil(
                    (45 + int(grid == "alternating") * 5 + ceil(pace[k] / 2)) / pace[k]
                ),
                "unpaid walk",
            )
            patient = None
        elif act == "backtrack":
            require(
                step == 5
                and sorted(away) == sorted(party + ["Sildar"])
                and all(hp.values())
                and e["miles"] == 5
                and duration == 6000
                and e["knownTraps"] == 2
                and e["from"] < light_end
                and not patient,
                "missing escort",
            )
            out["junction"] += 1
            step = 6
        elif act == "wait":
            info = row["lodging"]
            last = max(
                -4 * H if s is None else s - raw["arrival"] for _, s in info["prev"]
            )
            require(
                step == 6
                and len(party) >= 2
                and t == info["t0"] == max(e["from"], last + 16 * H)
                and info["end"] == t + len(info["guard"]) * 2 * H,
                "camp",
            )
            step = 7
        elif act == "watch":
            require(
                step == 7
                and duration == 2 * H
                and k == party[info["guard"][len(watch)]],
                "no guard",
            )
            watch.append(k)
        elif act == "long":
            i = info["begin"][party.index(k)]
            require(
                step == 7
                and e["proof"]
                and not duration
                and k not in rested
                and len(watch) == i + 4
                and watch[i:].count(k) <= 1
                and e["before"]["hp"] == hp[k]
                and e["after"]["hp"] == e["after"]["max"]
                and all(e["after"][v] == e["before"][v] for v in ("gear", "ammo")),
                "free rest",
            )
            require(
                e["before"]["slots"] == charge[k][1]
                and e["before"]["lay"] == charge[k][0],
                "unverified charge",
            )
            rested.add(k)
        elif act == "home":
            require(
                step == 7
                and e["crew"] == party
                and e["miles"] == 12
                and e["guide"] == hp["Sildar"] > 0
                and t <= LIMIT
                and rested == set(party)
                and info["end"] == e["from"]
                and duration == 4 * H,
                "early receipt",
            )
            step = 8
        else:
            raise ValueError("unverified event")
    require(
        t == row["at"]
        and items == dict(row["ownership"])
        and dict(row["carried"]) == budget
        and row["guide"]
        == dict(
            hp=hp["Sildar"],
            bound=step < 4,
            dead=False,
            location="village" if step == 8 else "junction" if step >= 6 else "H6",
        ),
        "false endpoint",
    )
    require((row["reason"] == "escorted") == (step == 8), "missing proof of arrival")
    out[row["reason"]] += 1
    if step == 8:
        out["lostMember"] += int(bool(casualty))
        out["allOriginal"] += int(not casualty)
        out["both"] += int(row["cargo"])
        out["totalSeconds"] += t
    return out


def confirmed(label, origin):
    parent = read(home / (origin + ".json"))
    require(
        parent["first"] == 0
        and parent["last"] == 572
        and not parent["eligible"]
        and not parent["quarantined"]
        and parent["primary"] == "square",
        "unsigned route",
    )
    contacts = parent["route"] == "pools-talk"
    old = "terms-early" if contacts else "terms-after"
    escort = "leave-negotiation" if contacts else "leave-den"
    roster = read(home / "route-inventory.json")
    testimony = read(home / "den-terms.json")
    summaries = defaultdict(Counter)
    paired = defaultdict(Counter)
    proofs = {}
    failures = {}
    readback = []
    for side, folder in (
        ("ranged", source),
        ("close", source / "history-first/near-travel"),
    ):
        records = defaultdict(list)
        for j in range(572):
            raw = json.loads(
                gzip.decompress((folder / "road-2" / f"{j}.gz").read_bytes())
            )["rows"]
            a = packet(home, origin, side, j)
            q = packet(home, label, side, j)
            require(len(a) == len(q) == len(raw) == 8, "incomplete case")
            records[origin].append([j, digest(a)])
            records[label].append([j, digest(q)])
            if any(i["reason"] != "previous-stop" for i in q):
                gate, terms, exits = [
                    packet(home, n, side, j) for n in ("den-ready", old, escort)
                ]
                for i in range(8):
                    require(stamp(terms[i]) == exits[i]["from"], "unknown departure")
            else:
                gate = terms = exits = [{}] * 8
            group = {m: {} for m in MODES}
            results = {}
            for i, w in enumerate(raw):
                group[w["ruler"]][w["edition"], w["role"]] = i

            def audit(
                rule,
                key,
                i,
                a=a,
                q=q,
                raw=raw,
                gate=gate,
                terms=terms,
                exits=exits,
                results=results,
                side=side,
                j=j,
            ):
                try:
                    v = account(raw[i], a[i], gate[i], terms[i], exits[i], q[i])
                except Exception:
                    print(label, side, j, i, flush=True)
                    raise
                results[rule, *key] = v
                if v["canSeek"]:
                    readback.append(
                        [side, j, i, q[i]["reason"], q[i].get("at"), stamp(q[i])]
                    )
                for wave in ("all", 1 + j // 286):
                    summaries[side, rule, *key, wave].update(v)

            verdict = choose(group, audit)
            if verdict["quarantined"]:
                failures[f"{side}-{j}"] = verdict["quarantined"]
                continue
            for book in ("XMM", "MM"):
                for mode in MODES:
                    for k in (
                        "canSeek",
                        "presented",
                        "freed",
                        "junction",
                        "escorted",
                        "both",
                        "allOriginal",
                    ):
                        pair = "".join(
                            str(int(bool(results[mode, book, role][k])))
                            for role in ("Cleric", "Ref")
                        )
                        paired[side, mode, book, k][pair] += 1
        mark = read(home / label / side / "ready.json")
        require(
            mark["first"] == 0
            and mark["last"] == 572
            and not mark["eligible"]
            and mark["variant"] == side
            and mark["predecessor"] == digest(parent)
            and mark["printed"] == digest(read(home / label / "sources.json"))
            and digest(records[origin]) == parent["observed"][side]
            and digest(records[label]) == mark["proof"],
            "delivery mismatch",
        )
        proofs[side] = mark["proof"]
        for tag in ("den-ready", old, escort):
            seq = [[j, digest(packet(home, tag, side, j))] for j in range(572)]
            require(
                digest(seq) == read(home / tag / side / "ready.json")["proof"],
                "stale evidence",
            )
            if tag == escort:
                require(
                    digest(seq) == roster["observed"][side + "-" + tag], "changed trip"
                )
            if tag == old:
                require(
                    digest(seq) == testimony["observed"][side + "-" + tag],
                    "changed agreement",
                )
    result = dict(
        eligible=False,
        origin=origin,
        prior=digest(parent),
        content=chapter(),
        primary="alternating" if failures else "square",
        quarantined=failures,
        observed=proofs,
        proofs=digest(readback),
        summary=[[*k, c] for k, c in summaries.items()],
        pairs=[[*k, c] for k, c in paired.items()],
    )
    for k, c in summaries.items():
        if k[0:3] == ("ranged", "square", "XMM") and k[-1] == "all":
            print(label, k[3], c)
    with (home / (label + ".json")).open("xb") as f:
        f.write(encode(result))
    print(len(readback), digest(result))


if __name__ == "__main__":
    require(len(sys.argv) == 3 and all(k.isidentifier() for k in sys.argv[1:]), "case")
    confirmed(*sys.argv[1:])
