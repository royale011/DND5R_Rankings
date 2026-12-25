"""Paired day contributions. A commander cannot sign on behalf of lost objectives."""

import json
import lzma
import sys
from collections import Counter, defaultdict
from fractions import Fraction as F
from itertools import combinations, product
from pathlib import Path

from strength.adventure import (
    fort_map,
    grid_policy,
    sortie_board,
    watch_day,
    watch_pursuit,
)
from strength.adventure.captive_report import data
from strength.adventure.chain_catalog import read, require
from strength.adventure.chapter_trials import save
from strength.adventure.live_pilot import ROOT, sha
from strength.adventure.margin_review import LABELS, classify
from strength.adventure.validation import digest, encode

if __package__:
    from . import outcome_shares as score
    from . import stages_patrol as play
else:
    import outcome_shares as score
    import stages_patrol as play

SOURCE = play.archived.PUBLIC
OUTPUT = ROOT / "docs/work-notes/stages-20261225"
TAPE = "meetings.jsonl.xz"
CURRENT = score.OutcomeRule(play.book.TRAIL, F(1, 4))
ARMS = ("stand", "respond", "missed", "defend")
POINTS = (0, 10, 25, 50, 100)


def metadata():
    paths = (
        "7/entries/2",
        "8/entries/3/entries/4",
        "8/entries/3/entries/5",
        "8/entries/3/entries/7/entries/0",
        "9/entries/4/entries/0",
        "10/entries/0",
        "10/entries/1",
        "10/entries/2",
    )
    prefix = "/adventureData/0/data/4/entries/"
    ref = "adventure/adventure-aud.json"
    pins = {ref + "#" + prefix + k: digest(read(ref, prefix + k)) for k in paths}
    modules = (
        play,
        score,
        play.book,
        play.fort,
        play.relay_station,
        play.FIRST,
        play.POST,
        play.archived,
        play.play,
        play.trace,
        play.word,
        play.watch,
        play.safety,
        play.lane,
        play.guard,
        sortie_board,
        fort_map,
        watch_pursuit,
        watch_day,
        grid_policy,
    )
    files = [Path(__file__), *(Path(m.__file__) for m in modules)]
    return {
        "schema": "independent-goals/2",
        "rankEligible": False,
        "targets": list(CURRENT.targets),
        "prior": sha((SOURCE / "evidence.json").read_bytes()),
        "otherDay": sha(
            (SOURCE.parent / "volunteer-exit-20261225/steps.csv.gz").read_bytes()
        ),
        "sources": pins,
        "programs": {p.name: sha(p.read_bytes()) for p in files},
    }


def assess(status, body, seat):
    safe, dead = status[:2]
    require(
        type(safe) is int
        and type(dead) is int
        and not safe & dead
        and (safe | dead) <= 7
        and min(safe, dead) >= 0,
        "overlapping people",
    )
    known = safe.bit_count()
    unknown = 3 - known - dead.bit_count()
    if body is not None:
        z = play.archived.checks.terms.details(body[0])
        alive, casualties = z["confirmed"], z["loss"]
        delivered = body[1][play.RESULT.index("delivery")]
        require(
            z["patrol"] == known
            and z["arrived"] <= status[10]
            and z["task"] <= delivered <= z["arrived"] <= 1,
            "changed approach",
        )
        hit = z["arrived"]
    else:
        alive, casualties = status[3:5]
        require(
            sum(status[5:7]) == 1 and alive | casualties == 15, "unsupported evacuation"
        )
        hit = delivered = 0
    state = play.play.base.Status.reconcile(15, alive, casualties)
    stored = {
        name: True if safe & (1 << j) else False if dead & (1 << j) else None
        for j, name in enumerate(CURRENT.targets)
    }
    low, high = CURRENT.read(stored, True if delivered else None)
    require(
        12 * low == 9 * delivered + known and 12 * high == 9 + known + unknown,
        "different share",
    )
    return Counter(
        n=1,
        late=delivered - int(bool(body and body[0][play.DETAIL.index("task")])),
        trip=int(body is None),
        passengers=status[2].bit_count(),
        partial=int(0 < known < 3),
        distinct=int(bool(known and not status[10])),
        first=known,
        losses=dead.bit_count(),
        unresolved=unknown,
        arrived=hit,
        finish=delivered,
        lower=int(12 * low),
        upper=int(12 * high),
        residual=known * (1 - delivered),
        saved=state.safe.bit_count(),
        dead=state.dead.bit_count(),
        open=state.open.bit_count(),
        selfSafe=int(bool(state.safe & (1 << seat))),
        friends=(state.safe & ~(1 << seat)).bit_count(),
        all=int(state.safe == 15),
    )


