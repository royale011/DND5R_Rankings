"""Attribute an actual arrival separately from suppressing all the enemies."""

import json
import lzma
import sys
from collections import Counter, defaultdict
from itertools import combinations, product
from pathlib import Path

from strength.adventure.captive_report import data
from strength.adventure.chain_catalog import require
from strength.adventure.chapter_trials import save
from strength.adventure.live_pilot import ROOT, sha
from strength.adventure.margin_review import LABELS, classify
from strength.adventure.validation import encode

if __package__:
    from . import volunteer_balance as checks
    from . import volunteer_outcomes as movement
    from . import volunteer_rescue as test
else:
    import volunteer_balance as checks
    import volunteer_outcomes as movement
    import volunteer_rescue as test

PUBLIC = checks.PUBLIC.parent / "volunteer-rescue-20261225"
TAPE = "departure.jsonl.xz"


def apply_guard(report, prior, checks_by_seat, location):
    if prior[1] is None or not prior[1][0][test.base.DETAIL.index("arrived")]:
        require(location not in checks_by_seat, "garrison before reaching fort")
        return prior
    rec = checks_by_seat.pop(location)
    score = test.led.crew.METRICS.index("delivery")
    require(
        rec["known"] == prior[1][1][score] and rec["same"] == (rec["changed"] is None),
        "wrong control",
    )
    if not rec["same"]:
        require(
            rec["checks"] and rec["changed"][0][0:2] == prior[1][0][0:2],
            "lost prior game",
        )
    final = rec["changed"] or prior[1]
    require(
        rec["now"] == final[1][score]
        and (not rec["now"] or not rec["woke"] or rec["watch"]),
        "unverified waiting",
    )
    report["arrivals"] += 1
    report["exposed"] += int(bool(rec["checks"]))
    report["same"] += int(rec["same"])
    report["before"] += rec["known"]
    report["after"] += rec["now"]
    report["gain"] += int(rec["now"] > rec["known"])
    report["loss"] += int(rec["now"] < rec["known"])
    report["wait"] += int(bool(rec["watch"]))
    for evidence in rec["watch"]:
        require(
            evidence["gate"]
            and evidence["standing"]
            and evidence["observers"] > 0
            and evidence["events"]
            and evidence["watch"] is not None
            and 0 <= evidence["watch"] < evidence["remaining"],
            "insufficient shelter",
        )
        report["care"] = max(report["care"], evidence["watch"])
        report["window"] = min(
            report.get("window", evidence["remaining"]), evidence["remaining"]
        )
    return [prior[0], final]


HERE = Path(__file__).parent


def audit(raw, slot):
    status, answer = raw
    (
        safe,
        loss,
        boarded,
        team,
        dead,
        cast,
        scroll,
        cost,
        actor,
        signal,
        cleared,
        lines,
        paid,
    ) = status
    require(
        safe & loss == 0 and safe | loss <= 7 and not boarded & ~safe,
        "unaccounted militia",
    )
    log = Counter()
    replies = 0
    messages = set()
    for _, _, speaker, kind, _, people, words in lines:
        if kind in ("request", "send"):
            to = 6 if kind == "send" else people[0][0]
            require(speaker in range(4) and to not in messages, "second attempt")
            messages.add(to)
            log["asked"] += 1
        elif kind == "repeat":
            require(
                speaker in (4, 5) and people[0][0] == 6 and 6 in messages,
                "unknown relay",
            )
            log["repeat"] += 1
        elif kind == "reply":
            require(speaker in messages and words[0] in (0, 1), "unearned agreement")
            if words[0] and any(a[0] == actor - 1 for a in people):
                replies |= 1 << (speaker - 4)
    require(not boarded & ~replies, "unknown consent")
    if answer is None:
        require(
            len(paid) == 1
            and actor in range(1, 5)
            and cast + scroll == 1
            and not team & dead
            and team | dead == 15,
            "missing traveller or payment",
        )
        who, kind, before, after, held = paid[0]
        require(
            actor == who + 1
            and (cast, scroll) == (int(kind == "spell"), int(kind == "scroll"))
            and before - after == cast
            and not held
            and team | dead == 15,
            "payment",
        )
        r = Counter(
            count=1,
            first=safe.bit_count(),
            finish=0,
            saved=team.bit_count(),
            dead=dead.bit_count(),
            open=0,
            selfSafe=int(bool(team & (1 << slot))),
            friends=(team & ~(1 << slot)).bit_count(),
            all=int(team == 15),
            residual=safe.bit_count(),
            spent=cost,
            trip=1,
            passengers=boarded.bit_count(),
            transport=int(bool(boarded)),
            lostRoadLift=int(bool(boarded and not cleared)),
            viaSlot=cast,
            viaScroll=scroll,
        )
    else:
        require(
            not any((team, dead, cast, scroll, actor, boarded, cost)) and not paid,
            "unreported trip",
        )
        r = checks.panel.named("station", slot, answer)
        require(
            r["first"] == safe.bit_count() and (not r["evidence"] or cleared),
            "changed survivors",
        )
    r.update(log)
    r.update(
        signalled=int(bool(signal)),
        clear=cleared,
        allThree=int(safe == 7),
        partial=int(0 < safe < 7),
        any=int(bool(safe)),
        only=int(bool(safe and not r["finish"])),
        distinct=int(bool(safe and not cleared)),
        separate=safe.bit_count() if not cleared else 0,
        roadDead=loss.bit_count(),
        roadOpen=3 - (safe | loss).bit_count(),
    )
    return r


