"""Salsvault timing and provisioning. Exact conditional arithmetic, not a full adventure."""

import csv
import json
import subprocess
import sys
from collections import defaultdict
from fractions import Fraction as F
from functools import lru_cache
from pathlib import Path

from strength.adventure import (
    aftermath_edition,
    burden_sheets,
    chain_catalog,
    field_edition,
    party_edition,
)
from strength.adventure.aid_edition import seal
from strength.adventure.cove_eye_edition import install
from strength.adventure.field_profiles import require
from strength.adventure.inputs import full_vocabulary
from strength.adventure.live_pilot import sha
from strength.adventure.validation import digest
from strength.resources.cold_cards import options
from strength.storage import ROOT

HERE = Path(__file__).parent
PICKS = ("Druid:2:0:0:0:0", "Ranger:2:0:0:0:0")
PACES = ("slow", "normal", "fast")
CUTOFF = 60
BOOK = ROOT / "5etools-src/data"


@lru_cache(None)
def evidence():
    refs = json.loads((HERE / "frozen_journey_sources.json").read_bytes())
    r = {}
    for name, (f, q, h) in refs.items():
        value = chain_catalog.read(f, q)
        require(digest(value) == h, "different timing or supply rule: " + name)
        r[name] = value
    require(r["condition"]["name"] == "Frigid Woe" and r["condition"]["source"] == "EGW", "wrong disease")
    require(
        r["food"]["entries"][-1]["rows"][2] == ["Medium", "1 pound"] and r["unit"]["weight"] == 2,
        "food input",
    )
    require(r["water"]["entries"][-1]["rows"][2] == ["Medium", "1 gallon"], "water input")
    require(
        r["berries"]["level"] == 1
        and r["berries"]["components"]["m"] == "a sprig of mistletoe"
        and r["berries"]["duration"][0]["duration"] == {"type": "hour", "amount": 24},
        "different berry",
    )
    require(
        r["terrain"]["entries"][5]["entries"][1]["rows"][0][:2] == ["Arctic", "Fast*"], "arctic travel limit"
    )
    require(r["buyer"]["name"] == "The Buyer" and "no shops" in r["trading"], "unexpected delivery")
    require(
        [row[3] for row in r["normal"]["entries"][1]["rows"]] == ["30 miles", "24 miles", "18 miles"],
        "unreviewed daily speed",
    )
    require(
        r["pace"]["entries"][1]["entries"][0]["rows"]
        == [
            ["15–20 ft.", "12 miles", "18 miles", "24 miles"],
            ["5–10 ft.", "6 miles", "12 miles", "18 miles"],
        ],
        "illness speeds",
    )
    require(
        "Druidic Focus (Quarterstaff)" in str(r["druid"])
        and "sprig of mistletoe" in str(r["ranger"])
        and "Druidic Focus" in str(r["focus"])
        and "Druidic Focus" in str(r["rangerFocus"]),
        "unverified material",
    )
    return refs


@lru_cache(None)
def team():
    # Use the project cards, not assumed proficiency for the entire adventuring party.
    result = {}
    with full_vocabulary():
        for role in ["Ref", "Ranger", "Druid", "Wizard", "Cleric", "Bard", "Rogue"]:
            profiles = [p for _, xs in options(role, 2, 0, 0) for p in xs]
            require(
                all(p["level"] == 2 and not p["skillTraits"] and p["speed"] == 30 for p in profiles),
                "different skill chassis",
            )
            (stats,) = {(p["skills"][6], p["save"][2], "Goodberry" in p["known"]) for p in profiles}
            result[role] = dict(zip(["survival", "con", "listed"], stats))
    js = """import {companionSkills} from './companion_skills.mjs';
    const ks=['Athletics','Stealth','Tools','Investigation','Arcana','Perception','Survival','Insight','Persuasion','Deception','Intimidation','Nature','Medicine'];
    const guide=companionSkills({cls:'Guide',level:2,pb:2,stat:[1,3,2,1,2,0],skills:ks.map(()=>0),mod:Object.fromEntries(ks.map(k=>[k,0])),skillTraits:[]});
    console.log(JSON.stringify(guide.mod.Survival));"""
    result["Guide"] = {
        "survival": json.loads(subprocess.check_output(["node", "--input-type=module", "-e", js], cwd=HERE))
    }
    require(
        result["Guide"]["survival"] == 4
        and result["Ref"]["survival"] == 2
        and result["Ranger"]["survival"] == 7
        and result["Druid"]["survival"] == 5,
        "scout input changed",
    )
    require(all(result[r]["con"] == 2 for r in result if r != "Guide"), "not a common save")
    return result