def contact(raw, stats, arm):
    s, body, left, receipt, waited, clock = raw
    require(arm in ARMS, "unknown response")
    require(
        len(s) == 11
        and len(clock) == 2
        and type(clock[1]) is int
        and clock[1] >= 0
        and clock[0] >= (4 if arm == "missed" else 1),
        "unpaid time",
    )
    stats["tower"] = int(clock[1] > 0)
    if arm == "missed":
        require(s[:2] == [0, 7], "old soldiers revived")
    require(bool(left) == bool(stats["arrived"]), "missing fort")
    if left:
        active, alive, dead, fallen = left
        require(
            not (active & ~s[0] or alive & ~s[0] or fallen & ~active or alive & dead)
            and dead == fallen | s[1]
            and (alive | dead) <= 7
            and not (s[0] & ~active & ~alive),
            "different patrol",
        )
        stats.update(
            exposed=active.bit_count(),
            laterLoss=fallen.bit_count(),
            onSitePending=(s[0] & ~(alive | dead)).bit_count(),
            lostTrio=int(fallen == 7),
        )
    require(
        len(receipt) == stats["finish"] and (receipt or not waited), "partial receipt"
    )
    if not receipt:
        return None
    phase, carrier, actor, hp, others, people, withdrawn = receipt[0]
    require(
        phase == ("initial" if body[0][play.DETAIL.index("task")] else "continued")
        and carrier == body[0][play.DETAIL.index("departed")] - 1
        and actor in range(4)
        and body[0][play.DETAIL.index("confirmed")] & (1 << actor)
        and people == left
        and hp > 0
        and set(others) <= set(play.book.COURT + play.book.INSIDE)
        and len(set(others)) == len(others)
        and set(withdrawn) <= set(play.book.COURT)
        and (others or left[1]),
        "unverified alliance",
    )
    require(
        all(
            o > 0 and n > 0 and 0 <= t < remain and limit >= 0
            for _, o, n, remain, t, _, limit in waited
        ),
        "unsecured wait",
    )
    stats.update(
        joinWithAll=int(s[0] == 7),
        joinWithout=int(s[1] == 7),
        savedThenLost=int(s[0] == 7 and left[3] == 7),
        laterDead=left[3].bit_count(),
        laterUnknown=3 - (left[1] | left[2]).bit_count(),
        joinedLostAll=int(left[2] == 7),
        allBack=int(left[1] == 7),
        different=int(s[0] != 7),
        coLocated=int(any(rec[-1] for rec in waited)),
    )
    return {
        "stage": phase,
        "courier": carrier,
        "received": actor,
        "Nor": hp,
        "other": "/".join(others),
        "watch": len(waited),
        "clock": clock[0],
        "S4": clock[1],
        "sharedOrigin": stats["coLocated"],
        "rescued": s[0],
        "roadDead": s[1],
        "deployed": left[0],
        "presentOrSafe": left[1],
        "confirmedDead": left[2],
        "fellLater": left[3],
    }


FIELDS = ("finish", "first", "lower", "saved", "dead", "open")


