"""Check actual charges, users, damage and exits independently of the action producer."""

import gzip
import json
import sys
from collections import Counter, defaultdict
from hashlib import sha256
from pathlib import Path

from compare import physical
from source import GRIDS, inputs
from witness import settlement

from strength.adventure import exit_masks, volunteer_outcomes
from strength.adventure.chain_catalog import require
from strength.adventure.choice_passage import Turns
from strength.adventure.ironrot_grid import gap
from strength.adventure.rescue_targets import Casualty
from strength.adventure.validation import digest, encode
from strength.storage import ROOT

DOC = ROOT / "docs/work-notes"
CORE = ("fast", "ground", "lift", "self", "dual")
STAGES = ("example", "repeat", "other")


def read(file):
    return json.loads(file.read_bytes())


def who(state, i):
    if state[3] & (1 << i):
        return "dead"
    if state[4] & (1 << i):
        return "through"
    if (state[0] & (state[1] | state[2])) & (1 << i):
        return "outside"
    return "unknown"


def target(name, s):
    return {
        "fast": [],
        "ground": [],
        "lift": [s["runner"]],
        "self": [s["provider"]],
        "dual": [s["provider"], s["runner"]],
    }[name.removesuffix("PriorLine").removesuffix("Plain")]


def sight(s):
    a, b = s["provider"], s["runner"]
    require(
        a != b
        and s["roles"][a] == [["Artificer", 13]]
        and s["roles"][b] == [["Fighter", 13]]
        and s["gear"] in ("Tinker's Tools", "Thieves' Tools")
        and s["knot"] in (True, False),
        "participants",
    )
    before, touch = s["positions"]
    require(
        len(set(map(tuple, touch))) == len(touch) == 4
        and all(k > 0 for k in s["hp"])
        and (b == s["owner"] or s["spare"][b] >= 400),
        "unpaid meeting",
    )
    for i in range(4):
        require(
            gap(s["grid"], before[i], touch[i]) * 2 <= s["speed"][i]
            and gap(s["grid"], touch[a], touch[i]) <= 5
            and touch[i][2] == 85,
            "contact",
        )
    require(
        s["affordable"]
        == [
            rank
            for rank in (3, 4)
            if s["slots"][a][rank - 1] > int(s["payer"] == [a, rank])
        ],
        "reserved slot",
    )