@lru_cache(None)
def scout(mod, edge, support="none"):
    """One designated scout per day. DC 20 finds the ruin directly."""
    require(type(mod) is int and type(edge) is int and edge in (-1, 0, 1), "bad survival check")
    # Conditional one-check availability, never a free all-day buff.
    require(support in ("none", "guidance", "inspiration"), "unknown support")
    faces = {"none": 1, "guidance": 4, "inspiration": 6}[support]
    bins = [0, 0, 0]
    for a in range(1, 21):
        for b in range(1, 21):
            die = a if not edge else max(a, b) if edge == 1 else min(a, b)
            for bonus in range(1, faces + 1):
                score = die + mod
                if support == "guidance" or support == "inspiration" and score < 15:
                    score += bonus
                bins[int(score >= 15) + int(score >= 20)] += 1
    return tuple(F(n, 400 * faces) for n in bins)


def speed(walk, pace, skis):
    require(
        type(walk) is int and walk in (5, 10, 15, 20, 25, 30) and pace in PACES and type(skis) is bool,
        "bad pace",
    )
    require(pace != "fast" or skis, "no fast arctic travel without equipment")
    choice = 0 if walk <= 15 else PACES.index(pace)
    table = (18, 24, 30) if walk >= 25 else (12, 18, 24) if walk >= 15 else (6, 12, 18)
    return table[choice], 1 - choice