def pair_table(groups):
    """Two separate missions in the same level, not consecutive events or a rating."""
    earlier = SOURCE.parent / "volunteer-exit-20261225"
    events = {}
    for row in data(earlier / "steps.csv.gz"):
        if row["scope"] != "panel":
            continue
        key = (row["batch"], row["grid"], int(row["index"]), row["case"])
        n, got, handed = (int(row[k]) for k in ("n", "acquired", "delivered"))
        require(
            key not in events
            and row["wave"] == "confirmation"
            and 0 <= handed <= got <= n,
            "missing fragment",
        )
        events[key] = (n, got, handed)
    require(len(events) == 492, "missing holder")
    panel = []
    inversions = {}
    for arm, case, batch, mode in product(
        ARMS, ("same", "fast"), ("a", "b", "all"), play.MODES
    ):
        cells = [groups[batch, mode, arm, i] for i in range(41)]
        other = [events[batch, mode, i, case] for i in range(41)]
        require(
            all(c["n"] == item[0] for c, item in zip(cells, other, strict=True)),
            "different panels",
        )
        finished = [300 * (row["finish"] + other[j][2]) for j, row in enumerate(cells)]
        for road, fragment in (
            (0, 0),
            (10, 0),
            (25, 0),
            (50, 0),
            (0, 25),
            (25, 25),
            (50, 25),
        ):
            values = []
            for j, cell in enumerate(cells):
                n, got, hand = other[j]
                extra = score.tally(n, 3 * got, hand, 3, fragment, linked=True)
                require(
                    extra
                    == score.legacy(n, 3 * got, hand, 3 * (got - hand), 3, fragment),
                    "counted fragment twice",
                )
                total = score.tally(n, cell["first"], cell["finish"], 3, road) + extra
                values.append(total)
            switches = {
                (i, j, values[i] > values[j])
                for i, j in combinations(range(1, 41), 2)
                if (finished[i] - finished[j]) * (values[i] - values[j]) < 0
            }
            inversions[arm, case, batch, mode, road, fragment] = switches
            delta = [x - values[0] for x in values]
            panel.append(
                dict(
                    arm=arm,
                    holder=case,
                    batch=batch,
                    grid=mode,
                    road=road,
                    fragment=fragment,
                    n=n,
                    inversions=len(switches),
                    positive=sum(x > 0 for x in delta),
                    negative=sum(x < 0 for x in delta),
                    **{"delta" + str(i): delta[i] for i in range(1, 41)},
                )
            )
    for r in panel:

        def same_direction(arms, holds, batches, r=r):
            return len(
                set.intersection(
                    *(
                        inversions[a, c, b, m, r["road"], r["fragment"]]
                        for a, c, b, m in product(arms, holds, batches, play.MODES)
                    )
                )
            )

        r["bothGrids"] = same_direction((r["arm"],), (r["holder"],), ("all",))
        r["bothGridsBothBatches"] = same_direction(
            (r["arm"],), (r["holder"],), ("a", "b")
        )
        r["bothGridsBothBatchesBothHolders"] = same_direction(
            (r["arm"],), ("same", "fast"), ("a", "b")
        )
    return panel


def compare_cover(one, two):
    """Compare only actual time-matched arrivals. Never pick a route ex post."""
    (a, first), (b, second) = one, two
    require(
        a[0] == b[0]
        and a[2][0] == b[2][0]
        and first["arrived"] == second["arrived"] == 1,
        "different dispatch",
    )
    left, right = a[2][3], b[2][3]
    gained = second["finish"] - first["finish"]
    extra = (right & ~left).bit_count()
    prevented = (left & ~right).bit_count()
    return Counter(
        meetings=1,
        gained=int(gained > 0),
        lost=int(gained < 0),
        both=first["finish"] * second["finish"],
        neither=int(not (first["finish"] or second["finish"])),
        additional=extra,
        spared=prevented,
        addWithoutGain=extra * int(gained <= 0),
        withUnchangedReceipt=int(gained == 0 and extra > 0),
        withMore=int(gained > 0 and extra > 0),
        withLess=int(gained < 0 and extra > 0),
        heroHigher=int(second["saved"] > first["saved"]),
        heroLower=int(second["saved"] < first["saved"]),
        heroSaved=second["saved"] - first["saved"],
        heroDead=second["dead"] - first["dead"],
        heroPending=second["open"] - first["open"],
        earned=9 * gained,
        retained=9 * gained + prevented - extra,
    )


def trade_table(pairs, groups):
    output = []
    for (batch, mode, i), c in sorted(pairs.items()):
        a, b = [groups[batch, mode, arm, i] for arm in ("stand", "defend")]
        require(
            a["arrived"] == b["arrived"] == c["meetings"]
            and a["finish"] == c["both"] + c["lost"]
            and b["finish"] == c["both"] + c["gained"]
            and c["meetings"] == c["gained"] + c["lost"] + c["both"] + c["neither"]
            and c["additional"] - c["spared"] == b["laterLoss"] - a["laterLoss"]
            and c["earned"] == b["lower"] - a["lower"]
            and c["retained"] == c["earned"] - b["laterLoss"] + a["laterLoss"]
            and c["heroSaved"] + c["heroDead"] + c["heroPending"] == 0,
            "unmatched switch",
        )
        ref = pairs[batch, mode, 0]
        output.append(
            dict(
                batch=batch,
                grid=mode,
                index=i,
                **c,
                earnedNet=c["earned"] - ref["earned"],
                retainedNet=c["retained"] - ref["retained"],
            )
        )
    return output