def audit(seed, s, name, v):
    require("unsettled" not in v, "separate unresolved routes")
    result, mask, appointment, committed, stop, ledger = v["receipt"]
    trace = v["log"]
    signed = volunteer_outcomes.valid(result)
    end = exit_masks.verify(mask, s["hero"], signed)
    begin, casts, finish = ledger
    a, b = s["provider"], s["runner"]
    hand = target(name, s)
    first = s["quick"] if name == "fast" else b
    t = s["clock"] + int(first != s["owner"])
    expected = [
        s["clock"],
        t,
        s["owner"],
        first,
        [first] + [i for i in s["order"] if i != first],
    ]
    require(
        appointment == expected
        and begin == [[x, y] for x, y in zip(s["slots"], s["spent"], strict=True)],
        "different starting ledger",
    )
    settlement(s["clock"], stop, None, committed, signed["totalSlots"], ledger)
    expected_spells = []
    if hand:
        rank = 2 + len(hand)
        require(rank in s["affordable"], "overdrew dispel")
        expected_spells.append([t, a, "Fly", rank])
    if s["payer"][1]:
        expected_spells.append(
            [t + bool(hand), s["payer"][0], "Dispel Magic", s["payer"][1]]
        )
    require(
        [e for e in casts if e[2] in ("Fly", "Dispel Magic")] == expected_spells,
        "commitment",
    )
    active = False
    started = False
    lost = None
    pings = []
    livecheck = None
    release = None
    holder = None
    dropped = None
    cast = None
    departed = {}
    flight_steps = Counter()
    observations = Counter()
    impact = []
    rng = Turns(seed)
    last = s["clock"]
    lead = None
    dice = None
    for at, rd, event, *args in trace:
        require(
            last <= at <= stop
            and isinstance(at, int)
            and (not active or at - cast < 100),
            "unpaid time",
        )
        last = at
        rng.round = rd
        if event == "cast":
            c, level, subjects, before, after, implement = args
            require(
                not started
                and cast is None
                and at == t
                and c == a
                and hand
                and subjects == hand
                and level == 2 + len(hand)
                and before == s["slots"][a]
                and before[level - 1] > 0
                and s["gear"] == implement,
                "flight grant",
            )
            check = list(before)
            check[level - 1] -= 1
            require(check == after, "flight price")
            active = True
            cast = at
        elif event == "start":
            require(
                not started and at >= t + int(bool(hand)) + int(bool(s["payer"][1])),
                "free round",
            )
            actual, keeper, queue, initial, line, knot = args
            require(
                keeper == first
                and actual + 1 == signed["takenBy"]
                and set(queue) == {0, 1, 2, 3, "defenders"}
                and len(queue) == 5
                and knot == s["knot"],
                "opening",
            )

            def order(i):
                return (s["climbing"][i] or s["walls"][i], s["muscles"][i], i)

            require(initial == min(range(4), key=order), "initial rope")
            options = [i for i in range(4) if i not in hand]
            swap = (
                active and knot and initial in hand and not name.endswith("PriorLine")
            )
            require(
                line == (min(options, key=order) if swap else initial), "line owner"
            )
            started = True
            holder = actual
            lead = at
        elif event == "risk":
            require(active and args[0] == a and livecheck is None, "inactive spell")
            livecheck = args
        elif event == "check":
            c, dc, key, ok, faces, mod, prior, now, place, inside = args
            require(
                active
                and c == a
                and livecheck
                and not pings
                and key == livecheck[2] + "/con"
                and faces == [[key, 20, rng.number(key, 20)]],
                "review extra concentration die",
            )
            require(
                [row[0] for row in inside]
                == [k for k, n in enumerate(s["auras"]) if n],
                "missing aura evidence",
            )
            bonus = max(
                (
                    s["auras"][h]
                    for h, pt, awake, visible in inside
                    if awake and visible and gap(s["grid"], pt, place) <= 10
                ),
                default=0,
            )
            require(mod == s["casterCon"] + bonus, "save modifier")
            require(
                prior == now and (faces[0][2] + mod >= dc) == ok,
                "review rescue or roll",
            )
            pings.append((dc, ok))
            observations["checks"] += 1
        elif event == "harm":
            c, hp, new, key, amount, linked = args
            require(
                linked == (c == a and active) and 0 <= new <= hp and hp - new <= amount,
                "damage record",
            )
            if linked:
                require(livecheck == [a, hp, key], "unproven contact")
                livecheck = None
                if new == 0:
                    require(not pings, "save after collapse")
                    lost = "incapacitated"
                elif new < hp:
                    require(
                        len(pings) == 1
                        and pings[0][0] == min(30, max(10, (hp - new) // 2)),
                        "concentration DC",
                    )
                    if not pings[0][1]:
                        lost = "save"
                else:
                    require(not pings, "no damage")
                pings = []
        elif event == "end":
            why, locations = args
            require(
                active and release is None and [r[0] for r in locations] == hand,
                "double end",
            )
            if why in ("incapacitated", "save"):
                require(lost == why, "unproven interruption")
                for k, pos, exited in locations:
                    require(bool(exited) == (k in departed), "wrong flier")
                    if not exited and 0 < pos[2] < 85:
                        impact.append((k, pos[2]))
            elif why == "landed":
                require(
                    all(k in departed and departed[k][0] <= at for k in hand)
                    and not lost,
                    "unpaid landing",
                )
            else:
                require(
                    why == "portal" and signed["arrived"] and not lost,
                    "missing teleport",
                )
            observations["end." + why] += 1
            observations["duration"] = at - cast
            release = why
            active = False
        elif event == "fall":
            c, height, hp, new, amount, actor, rank = args
            require(
                not active and (c, height) in impact and 0 <= new <= hp,
                "unexpected descent",
            )
            impact.remove((c, height))
            if actor == -1:
                require(
                    rank == 0
                    and amount == rng.dice(f"lift/fall/{c}", height // 10, 6)
                    and hp - new <= amount,
                    "gravity",
                )
            else:
                require(
                    s["feather"][actor]
                    and [at, actor, "Feather Fall", rank] in casts
                    and amount == 0,
                    "unfunded feather",
                )
            observations["falls"] += 1
        elif event == "contact":
            require(
                args[3] == (not name.endswith("Plain")) and impact,
                "different collision",
            )
            observations["contact"] += 1
        elif event == "die":
            c, face, extra = args
            require(
                dice is None and face == rng.number(f"save/{c}", 20), "death stream"
            )
            dice = (c, face, extra)
        elif event == "saveLife":
            require(dice and args[0] == dice[0], "missing death save")
            q = Casualty(s["maxHP"][dice[0]], 1, True, character=True)
            q.hp = 0
            q.passed, q.failed = args[1]
            q.death_save(dice[1], dice[2])
            require(
                [[q.passed, q.failed], q.hp, q.stable, q.dead] == args[2:],
                "wrong death outcome",
            )
            dice = None
        elif event == "down":
            if args[2]:
                require(holder == args[0] and not dropped, "foreign fragment")
                dropped = args[1]
                observations["dropped"] += 1
        elif event == "recoverPiece":
            c, point, pos = args
            require(
                dropped == point and gap(s["grid"], point, pos) <= 5, "missing pickup"
            )
            dropped = None
            holder = c
        elif event == "move":
            c, before, after, exited = args
            pos, hp, flying, path, prone = before
            dest, remaining, still, final, _ = after
            require(started and (not lost or not active), "unsettled break")
            require(
                not impact
                and not pings
                and not livecheck
                and c not in departed
                and flying == still == (active and c in hand)
                and not (lost and active)
                and path <= final <= len(s["route"][c]),
                "movement after interruption",
            )
            if flying and path != final:
                distance = sum(s["route"][c][path:final])
                cap = max(s["speed"][c], 60) * (2 + s["dash"][c])
                require(
                    distance + int(prone) * (s["speed"][c] // 2) <= cap, "overflight"
                )
                flight_steps[c] += distance
            if exited:
                require(
                    dest == [-30, 0, 0]
                    and final == len(s["route"][c])
                    and remaining > 0,
                    "bad exit",
                )
                departed[c] = (at, rd)
        elif event == "finish":
            key, last_holder, loose, out, hours, water, food = args
            require(
                started
                and stop == at
                and key + 1 == signed["secondHeld"]
                and mask[0] == exit_masks.bits(out),
                "invalid finish",
            )
            if not signed["arrived"]:
                require(
                    set(out) == set(departed)
                    and holder == last_holder
                    and loose == bool(dropped)
                    and bool(signed["pieceOut"]) == (not loose and holder in out),
                    "custody",
                )
                if signed["delivered"]:
                    require(
                        key in out
                        and last_holder in out
                        and len(out) == signed["crossed"]
                        and 2 <= hours <= 16
                        and 2 * food == water == 2 * len(out) * (1 + int(hours > 8)),
                        "walking charges",
                    )
            else:
                require(signed["paid"] and signed["delivered"], "transport")
        elif event != "sharing":
            raise ValueError("unverified event")
    require(
        bool(hand) == (cast is not None) == bool(release)
        and not active
        and not pings
        and not livecheck
        and dice is None
        and not impact
        and trace[-1][2] == "finish"
        and lead is not None,
        "incomplete",
    )
    for j, r in enumerate(v["terminal"]):
        require(
            j == r[0]
            and bool(r[1]) == bool(mask[1] & (1 << j))
            and r[2] == bool(mask[3] & (1 << j))
            and r[3] == bool(mask[2] & (1 << j)),
            "terminal health",
        )
    observations.update(
        n=1,
        delivered=signed["delivered"],
        acquired=signed["acquired"],
        thirdOut=signed["pieceOut"],
        runnerAcquired=int(signed["takenBy"] == b + 1),
        safe=end["selfSafe"] + end["friends"],
        dead=end["dead"],
        open=end["open"],
        crossed=end["crossed"],
        slots=signed["totalSlots"],
        paid=len(casts),
        fee=appointment[1] - appointment[0],
        fly=int(bool(hand)),
        pending=int(not signed["delivered"] and end["dead"] != 4),
        finished=stop - s["clock"],
    )
    for label, c in [("provider", a), ("runner", b)]:
        status = who(mask, c)
        observations[label + "." + status] += 1
        observations[label + "Safe"] = int(status in ("through", "outside"))
        observations[label + "Used"] = finish[c][1] - begin[c][1]
        observations[label + "Flew"] = int(flight_steps[c] > 0)
        if c in departed:
            observations[label + "Exit"] = departed[c][1]
    observations["both"] = observations["runnerSafe"] * observations["providerSafe"]
    observations["bothWithDelivery"] = observations["both"] * observations["delivered"]
    observations["casterDiedDelivery"] = (
        observations["provider.dead"] * observations["delivered"]
    )
    for j, (left, num) in enumerate(finish):
        status = who(mask, j)
        observations[status + "Left"] += sum(left)
        observations[status + "Used"] += num - begin[j][1]
    return observations


def paired(a, b):
    z = Counter(n=1)
    for m in (
        "delivered",
        "safe",
        "dead",
        "open",
        "providerSafe",
        "provider.dead",
        "runnerSafe",
        "both",
        "bothWithDelivery",
        "paid",
        "throughLeft",
        "outsideLeft",
    ):
        d = b[m] - a[m]
        z[m + ".before"] += a[m]
        z[m + ".after"] += b[m]
        if d:
            z[m + (".more" if d > 0 else ".less")] += 1
    for role in ("provider", "runner"):
        t = role + "Exit"
        if a[t] and b[t]:
            z[t + ".matched"] += 1
            z[t + ".before"] += a[t]
            z[t + ".after"] += b[t]
            z[t + ".earlier"] += int(b[t] < a[t])
            z[t + ".later"] += int(b[t] > a[t])
    return z


def rollup(data):
    table = defaultdict(Counter)
    rows = []
    seen = set()
    for stage, j, i, n, case, first, second in data:
        require(j not in seen, "old location twice")
        seen.add(j)
        for g, (s, arms) in zip(GRIDS, (first, second), strict=True):
            require(
                g == s["grid"] and s["hero"] == case[1].index(0), "wrong comparison"
            )
            sight(s)
            expect = {"ground", "fast"}
            if 3 in s["affordable"]:
                expect.update(("lift", "self"))
            if 4 in s["affordable"]:
                expect.add("dual")
            require(
                expect == set(arms) & set(CORE)
                and not any(
                    k.removesuffix("PriorLine").removesuffix("Plain") not in expect
                    for k in arms
                ),
                "unmatched controls",
            )
            values = {k: audit(case[0], s, k, r) for k, r in arms.items()}
            for k in expect - {"ground", "fast"}:
                move = next(e for e in arms[k]["log"] if e[2] == "start")
                require(
                    (move[-3] != move[-2]) == ((k + "PriorLine") in arms)
                    and any(e[2] == "contact" for e in arms[k]["log"])
                    == ((k + "Plain") in arms),
                    "missing ruling",
                )
            groups = [(stage, "all")]
            if stage != "example":
                groups.append((stage, str(j // 286 + 1)))
            for name, batch in groups:
                if "lift" in values:
                    pattern = "".join(
                        str(values[k]["delivered"]) for k in ("fast", "ground", "lift")
                    )
                    table[name, g, batch, "deliveryPatterns"][pattern] += 1
                for tag, x in values.items():
                    table[name, g, batch, tag].update(x)
                for a, b in (
                    ("ground", "lift"),
                    ("fast", "lift"),
                    ("ground", "fast"),
                    ("ground", "self"),
                    ("lift", "self"),
                    ("ground", "dual"),
                    ("lift", "dual"),
                    ("self", "dual"),
                    ("liftPriorLine", "lift"),
                    ("selfPriorLine", "self"),
                    ("dualPriorLine", "dual"),
                    ("liftPlain", "lift"),
                    ("dualPlain", "dual"),
                ):
                    if a in values and b in values:
                        table[name, g, batch, a + "-" + b].update(
                            paired(values[a], values[b])
                        )
            rows.append([stage, j, i, g, values])
    return ordered(table), rows


def ordered(table):
    return [[*k, row] for k, row in sorted(table.items())]


def check(raw, folders, out):
    previous = read(DOC / "discovery-20261230/trial.json")
    old = json.loads(
        gzip.decompress((DOC / "discovery-20261230/cases.json.gz").read_bytes())
    )
    require(digest(old) == previous["checked"], "old sample drift")
    observations = {j: (i, h, m) for j, i, h, _, m in old}
    src = Path(__file__).parent
    manifest = {}
    tags = {}
    for stage, folder in zip(STAGES, folders, strict=True):
        m = read(folder / "signed.json")
        require(
            not m["eligible"]
            and m["stage"] == stage
            and all(
                sha256((src / f).read_bytes()).hexdigest() == v
                for f, v in m["checks"].items()
            ),
            "unsigned run",
        )
        tags[stage] = digest(m)
        for j, i, h in m["records"]:
            require(
                j not in manifest
                and ((j in observations) == (stage != "other"))
                and ((j == 238) == (stage == "example")),
                "leakage",
            )
            manifest[j] = (i, h, stage, folder)
    data = []
    hold = Counter()
    for j, case, archive in inputs(raw):
        if j not in manifest:
            continue
        i, h, stage, folder = manifest.pop(j)
        row = json.loads(gzip.decompress((folder / f"{j}.gz").read_bytes()))
        require(
            row[:2] == [j, i] and row[3] == case and digest(row) == h, "foreign history"
        )
        for expected, (s, L) in zip(GRIDS, row[4:], strict=True):
            g = s["grid"]
            orig = next(v for v in archive if v[:2] == [i, g])
            require(
                expected == g
                and orig[2:6] == [row[2], s["entrance"], s["at"], s["previous"]]
                and s["clock"] == orig[-2]["at"]
                and s["payer"] == orig[-2]["payer"]
                and s["owner"] == orig[-2]["key"]
                and s["quick"] == orig[-2]["quick"]
                and s["order"] == orig[-2]["base"]
                and s["slots"] == [v[2] for v in orig[-2]["resources"]]
                and s["hp"] == [v[0] for v in orig[-2]["view"]]
                and s["positions"] + [s["spare"]] == orig[-2]["route"],
                "starting point changed",
            )
            require(
                physical(L["fast"]["receipt"]) == physical(orig[-1]["fast"]),
                "other fast",
            )
            hold["fast"] += 1
            # Verify the independently signed physical route wherever one already exists.
            if j in observations:
                slot, num, cases = observations[j]
                require((i, row[2]) == (slot, num), "other card")
                old_stamp = next(
                    item[3]
                    for item in cases[g]["choices"]
                    if item[0][:2] == [s["runner"]] * 2
                )
                require(
                    old_stamp == digest(physical(L["ground"]["receipt"])),
                    "old dual duty",
                )
                hold["auditedWalker"] += 1
            else:
                for q in orig[-1].values():
                    if q[2][3] == s["runner"] and q[2][4][0] == s["runner"]:
                        require(
                            physical(q) == physical(L["ground"]["receipt"]),
                            "changed price",
                        )
                        hold["priorWalker"] += 1
                        break
        data.append([stage, *row])
    require(not manifest and not out.exists(), "incomplete")
    table, cases = rollup(data)
    out.mkdir()
    for name, records in (("events", data), ("matched", cases)):
        raw = encode(records)
        p = out / f"{name}.json.gz"
        p.write_bytes(gzip.compress(raw, compresslevel=8, mtime=0))
        require(gzip.decompress(p.read_bytes()) == raw, "different results")
    stats = dict(
        eligible=False,
        source=tags,
        sample=previous["checked"],
        checks=hold,
        data=digest(data),
        decisions=digest(cases),
        counts=table,
    )
    (out / "outcomes.json").write_bytes(encode(stats))
    print(hold, len(cases), sum(len(r[4]) for r in cases), digest(stats))


if __name__ == "__main__":
    archive, *folders, out = map(Path, sys.argv[1:])
    check(archive, folders, out)