def verify_site(root, stream):
    seats = json.loads((checks.PUBLIC / "receipts.json").read_bytes())["deck"]
    deck = test.led.bundles(seats)
    base = movement.scenarios(root)
    totals = defaultdict(Counter)
    stayed = defaultdict(Counter)
    repaired = defaultdict(Counter)
    examples = []
    who_changed = defaultdict(Counter)
    motion = defaultdict(Counter)
    with lzma.open(root / checks.TAPE) as earlier:
        for _ in range(572):
            next(earlier)
        for num, c in enumerate(test.model.fresh()):
            seed, who, _ = c
            slot = who.index(0)
            tag, label, cases = json.loads(next(earlier))
            actual, rows, standby, review = json.loads(next(stream))
            amendments = {(m, i, rule): rec for m, i, rule, rec in review}
            require(len(amendments) == len(review), "duplicate audit")
            require(
                tag == "confirmation"
                and label == seed == actual
                and len(rows) == len(standby) == 82
                and len(cases) == 164,
                "wrong opening",
            )
            history = iter(rows)
            matched = iter(standby)
            for ix, (k, idx, _) in enumerate(test.led.assigned(c, deck)):
                for m in sorted(test.base.tr.MODES):
                    i, mode, payload = next(history)
                    require(mode == m and idx == i, "wrong hand")
                    index = ix * 4 + test.base.tr.MODES.index(mode)
                    hit, day, g, origin, *_ = cases[index]
                    require(
                        (hit, day, g) == (i, "station", mode), "wrong counterfactual"
                    )
                    former = checks.panel.named(day, slot, origin)
                    mate, key_, before = next(matched)
                    require((mate, key_) == (i, m), "different standing member")
                    before = apply_guard(
                        repaired["stand", m], before, amendments, ("stand", ix, m)
                    )
                    payload = apply_guard(
                        repaired["respond", m], payload, amendments, ("respond", ix, m)
                    )
                    prior = audit(before, slot)
                    require(
                        not prior["trip"] and not prior["asked"], "unexpected decision"
                    )
                    new = audit(payload, slot)
                    cohort = (
                        ("lift" if new["passengers"] else "leave")
                        if new["trip"]
                        else ("ask" if new["asked"] else "other")
                    )
                    old_safe = prior["first"]
                    keep = before[0][0] & payload[0][0]
                    lost = before[0][0] & ~payload[0][0]
                    first_safe = payload[0][0] & ~before[0][0]
                    lost_dead = lost & payload[0][1]
                    previous_dead = first_safe & before[0][1]
                    require(
                        old_safe == keep.bit_count() + lost.bit_count()
                        and new["first"] == keep.bit_count() + first_safe.bit_count(),
                        "duplicate person",
                    )
                    moved = Counter(
                        n=1,
                        before=old_safe,
                        after=new["first"],
                        carry=new["passengers"],
                        kept=keep.bit_count(),
                        gained=first_safe.bit_count(),
                        wasDead=previous_dead.bit_count(),
                        wasOpen=first_safe.bit_count() - previous_dead.bit_count(),
                        lost=lost.bit_count(),
                        nowDead=lost_dead.bit_count(),
                        nowOpen=lost.bit_count() - lost_dead.bit_count(),
                        beforeDelivery=prior["finish"],
                        afterDelivery=new["finish"],
                        beforeSafe=prior["saved"],
                        afterSafe=new["saved"],
                        heroNet=new["selfSafe"] - prior["selfSafe"],
                        otherNet=new["friends"] - prior["friends"],
                        observed=int(bool(new["signalled"])),
                        different=int(payload[1] != before[1]),
                    )
                    for key in ("all", "ab"[num // 286]):
                        for index in (ix, -1) if ix else (0,):
                            who_changed[key, m, index, cohort].update(moved)
                        group = totals[key, m, ix]
                        group.update(new)
                        stayed[key, m, ix].update(prior)
                        for goal in ("first", "finish", "saved", "dead", "open"):
                            d = motion[key, m, ix, goal]
                            d["archive"] += former[goal]
                            d["from"] += prior[goal]
                            d["to"] += new[goal]
                            d["rise"] += int(new[goal] > prior[goal])
                            d["fall"] += int(new[goal] < prior[goal])
                    if new["lostRoadLift"] and new["repeat"] and len(examples) < 64:
                        examples.append(
                            {
                                "seed": seed,
                                "grid": m,
                                "index": ix,
                                "role": k[0],
                                "agent": payload[0][8] - 1,
                                "patrolDead": payload[0][1],
                                "passengers": payload[0][2],
                                "safe": payload[0][0],
                                "casterSlot": new["viaSlot"],
                                "scroll": new["viaScroll"],
                            }
                        )
            require(not amendments, "unmatched correction")
        require(not earlier.read(1) and not stream.read(1), "trailing observations")
    out = []
    controls = []
    shifts = []
    history = data(movement.PUBLIC / "history.csv")
    combined = defaultdict(Counter)
    scores = []
    for batch, m in product(("a", "b", "all"), test.base.tr.MODES):
        old = base["confirmation", batch, m, "station"]
        ref = totals[batch, m, 0]
        actors = {}
        for ix in range(41):
            item = totals[batch, m, ix]
            count = 572 if batch == "all" else 286
            require(
                item["count"] == count
                and item["first"] + item["roadDead"] + item["roadOpen"] == 3 * count
                and item["saved"] + item["dead"] + item["open"] == 4 * count
                and item["trip"] == item["viaSlot"] + item["viaScroll"],
                "incomplete ending",
            )
            record = {"batch": batch, "grid": m, "index": ix, **item}
            ctrl = {"batch": batch, "grid": m, "index": ix, **stayed[batch, m, ix]}
            for field, key in (
                ("finish", "finish"),
                ("first", "first"),
                ("saved", "safe"),
                ("dead", "dead"),
                ("open", None),
            ):
                delta = motion[batch, m, ix, field]
                if key:
                    require(delta["archive"] == old[ix][key], "wrong opening result")
                a = delta["to"] - delta["from"]
                baseline = motion[batch, m, 0, field]
                b = baseline["to"] - baseline["from"]
                record[field + "Net"] = item[field] - ref[field]
                ctrl[field + "Net"] = (
                    stayed[batch, m, ix][field] - stayed[batch, m, 0][field]
                )
                if ix:
                    sign = classify((a, a), (b, b))
                    shifts.append(
                        dict(
                            batch=batch,
                            grid=m,
                            index=ix,
                            outcome=field,
                            **delta,
                            own=a,
                            ref=b,
                            net=a - b,
                            direction=sign,
                        )
                    )
                    if batch == "all":
                        combined[m, field][sign] += 1
            actors[ix] = record
            out.append(record)
            controls.append(ctrl)
        for pct in (0, 10, 25, 50, 100):

            def flips(a, b, pc, den=actors):
                return movement.mixed(den[a], "station", pc) - movement.mixed(
                    den[b], "station", pc
                )

            scores.append(
                {
                    "batch": batch,
                    "grid": m,
                    "share": pct,
                    "switch": sum(
                        flips(i, j, 0) * flips(i, j, pct) < 0
                        for i, j in combinations(range(1, 41), 2)
                    ),
                }
            )
    for k, v in sorted(combined.items()):
        history.append(
            dict(
                scope="/".join(("13/volunteer/rescue", *k)),
                n=sum(v.values()),
                **{q: v[q] for q in LABELS},
            )
        )
    names = sorted({k for item in out + controls for k in item})
    return {
        "rescue": [{k: r.get(k, 0) for k in names} for r in out],
        "standing": [{k: r.get(k, 0) for k in names} for r in controls],
        "comparison": shifts,
        "history": history,
        "garrison": [
            dict(plan=plan, grid=m, **z) for (plan, m), z in sorted(repaired.items())
        ],
        "transitions": [
            dict(batch=batch, grid=g, index=i, group=kind, **z)
            for (batch, g, i, kind), z in sorted(who_changed.items())
        ],
        "examples": examples,
        "sensitivity": scores,
    }


def metadata():
    if __package__:
        from . import volunteer_recovery as care
    else:
        import volunteer_recovery as care
    scripts = [
        care.__file__,
        care.word.__file__,
        care.clock.__file__,
        care.safety.__file__,
        care.walk.__file__,
        test.__file__,
        __file__,
        *[
            getattr(test, label).__file__
            for label in ("talk", "words", "road", "lifeline", "trip")
        ],
    ]
    return {
        "scripts": {Path(p).name: sha(Path(p).read_bytes()) for p in scripts},
        "source": sha((checks.SITE / "evidence.json").read_bytes()),
        "prior": sha((movement.PUBLIC / "evidence.json").read_bytes()),
        "rankEligible": False,
    }


def emit(src, control, check, out):
    require(
        not out.resolve().is_relative_to(ROOT.resolve()) and not out.exists(),
        "outside repo",
    )
    out.mkdir()
    meta = metadata()
    cases = test.model.fresh()
    require(
        {p.name for p in src.iterdir()}
        == {str(c[0]) + ".json" for c in cases}
        == {p.name for p in control.iterdir()}
        == {p.name for p in check.iterdir()},
        "different inventory",
    )
    with lzma.open(out / TAPE, "wb", preset=4) as stream:
        for c in cases:
            record = json.loads((src / f"{c[0]}.json").read_bytes())
            other = json.loads((control / f"{c[0]}.json").read_bytes())
            visit = json.loads((check / f"{c[0]}.json").read_bytes())
            require(other[0] == record[0] == c[0] == visit[0], "different day")
            stream.write(encode([*record, other[1], visit[1]]) + b"\n")
    with lzma.open(out / TAPE) as stream:
        tables = verify_site(checks.SITE, stream)
    meta["files"] = [save(out, k, t) for k, t in tables.items()]
    meta["tape"] = sha((out / TAPE).read_bytes())
    (out / "evidence.json").write_bytes(encode(meta) + b"\n")
    print([(n, len(s)) for n, s in tables.items()])


def verify(folder=PUBLIC):
    d = json.loads((folder / "evidence.json").read_bytes())
    marks = d.pop("files")
    require(
        d.pop("tape") == sha((folder / TAPE).read_bytes()) and d == metadata(),
        "different rescue",
    )
    with lzma.open(folder / TAPE) as stream:
        tables = verify_site(checks.SITE, stream)
    require(
        {p.name for p in folder.iterdir()}
        == {TAPE, "evidence.json", *[f[0] for f in marks]},
        "different inventory",
    )
    for (name, n, h), (k, t) in zip(marks, tables.items(), strict=True):
        require(
            name == k + ".csv"
            and len(t) == n
            and sha((folder / name).read_bytes()) == h
            and data(folder / name) == [{a: str(x) for a, x in r.items()} for r in t],
            "changed " + name,
        )
    return len(tables["rescue"])


if __name__ == "__main__":
    a = sys.argv[1:]
    if len(a) == 4:
        emit(*map(Path, a))
    else:
        print(verify(*map(Path, a)))