def stress(groups):
    """Do not infer weights from ordering. Cross-check both the tactical and the between-seat contrasts."""
    rows = []
    consistent = {}
    for grid, batch, points in product(play.MODES, ("a", "b", "all"), POINTS):
        base = groups[batch, grid, "stand", 0]
        expanded = groups[batch, grid, "defend", 0]

        def gap(stand, defend, loss, base=base, expanded=expanded, points=points):
            d = (
                defend["finish"]
                - stand["finish"]
                - (expanded["finish"] - base["finish"])
            )
            deaths = (
                defend["laterLoss"]
                - stand["laterLoss"]
                - (expanded["laterLoss"] - base["laterLoss"])
            )
            return (100 - points) * 3 * d - (points * deaths if loss else 0)

        flipped = set()
        for i in range(1, 41):
            pair = [groups[batch, grid, arm, i] for arm in ("stand", "defend")]
            now, then = (gap(*pair, k) for k in (False, True))
            if now * then < 0:
                flipped.add((i, now > 0))
        consistent[grid, batch, points] = flipped
        for arm in ARMS:
            vals = [groups[batch, grid, arm, i] for i in range(41)]
            x = [score.tally(v["n"], v["first"], v["finish"], 3, points) for v in vals]
            y = [k - points * v["laterLoss"] for k, v in zip(x, vals, strict=True)]
            rows.append(
                {
                    "arm": arm,
                    "grid": grid,
                    "batch": batch,
                    "share": points,
                    "order": sum(
                        (x[i] - x[j]) * (y[i] - y[j]) < 0
                        for i, j in combinations(range(1, 41), 2)
                    ),
                    "defenseVsCover": len(flipped),
                    "seats": " ".join(str(i) for i, _ in sorted(flipped)),
                }
            )
    for r in rows:
        matches = set.intersection(
            *(consistent[g, b, r["share"]] for g, b in product(play.MODES, ("a", "b")))
        )
        r.update(
            everyBatch=len(matches), common=" ".join(str(i) for i, _ in sorted(matches))
        )
    return rows


def summarize(groups, meetings, pairs):
    totals = []
    tests = []
    changes = []
    for grid, batch in product(play.MODES, ("a", "b", "all")):
        side = {"grid": grid, "batch": batch}
        book = {arm: [groups[batch, grid, arm, i] for i in range(41)] for arm in ARMS}
        for arm, values in book.items():
            ref = values[0]
            for i, r in enumerate(values):
                if arm in ("missed", "defend") and i:
                    for field in FIELDS:
                        a = r[field] - book["stand"][i][field]
                        b = ref[field] - book["stand"][0][field]
                        changes.append(
                            dict(
                                **side,
                                arm=arm,
                                index=i,
                                field=field,
                                own=a,
                                ordinary=b,
                                net=a - b,
                                direction=classify((a, a), (b, b)),
                            )
                        )
                n = 572 if batch == "all" else 286
                require(
                    r["n"] == n
                    and r["first"] + r["losses"] + r["unresolved"] == 3 * n
                    and r["saved"] + r["open"] + r["dead"] == 4 * n
                    and r["selfSafe"] + r["friends"] == r["saved"]
                    and r["finish"] == r["joinWithAll"] + r["different"]
                    and 0
                    <= r["laterDead"]
                    <= r["laterLoss"]
                    <= r["exposed"]
                    <= r["first"]
                    and r["savedThenLost"] <= r["lostTrio"],
                    "missing task",
                )
                value = score.tally(n, r["first"], r["finish"], 3, 25)
                old = score.legacy(n, r["first"], r["finish"], r["residual"], 3, 25)
                require(
                    value == 25 * r["lower"]
                    and old - value
                    == 25 * (3 * r["finish"] + r["residual"] - r["first"]),
                    "bad mass",
                )
                row = dict(**side, arm=arm, index=i, **r)
                row.update(
                    score300=value,
                    prior300=old,
                    change300=value - old,
                    delta300=value - 25 * ref["lower"],
                    low300=25 * (r["lower"] - ref["upper"]) if i else 0,
                    high300=25 * (r["upper"] - ref["lower"]) if i else 0,
                    keep300=value - 25 * r["laterLoss"],
                    keepDelta300=value
                    - 25 * r["laterLoss"]
                    - 25 * (ref["lower"] - ref["laterLoss"]),
                )
                totals.append(row)
            for pct in POINTS:
                previous = []
                candidate = []
                for r in values:
                    previous.append(
                        score.legacy(
                            r["n"], r["first"], r["finish"], r["residual"], 3, pct
                        )
                    )
                    candidate.append(
                        score.tally(r["n"], r["first"], r["finish"], 3, pct)
                    )
                compare = [
                    (
                        previous[i] - previous[j],
                        candidate[i] - candidate[j],
                        values[i]["finish"] - values[j]["finish"],
                    )
                    for i, j in combinations(range(1, 41), 2)
                ]
                tests.append(
                    dict(
                        **side,
                        arm=arm,
                        share=pct,
                        comparisons=len(compare),
                        vsOverride=sum(a * b < 0 for a, b, c in compare),
                        tiesChanged=sum((a == 0) != (b == 0) for a, b, c in compare),
                        vsFinish=sum(c * b < 0 for a, b, c in compare),
                    )
                )
    prior = data(SOURCE / "history.csv")
    for arm, grid, field in product(("defend", "missed"), play.MODES, FIELDS):
        items = Counter(
            x["direction"]
            for x in changes
            if x["arm"] == arm
            and x["grid"] == grid
            and x["field"] == field
            and x["batch"] == "all"
        )
        require(items.total() == 40, "changed denominator")
        prior.append(
            dict(
                scope=f"13/checkpoint/{arm}/{grid}/{field}",
                n=40,
                **{k: items[k] for k in LABELS},
            )
        )
    cols = sorted({k for r in totals for k in r})
    return {
        "groups": [{k: r.get(k, 0) for k in cols} for r in totals],
        "witness": meetings,
        "paired": pair_table(groups),
        "trade": trade_table(pairs, groups),
        "checkpoint": stress(groups),
        "sensitivity": tests,
        "motions": changes,
        "history": prior,
    }