def requirement(days, pounds):
    require(type(days) is int and days >= 0 and type(pounds) is int and pounds >= 0, "bad supply record")
    deficit = max(0, 4 * days - pounds)
    return dict(pounds=deficit, casts=(deficit + 3) // 4, packages=(deficit + 1) // 2)


def timeline(
    mod,
    pace="normal",
    *,
    skis=False,
    moving=False,
    infected=False,
    delay=0,
    extra_return=0,
    early=False,
    ice=False,
    support="none",
):
    """Start with 1 prep day and 9 sea days. Cure at the end of the ruin day.

    Daily pacing is discrete, not forced travel. Residual hours on the last
    outbound leg use the daily distance spread over eight hours. A failed
    search consumes the day. Missing the floor is not an NPC death.
    """
    require(
        all(type(x) is bool for x in [skis, moving, infected, early, ice])
        and all(type(x) is int and 0 <= x <= 30 for x in [delay, extra_return]),
        "invalid clock",
    )
    home_rate, _ = speed(30, pace, skis)
    # This is a terrain-cost control, not a claim of a longer route.
    # Apply only to the mapped 160 miles after the first 40, on each leg.
    miles_of_effort = 360 if ice else 200
    back = (miles_of_effort + home_rate - 1) // home_rate + extra_return
    start = (0 if early else 1) + 9
    # (onset, walking speed, phase, miles or full days left, first land leg days)
    live = {
        (onset, 30, "out", miles_of_effort, 0): F(1, 4) if infected else F(1)
        for onset in (range(1, 5) if infected else [0])
    }
    delivered = defaultdict(F)
    lost = F(0)
    later = F(0)
    for elapsed in range(start, CUTOFF + 1):
        future = defaultdict(F)
        for (onset, walk, phase, left, out_days), mass in live.items():
            # Symptoms begin 1d4 days after infection at acceptance. At
            # elapsed==10 no second reduction is possible before day 11.
            if onset and walk == 30:
                walk = 25
            variants = [(walk, F(1))]
            if onset and elapsed > onset and (elapsed - onset) % 10 == 0:
                variants = [(walk, F(3, 5)), (walk - 5, F(2, 5))]
            for current, chance in variants:
                w = mass * chance
                if not current:
                    lost += w
                    continue
                if elapsed == CUTOFF:
                    later += w
                    continue
                day = elapsed + 1
                if phase == "ruin":
                    if left > 1:
                        future[onset, current, "ruin", left - 1, out_days] += w
                    else:
                        # Conditional: all expedition members can use recovered
                        # doses before the return leg. No free spell cure.
                        arrival = day + back
                        if arrival <= CUTOFF:
                            delivered[arrival, out_days] += w
                        else:
                            later += w
                    continue
                miles, edge = speed(current, pace, skis)
                spare = F(8)
                if phase == "out":
                    out_days += 1
                    if miles < left:
                        future[onset, current, "out", left - miles, out_days] += w
                        continue
                    spare -= F(8 * left, miles)
                fail, trail, direct = scout(mod, edge if moving else 0, support)
                future[onset, current, "search", 0, out_days] += w * fail
                for hours, p in ((0, direct), *((i, trail / 4) for i in range(1, 5))):
                    if not p:
                        continue
                    # Finding the mephit track in the last few hours can
                    # require another calendar day before entering Salsvault.
                    future[onset, current, "ruin", 1 + delay + int(hours > spare), out_days] += w * p
        live = future
    require(sum(delivered.values()) + lost + later == 1 and not live, "lost probability")
    return delivered, lost, later, start, back


def readout(mod, pace, **options):
    reached, lost, late, pre, back = timeline(mod, pace, **options)

    def prob(fn):
        return sum((p for (d, n), p in reached.items() if fn(d, n)), F(0))

    mass = sum(reached.values())
    require(mass > 0, "no possible route in observed window")
    avg = lambda f: float(sum(p * f(d, n) for (d, n), p in reached.items()) / mass)
    return dict(
        first=min(d for d, n in reached),
        by20=float(prob(lambda d, n: d <= 20)),
        before30=float(prob(lambda d, n: d < 30)),
        by30=float(prob(lambda d, n: d <= 30)),
        before60=float(prob(lambda d, n: d < 60)),
        by60=float(mass),
        noResult=float(late),
        lostToDisease=float(lost),
        meanBy60=avg(lambda d, n: d),
        landBy60=avg(lambda d, n: d - pre),
        full50=float(prob(lambda d, n: 4 * (d - pre) <= 50)),
        full100=float(prob(lambda d, n: 4 * (d - pre) <= 100)),
        eightCasts=float(prob(lambda d, n: 4 * (d - pre) <= 50 + 8 * 4)),
        casts50=avg(lambda d, n: requirement(d - pre, 50)["casts"]),
        expectedEncountersOut=avg(lambda d, n: F(3, 10) * n),
        anyOut=avg(lambda d, n: 1 - F(7, 10) ** n),
        anyBoth=avg(lambda d, n: 1 - F(7, 10) ** (n + back - options.get("extra_return", 0))),
    )


def tables():
    evidence()
    party = team()
    checks = []
    routes = []
    for role in ["Ref", "Guide", "Ranger", "Druid", "Wizard", "Cleric", "Bard", "Rogue"]:
        m = party[role]["survival"]
        # The guide can take over. The one-person check is also reported;
        # do not silently take the best d20 from four independent rolls.
        best = max(m, party["Guide"]["survival"])
        for way, mod in [("personal", m), ("with-guide", best)]:
            for edge in (-1, 0, 1):
                fail, track, direct = scout(mod, edge)
                checks.append(
                    dict(
                        role=role,
                        mode=way,
                        bonus=mod,
                        edge=edge,
                        fail=float(fail),
                        track=float(track),
                        direct=float(direct),
                        expectedDays=float(1 / (1 - fail)),
                    )
                )
        for condition, params in [
            ("ordinary", {}),
            ("one-minute-check", dict(support="guidance")),
            ("within-hour", dict(support="inspiration")),
            ("slow-on-foot", dict(pace="slow", moving=True)),
            ("equipped-fast", dict(pace="fast", skis=True, moving=True)),
            ("equipped-stop", dict(pace="fast", skis=True)),
            ("depart-now", dict(early=True)),
            ("extra-day", dict(delay=1)),
            ("extra-two", dict(delay=2)),
            ("thin-sheets", dict(ice=True)),
            ("party-infected", dict(infected=True)),
            ("sick-equipped", dict(infected=True, pace="fast", skis=True, moving=True)),
            ("sick-ice", dict(infected=True, ice=True)),
        ]:
            v = {"pace": "normal", **params}
            routes.append(dict(scout=role, bonus=best, condition=condition, **readout(best, **v)))
    return {"search": checks, "journey": routes, "stock": provisions_table()}


def provisions_table():
    # Pack weight already includes the food. Do not add it a second time.
    import re

    packs = {}
    for k, (f, ptr, _) in evidence().items():
        if not k.startswith("pack"):
            continue
        item = chain_catalog.read(f, ptr)
        count = re.search(r"(\d+) days of \{@item Rations\|XPHB", " ".join(item["entries"]))
        packs[item["name"]] = int(count.group(1)) if count else 0
    require(packs.get("Explorer's Pack") == 10 and packs.get("Scholar's Pack") == 0, "pack contents changed")
    kits = {
        cls: burden_sheets.kit(cls, 2)
        for cls in ["Ref", "Druid", "Ranger", "Guard", "Guide", "Wizard", "Cleric", "Bard", "Rogue"]
    }
    for role in ["Ranger", "Druid"]:
        require(
            any(
                r[0] == ("Quarterstaff" if role == "Druid" else "Sprig of Mistletoe")
                for r in kits[role]["items"]
            ),
            "missing focus",
        )
    unit = burden_sheets.item("Rations")
    require(unit["cp"] == 50 and unit["hundredths"] == 200, "ration price or weight")
    rows = []
    for fourth in ["Ref", "Bard"]:
        for role in ["Ref", "Ranger", "Druid", "Wizard", "Cleric", "Bard", "Rogue"]:
            members = [role, "Guard", "Guide", fourth]
            packed = [sum(packs.get(n, 0) * q for n, q, m in kits[k]["items"]) for k in members]
            mod = max(team()[role]["survival"], team()["Guide"]["survival"])
            for condition, conf in [
                ("normal", {}),
                ("delay", dict(delay=2)),
                ("sick", dict(infected=True)),
                ("ice", dict(ice=True)),
            ]:
                timings, _, _, pre, _ = timeline(mod, **conf)
                for supply in ("empty", "intact", "self-catered-voyage"):
                    left = (
                        0
                        if supply == "empty"
                        else max(0, sum(packed) - (36 if supply == "self-catered-voyage" else 0))
                    )
                    available = 50 + left

                    def possible(casts, available=available, timings=timings, pre=pre):

                        return float(
                            sum(
                                p
                                for (day, _), p in timings.items()
                                if requirement(day - pre, available)["casts"] <= casts
                            )
                        )

                    rows.append(
                        dict(
                            role=role,
                            fourth=fourth,
                            condition=condition,
                            supply=supply,
                            initial=sum(packed),
                            carried=left,
                            missingAtSea=max(0, 36 - sum(packed))
                            if supply == "self-catered-voyage"
                            else None,
                            personDays=available,
                            withOnePersonDay=possible(0, available + 1),
                            withGroupDay=possible(0, available + 4),
                            groupDayCp=unit["cp"] * 4,
                            groupDayWeight100=unit["hundredths"] * 4,
                            canBudget=all(
                                kits[k]["coins"] * 100 >= unit["cp"]
                                and kits[k]["normal100"] - kits[k]["load100"] >= unit["hundredths"]
                                for k in members
                            ),
                            pooledHalf=possible(0, available * 2),
                            enough=possible(0),
                            withOneCast=possible(1),
                            withEight=possible(8),
                            remainingLoad100=sum(kits[k]["normal100"] - kits[k]["load100"] for k in members),
                        )
                    )
    return rows


def provision(work):
    case = party_edition.build(work, list(PICKS))
    field_edition.verify(case)
    entries = json.loads((case / "packet.json").read_bytes())["selections"]
    for k in PICKS:
        p = entries[k]["profile"]
        require(
            p["speed"] == 30
            and p["skills"][6] == team()[p["cls"]]["survival"]
            and p["save"][2] == 2
            and "Goodberry" in p["known"]
            and "Goodberry" in entries[k]["access"]["planner"]["profile"]["known"]
            and "Goodberry" not in entries[k]["access"]["planner"]["alwaysPrepared"],
            "different scout or preparation",
        )
    # A plain staff is not a general-purpose component. Only the verified
    # class-start Druid focus held by its owner for the known Druid spell
    # can substitute here. Preserve the native hand, price and slot checks.
    original = case
    body = aftermath_edition.files(case)
    install(
        body,
        "adventure/casting_inventory.mjs",
        [
            (
                "const holdsFocus=!!focus",
                """const staff=stock.get('issued-staff');
         const issued=spell==='Goodberry'&&bodies.get(id)?.p.cls==='Druid'&&
           staff?.sourceRef==='XPHB:druid/startingEquipment/A'&&staff.alive&&staff.held&&staff.holder===id;
         const holdsFocus=issued||!!focus""",
            )
        ],
    )
    case = seal(work, body)
    field_edition.verify(original)
    script = HERE / "frozen_provisions.mjs"
    data = dict(picks=PICKS, hash=sha((BOOK / "spells/spells-xphb.json").read_bytes()))

    def play(x):
        return json.loads(
            subprocess.check_output(
                ["node", "--v8-pool-size=1", str(script), str(case)], input=json.dumps(x).encode(), timeout=90
            )
        )

    rows = play(data)
    require(
        sorted(rows, key=digest) == sorted(play({**data, "picks": PICKS[::-1]}), key=digest),
        "party order drift",
    )
    for row in rows:
        full = {"Ranger": 2, "Druid": 3}[row["pick"].split(":")[0]]
        count = 8 if row["rest"] else full if (row["material"] or row["staff"] and row["held"]) else 0
        require(
            row["startingSlots"] == full
            and row["prepared"]
            and row["served"] == len(row["receipts"]) == count,
            "wrong slot price",
        )
        for i, (t, before, after, expires) in enumerate(row["receipts"]):
            require(
                t == 6 + 86400 * i
                and expires == t + 86400
                and before == after + 1
                and before == full - (0 if row["rest"] else i),
                "unpaid or expired supply",
            )
    field_edition.verify(case)
    return dict(origin=original.name, edition=case.name, rows=rows)


def run(work):
    require(not work.resolve().is_relative_to(ROOT), "external output only")
    work.mkdir()
    results = tables()
    for k, rows in results.items():
        with (work / (k + ".csv")).open("w", encoding="utf-8-sig", newline="") as f:
            w = csv.DictWriter(f, fieldnames=rows[0], lineterminator="\n")
            w.writeheader()
            w.writerows(rows)
    meta = dict(
        rankEligible=False,
        script=sha(Path(__file__).read_bytes()),
        basis={
            p: sha((HERE / p).read_bytes())
            for p in (
                "frozen_journey_sources.json",
                "frozen_provisions.mjs",
                "companion_skills.mjs",
                "burden_sheets.py",
            )
        },
        input=evidence(),
        cards=team(),
        measure=provision(work),
        outputs={f.name: sha(f.read_bytes()) for f in work.glob("*.csv")},
    )
    (work / "audit.json").write_text(json.dumps(meta, sort_keys=True, indent=2, ensure_ascii=False) + "\n")
    return len(results["journey"])


if __name__ == "__main__":
    print(run(Path(sys.argv[1]).resolve()))
