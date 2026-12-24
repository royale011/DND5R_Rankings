"""Paired witnesses by seed. Unseen tactics are never an oracle for the choice."""

from collections import Counter, defaultdict

from . import museum_flight as flight
from . import museum_outfit as kit
from . import night_contact as contact
from . import night_grid as g
from . import night_owl as owl
from . import night_rope as rope
from . import night_second as second
from . import ruling_seat as seat
from .chain_catalog import require

ARMS = ("none", "first", "grasp", "climb", "wing", "pet")


def evaluate(rows, cards, spell):
    actual = {}
    for r in rows:
        if r["response"] == "submitted" or r["grant"] == 3400:
            continue
        arm = {
            "escort": "none",
            "retry": "none",
            "nearby": "wing",
            "withdraw": "wing",
            "recall": "wing",
            "pet": "pet",
            "encourage": r["policy"],
        }[r["group"]]
        k = r["seed"], r["repeat"], r["mode"], arm, r["subject"]
        require(k not in actual, "duplicate crossing")
        actual[k] = r
    ledger = []
    alarms = []
    deltas = []
    grants = []
    basekeys = seat.candidates()
    used = set()
    for alt in (False, True):
        mode = g.grid.MODES[int(alt)]
        for base in basekeys:
            seed = base["seed"]
            totals = {arm: Counter() for arm in ARMS}
            for i in range(seat.batch.RUNS):
                trial = {
                    arm: second.trial(base, i, cards, alt, climbs=64, inspire=arm)
                    for arm in ARMS[:4]
                }
                control = trial["none"]
                old = flight.contest(base, i, cards, "avoid", alt)
                expired = second.trial(
                    base, i, cards, alt, climbs=64, inspire="first", granted=3406
                )
                require(
                    control["stop"] == expired["stop"]
                    and not any(e[1] == "inspire" for e in expired["events"]),
                    "expired support",
                )
                require(
                    control["stop"] == "street" or old["stop"] != "street",
                    "lost inherited exit",
                )
                base_owl = seat.launch(base, i, alt, cards, spell)
                pet, gift = owl.flight(seed, i, base_owl["method"], alt)
                for arm in ARMS:
                    human = arm in trial
                    v = trial.get(arm)
                    inspired = bool(gift) if arm == "pet" else False
                    helped = (
                        bool(gift and gift[1] + 1 + gift[2] >= 11)
                        if arm == "pet"
                        else False
                    )
                    c = totals[arm]
                    if human:
                        stop = v["stop"]
                        spend = [e for e in v["events"] if e[1] == "inspire"]
                        require(
                            len(spend) <= 1 and v["attempts"] < 64,
                            "truncation or double charge",
                        )
                        if spend:
                            d = spend[0]
                            inspired = True
                            helped = d[-1]
                            grants.append(
                                dict(
                                    seed=seed,
                                    repeat=i,
                                    mode=mode,
                                    plan=arm,
                                    at=d[0],
                                    kind=d[2],
                                    face=d[3],
                                    mod=d[4],
                                    dc=d[5],
                                    extra=d[6],
                                    passed=int(d[7]),
                                    stop=stop,
                                )
                            )
                    else:
                        stop = (
                            pet["stop"]
                            if arm == "pet"
                            else base_owl["expedition"]["stop"]
                        )
                    ok = stop == "street"
                    people = ("Ref", "Wizard") if human else ("Wizard",)
                    confirmed = []
                    for person in people:
                        k = seed, i, mode, arm, person
                        r = actual.get(k)
                        if r:
                            used.add(k)
                            confirmed.append((r["handoff"], r["free"], r["response"]))
                        require(
                            (r is not None and r["handoff"] == 75) == ok,
                            "unsupported receipt",
                        )
                        if arm == "wing":
                            require(r is not None, "missing withdrawal")
                    if human and ok:
                        require(confirmed[0] == confirmed[1], "different common exit")
                    prev = control["stop"] == "street"
                    c["rolls"] += int(inspired)
                    c["passed"] += int(helped)
                    c["delivered"] += int(ok)
                    c["onlyHere"] += int(ok and not prev)
                    c["onlyBase"] += int(prev and not ok)
                    c["old"] += int(old["stop"] == "street")
                    c["broke"] += int(control["broke"])
                    c["fromDoor"] += int(ok and old["stop"] == "held-at-door")
                    c["fromWall"] += int(ok and old["stop"] == "failed-climb")
                    if ok:
                        c["free"] += int(confirmed[0][1] == 25)
                        c["pending"] += int(confirmed[0][1] is None)
                        if arm in ("none", "grasp", "wing"):
                            for w in contact.check(v, alt, not human, seed, i):
                                alarms.append(w | dict(plan=arm))
                    if human and arm != "none" and prev != ok:
                        deltas.append(
                            dict(
                                seed=seed,
                                repeat=i,
                                mode=mode,
                                plan=arm,
                                before=control["stop"],
                                after=stop,
                                attemptsBefore=control["attempts"],
                                attemptsAfter=v["attempts"],
                                used=spend[0][2] if spend else None,
                            )
                        )
            for arm, c in totals.items():
                require(
                    c["delivered"] == c["free"] + c["pending"],
                    "incomplete crew accounting",
                )
                ledger.append(
                    dict(
                        mode=mode,
                        seed=seed,
                        plan=arm,
                        pairs=seat.batch.RUNS,
                        handoff=c["delivered"],
                        freeAmongReceived=c["free"],
                        unresolvedAmongReceived=c["pending"],
                        onlyThis=c["onlyHere"],
                        onlyPlainRunner=c["onlyBase"],
                        dieSpent=c["rolls"],
                        rollReversed=c["passed"],
                        oldRunner=c["old"],
                        doorReleased=c["broke"],
                        addedFromDoor=c["fromDoor"] if arm == "none" else None,
                        addedFromWall=c["fromWall"] if arm == "none" else None,
                    )
                )
    require(len(used) == len(actual) and len(ledger) == 96, "orphan native records")

    def alarm_counts():
        by_key = defaultdict(Counter)
        for r in alarms:
            c = by_key[r["seed"], r["mode"], r["plan"], r["rule"]]
            c["attempts"] += 1
            c[r["terminal"]] += 1
            c["action"] += int(r["intercept"] == "action")
            c["service"] += int(r["bay"] == 1)
        for (seed, mode, arm, rule), c in by_key.items():
            yield dict(
                mode=mode,
                seed=seed,
                plan=arm,
                response=rule,
                baseline=c["attempts"],
                earlier=c["held"] + c["evaded"],
                ownTurn=c["action"],
                firstGrab=c["held"],
                saved=c["evaded"],
                bayInOne=c["service"],
            )

    return [ledger, deltas, grants, list(alarm_counts()), alarms]