def check_landing(mode, _key, points):
    base = fort_map.FLOOR
    a, b = play.LANDING, play.S4_DOOR
    require(a not in base and b in base, "wrong base")
    for grid in points:
        grid_policy.consistent(
            a in grid
            and {pt for pt, *_ in fort_map.neighbours(a, 1, grid)} == {b}
            and fort_map.travel(mode, (a, b), floor=grid) == (5, 0),
            "lost landing or tower shortcut",
        )


def measurement():
    floors = fort_map.FLOOR | {play.LANDING}
    positions = {
        mode: {
            ("tower",): tuple(
                sortie_board.layout(floors, opened) for opened in (False, True)
            )
        }
        for mode in play.MODES
    }
    stair = grid_policy.choose(positions, check_landing)
    _, base = watch_day.fields()
    bad = {**stair["quarantined"], **base["quarantined"]}
    require("alternating" not in bad, "unverified distance")
    return {"primary": "alternating" if bad else "square", "quarantined": bad}


def evaluate(folder):
    meta = metadata()
    geometry = measurement()
    require(geometry["primary"] in play.MODES, "geometry unresolved")
    # Both complete panels remain on disk. Only the admitted one is primary.
    meta["distance"] = geometry
    deck = play.play.led.bundles(
        json.loads((play.archived.checks.PUBLIC / "receipts.json").read_bytes())["deck"]
    )
    groups = defaultdict(Counter)
    proofs = []
    pairs = defaultdict(Counter)
    with (
        lzma.open(SOURCE / play.archived.TAPE) as past,
        lzma.open(folder / TAPE) as tape,
    ):
        for at, case in enumerate(play.play.model.fresh()):
            seed, order, _ = case
            tag, active, stand, guard = json.loads(next(past))
            n, original, late, cover = json.loads(next(tape))
            require(
                seed == n == tag
                and len(active) == len(stand) == len(late) == len(cover) == 82,
                "different scenario",
            )
            poses = list(play.play.led.assigned(case, deck))
            edits = {(policy, i, mode): rec for policy, i, mode, rec in guard}
            witness = {(a, i, m): (id_, v) for a, i, id_, m, v in original}
            require(
                len(edits) == len(guard) and len(witness) == len(original),
                "repeated event",
            )
            roster = {}
            matches = {}
            for arm, inputs in zip(ARMS, (stand, active, late, cover), strict=True):
                modes = sorted(play.MODES) if arm in ARMS[:2] else play.MODES
                for j, item in enumerate(inputs):
                    ix = j // 2
                    mode = modes[j % 2]
                    hand = poses[ix][1]
                    if arm in ARMS[:2]:
                        require(item[:2] == [hand, mode], "unmatched hand")
                        key = (arm, ix, mode)
                        status, body = play.archived.apply_guard(
                            Counter(), item[2], edits, key
                        )
                        status = status[:11]
                        if body is not None:
                            body = body[:2]
                        raw = None
                        if key in witness:
                            id_, raw = witness.pop(key)
                            require(
                                id_ == hand and raw[:2] == [status, body],
                                "changed prior",
                            )
                        if arm == "stand":
                            roster[ix, mode] = status
                    else:
                        require(item[:4] == ["stand", ix, hand, mode], "wrong roster")
                        raw = item[4]
                        status, body = raw[:2]
                        if arm == "defend":
                            require(
                                status == roster[ix, mode], "changed before station"
                            )
                    obs = assess(status, body, order.index(0))
                    require(not obs["arrived"] or raw is not None, "missing arrival")
                    if arm in ARMS[:2]:
                        require(
                            bool(obs["arrived"]) == (raw is not None), "false arrival"
                        )
                    if raw:
                        info = contact(raw, obs, arm)
                        if info:
                            proofs.append(
                                dict(seed=seed, index=ix, arm=arm, grid=mode, **info)
                            )
                    if obs["arrived"] and arm == "stand":
                        matches[ix, mode] = (raw, obs)
                    if obs["arrived"] and arm == "defend":
                        shift = compare_cover(matches.pop((ix, mode)), (raw, obs))
                        for at_batch in ("all", "ab"[at // 286]):
                            pairs[at_batch, mode, ix].update(shift)
                    for batch in ("all", "ab"[at // 286]):
                        groups[batch, mode, arm, ix].update(obs)
            require(not witness and not edits and not matches, "unused evidence")
        require(not past.read(1) and not tape.read(1), "extra records")
    for arm, file in (("stand", "standing.csv"), ("respond", "rescue.csv")):
        for t in data(SOURCE / file):
            item = groups[t["batch"], t["grid"], arm, int(t["index"])]
            require(
                all(
                    item[k] == int(t[k])
                    for k in (
                        "first",
                        "finish",
                        "saved",
                        "dead",
                        "open",
                        "selfSafe",
                        "friends",
                        "residual",
                    )
                ),
                "different totals",
            )
    require(
        len(proofs)
        == len({(p["seed"], p["arm"], p["index"], p["grid"]) for p in proofs}),
        "duplicate handoff",
    )
    return meta, summarize(groups, proofs, pairs)


def publish(root, out):
    require(
        not out.exists() and not out.resolve().is_relative_to(ROOT.resolve()),
        "external output",
    )
    out.mkdir()
    cases = play.play.model.fresh()
    for folder in ("prior", "missed", "defend"):
        require(
            {q.name for q in (root / folder).iterdir()}
            == {f"{c[0]}.json" for c in cases},
            "incomplete series",
        )
    with lzma.open(out / TAPE, "wb", preset=4) as tape:
        for seed, *_ in cases:
            items = []
            for folder in ("prior", "missed", "defend"):
                n, x = json.loads((root / folder / f"{seed}.json").read_bytes())
                require(seed == n, "changed seed")
                items.append(x)
            tape.write(encode([seed, *items]) + b"\n")
    meta, tables = evaluate(out)
    meta["tape"] = sha((out / TAPE).read_bytes())
    meta["files"] = [
        save(out, k, v, compress=k == "motions") for k, v in tables.items()
    ]
    (out / "evidence.json").write_bytes(encode(meta) + b"\n")
    return [(k, len(q)) for k, q in tables.items()]


def verify(folder=OUTPUT):
    parts = json.loads((folder / "evidence.json").read_bytes())
    names = parts.pop("files")
    require(parts.pop("tape") == sha((folder / TAPE).read_bytes()), "tampered cases")
    require(
        {q.name for q in folder.iterdir()}
        == {TAPE, "evidence.json", *(t[0] for t in names)},
        "file list",
    )
    meta, tables = evaluate(folder)
    require(meta == parts, "wrong authority")
    for (f, n, h), (label, rows) in zip(names, tables.items(), strict=True):
        require(
            f.split(".")[0] == label
            and n == len(rows)
            and h == sha((folder / f).read_bytes())
            and data(folder / f) == [{k: str(v) for k, v in r.items()} for r in rows],
            "different " + f,
        )
    return meta["distance"]


if __name__ == "__main__":
    a = list(map(Path, sys.argv[1:]))
    print(publish(*a) if len(a) == 2 else verify(*a))