def kit_check(cards):
    for q in seat.candidates():
        for who, bird in [("Ref", False), ("Wizard", False), ("Wizard", True)]:
            actor = q | {"subject": who}
            for length, count in [(50, 3), (50, 2), (25, 3), (50, 4)]:
                prep = kit.prepare(actor, 0, cards, "class", False)
                prep["resources"] = kit.budget(actor, "class", bird)
                v = rope.rope(actor, 0, cards, prep, count=count, length=length)
                yield dict(
                    seed=q["seed"],
                    player=who,
                    owl=int(bird),
                    length=length,
                    extra=count,
                    cash=prep["resources"]["cash"],
                    spentBefore=prep["resources"]["spent"],
                    charged=v["paid"],
                    remaining=v["balance"],
                    needed=v["feet"],
                    state=v["status"],
                )


def schedule(cards):
    # Counterfactual reruns end at the street. No receipt is inferred.
    for alt in (False, True):
        for q in seat.candidates():
            for pace, warn in (
                ("now", False),
                ("ledge", False),
                ("now", True),
                ("ledge", True),
            ):
                for arm in ARMS[:4]:
                    runs = [
                        second.trial(
                            q,
                            i,
                            cards,
                            alt,
                            climbs=64,
                            inspire=arm,
                            pace=pace,
                            warn=warn,
                        )
                        for i in range(seat.batch.RUNS)
                    ]
                    reached = [r["stop"] == "street" for r in runs]
                    if arm == "none":
                        baseline = reached
                    yield dict(
                        mode=g.grid.MODES[int(alt)],
                        seed=q["seed"],
                        pace=pace,
                        warning=int(warn),
                        plan=arm,
                        pairs=len(runs),
                        street=sum(reached),
                        lost=sum(
                            a and not b for a, b in zip(baseline, reached, strict=True)
                        ),
                        gain=sum(
                            b and not a for a, b in zip(baseline, reached, strict=True)
                        ),
                        wait=sum(
                            any(e[1] == "wait-near-lip" for e in r["events"])
                            for r in runs
                        ),
                        ready=sum(
                            any(e[1] == "catch-descent" for e in r["events"])
                            for r in runs
                        ),
                    )
