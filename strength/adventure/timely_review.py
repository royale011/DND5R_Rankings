"""Evidence checks and matched counts. The same roster can share an opening."""

from collections import Counter, defaultdict
from itertools import product

from . import secure_checks, secure_day
from . import timely_trials as run
from .chain_catalog import require
from .secure_people import rate

SIZE = len(run.FIELDS)
REF = ("Ref", "replacement", "")
DIRECTIONS = ("safe", "dead", "unresolved", "together", "joined", "selfSafe", "othersSafe")
COMPARISONS = (("last", "standard"), ("standard", "first"), ("last", "first"))
PANEL = (
    ("oldMedical", "static"),
    ("static", "position"),
    ("position", "standard"),
    ("static", "standard"),
    ("both", "standard"),
    ("stay", "standard"),
    *(("standard", k) for k in ("wait", "public", "save", "nearby", "shared", "protect")),
)
CONTROL = (
    "safe",
    "dead",
    "joined",
    "slots",
    "active",
    "attempt",
    "home",
    "slot",
    "spentScroll",
    "interrupted",
    "when",
    "actor",
    "travellers",
    "pendingAtDeparture",
)
TOTAL = (
    "cases",
    "safe",
    "dead",
    "unresolved",
    "together",
    "selfSafe",
    "selfDead",
    "othersSafe",
    "othersDead",
    "active",
    "joined",
    "slots",
    "attempt",
    "home",
    "slot",
    "spentScroll",
    "interrupted",
    "travellers",
    "pendingAtDeparture",
    "decisions",
    "walkForAid",
    "failedApproach",
    "interruptedAid",
    "ownCast",
    "ownScroll",
)


def status(row):
    require(len(row) == SIZE, "short outcome")
    (
        safe,
        dead,
        met,
        _,
        active,
        tried,
        returned,
        paid,
        read,
        interrupted,
        when,
        actor,
        taken,
        dying,
        _,
        moved,
        failed,
        _,
    ) = row
    require(
        (safe | dead) <= 15
        and not safe & dead
        and met + returned <= active <= 1
        and paid + read == returned
        and returned + interrupted == tried <= active
        and int(bool(when)) == int(bool(actor)) == int(bool(taken)) == tried
        and actor <= 4
        and dying <= taken <= 4 * tried
        and failed <= moved,
        "invalid exit",
    )
    return row


def decode(blob):
    raw = bytes.fromhex(blob)
    require(len(raw) == SIZE * len(run.TRAITS), "lost plan")
    return {k: status(raw[j * SIZE : (j + 1) * SIZE]) for j, k in enumerate(run.TRAITS)}


def record(d, r, bit):
    (
        safe,
        dead,
        met,
        slots,
        active,
        tried,
        returned,
        paid,
        scroll,
        interrupted,
        _,
        actor,
        taken,
        dying,
        cues,
        walk,
        blocked,
        stopped,
    ) = r
    s = safe.bit_count()
    t = dead.bit_count()
    a = int(bool(safe & bit))
    b = int(bool(dead & bit))
    own = actor and 1 << (actor - 1) == bit
    for j, v in enumerate(
        (
            1,
            s,
            t,
            4 - s - t,
            int(s == 4),
            a,
            b,
            s - a,
            t - b,
            active,
            met,
            slots,
            tried,
            returned,
            paid,
            scroll,
            interrupted,
            taken,
            dying,
            cues,
            walk,
            blocked,
            stopped,
            int(own and paid),
            int(own and scroll),
        )
    ):
        d[j] += v


def difference(d, a, b):
    gain = (b[0] & ~a[0]).bit_count()
    loss = (a[0] & ~b[0]).bit_count()
    d[0] += gain
    d[1] += loss
    d[2] += int(b[2] > a[2])
    d[3] += int(b[2] < a[2])
    d[4] += int(b[2] < a[2] and gain > loss)
    d[5] += int(b[2] > a[2] and gain < loss)
    d[6] += int(b[2] == a[2] == 0 and gain > loss)
    d[7] += int(b[2] == a[2] == 0 and loss > gain)
    d[8] += int(a[0] != b[0])
    d[9] += int(a[1] != b[1])


def recap(r, ref):
    n = r["cases"]
    require(n == ref["cases"] and r["safe"] + r["dead"] + r["unresolved"] == 4 * n, "different denominators")
    diff = {k + "Net": r[k] - ref[k] for k in (*DIRECTIONS, "selfDead", "othersDead", "home", "slots")}
    require(diff["safeNet"] == diff["selfSafeNet"] + diff["othersSafeNet"], "seat attribution")
    return {
        **r,
        **diff,
        "selfPP": rate(diff["selfSafeNet"], n),
        "othersPP": rate(diff["othersSafeNet"], 3 * n),
        "partyPP": rate(diff["safeNet"], 4 * n),
        "allPP": rate(diff["togetherNet"], n),
        "lowerPP": rate(diff["safeNet"] - ref["unresolved"], 4 * n),
        "upperPP": rate(diff["safeNet"] + r["unresolved"], 4 * n),
    }


def identity(k):
    return dict(zip(("identity", "role", "variant"), k, strict=True))


def entrant(tag):
    return REF if tag == "Ref" else (tag, "subclass" if "/" in tag else "base", "")


class Summary:
    def __init__(self, name, comparisons):
        self.name = name
        self.items = defaultdict(lambda: [0] * len(TOTAL))
        self.cross = defaultdict(lambda: [0] * 10)
        self.comparisons = comparisons

    def collect(self, k, mode, seed, hero, results):
        batch = seed // 10000
        for policy, r in results.items():
            record(self.items[k, policy, mode, batch], r, 1 << hero)
        for x, y in self.comparisons:
            if x in results and y in results:
                difference(self.cross[k, mode, batch, x, y], results[x], results[y])

    def emit(self, tables):
        batches = sorted({a[3] for a in self.items})
        require(len(batches) == 2, "two batches")
        raw = {key: dict(zip(TOTAL, r, strict=True)) for key, r in self.items.items()}
        for (k, plan, mode, b), r in sorted(raw.items()):
            require(r["cases"] == 286, "unpaired sample")
            key = {"sample": self.name, **identity(k), "mode": mode, "plan": plan}
            tables["batches"].append({**key, "batch": b, **recap(r, raw[REF, plan, mode, b])})
            if b != batches[0]:
                continue

            def merged(target, plan=plan, mode=mode):
                return {j: sum(raw[target, plan, mode, c][j] for c in batches) for j in TOTAL}

            tables["routes"].append({**key, **recap(merged(k), merged(REF))})
        fields = (
            "added",
            "lost",
            "wonAlliance",
            "lostAlliance",
            "gainWithLostAlliance",
            "lossWithWonAlliance",
            "gainNeitherJoined",
            "lossNeitherJoined",
            "changedSafe",
            "changedDead",
        )
        for (k, m, b, x, y), d in sorted(self.cross.items()):
            require(
                d[0] - d[1] == raw[k, y, m, b]["safe"] - raw[k, x, m, b]["safe"]
                and d[2] - d[3] == raw[k, y, m, b]["joined"] - raw[k, x, m, b]["joined"],
                "overlap mismatch",
            )
            tables["overlap"].append(
                {
                    "sample": self.name,
                    **identity(k),
                    "mode": m,
                    "batch": b,
                    "prior": x,
                    "next": y,
                    **dict(zip(fields, d, strict=True)),
                }
            )
        secure_checks.direction(
            tables, "timely-" + self.name, raw, REF, self.comparisons, DIRECTIONS, batches
        )


def opening(tables, dataset, seed, seats, trio):
    tables["openings"].append(
        {
            "sample": dataset,
            "seed": seed,
            "subject": seats.index(0),
            "seats": "".join(map(str, seats)),
            "trio": "/".join(trio),
        }
    )


def census(records, controls, keys, modes, tables):
    prior = run.archive()
    check = {s: r for s, n, r in controls if n == len(keys)}
    require(len(check) == len(controls) == 6 and sorted(check) == sorted(run.base.SAMPLE), "missing control")
    total = Summary("whole", COMPARISONS)
    trace = defaultdict(bytearray)
    calls = continued = 0
    width = len(secure_day.FIELDS)
    onward = secure_day.FIELDS.index("dispatch")
    for (seed, seats, trio), (s, count, values) in zip(sorted(run.cases("whole")), records, strict=True):
        require(seed == s and 0 < count <= len(keys), "changed crew")
        opening(tables, "whole", seed, seats, trio)
        if seed in check:
            require(check.pop(s) == values, "unshared replication differs")
        calls += count * len(modes)
        b, i = divmod(seed, 10000)
        at = seats.index(0)
        for (k, m), blob in zip(product(keys, sorted(modes)), values, strict=True):
            rows = decode(blob)
            r = prior[k, m, b][i * width : (i + 1) * width]
            active = r[onward]
            continued += active
            if not active:
                require(run.previous(prior, k, m, s) == blob, "changed before station")
            for v in rows.values():
                require(v[4] == active and (r[1] & ~v[1]) == 0 and (v[0] & ~r[0]) == 0, "impossible exposure")
            trace[k, m, b].extend(bytes.fromhex(blob))
            total.collect(k, m, s, at, rows)
    require(not check, "missing result")
    for (k, m, b), data in sorted(trace.items()):
        require(len(data) == 286 * SIZE * len(run.TRAITS), "truncated opening")
        tables["seats"].append({**identity(k), "mode": m, "batch": b, "data": data.hex()})
    total.emit(tables)
    return calls, continued


def event_counts(probe):
    events = probe["events"]

    def first(test):
        return next((i for i, x in enumerate(events) if test(x)), len(events))

    def exists(test):
        return int(first(test) < len(events))

    hp = first(lambda x: x[0] == "raised")
    fresh = first(lambda x: x[0] == "patient")
    hit = first(lambda x: x[0] == "wound")
    danger = {t for offer in probe["offers"] for t in offer[4] if type(t) is str}
    enemy = first(lambda x: x[0] == "opportunity" and x[1] in danger)
    offers = {v[2] for v in probe["offers"]}
    unavailable = {x[1] for x in events if x[0] == "helper" and not x[2]}
    actual = hp < len(events)
    return Counter(
        n=1,
        local=int(probe["local"]),
        move=int(any(a[1] for a in probe["offers"])),
        byActor=int(probe["actor"] in offers),
        seenThreatTurn=int(enemy < len(events)),
        raised=int(actual),
        paidEarly=int(actual and hp < enemy < len(events)),
        beforeWound=int(actual and hp < hit < len(events)),
        woundWhileDown=exists(lambda x: x[0] == "wound" and x[3] == 0),
        woundBeforeAid=int(hit < hp),
        firstAidAfterHarm=int(hit < hp < len(events)),
        newFall=exists(lambda x: x[0] == "wound" and x[3] and not x[4]),
        raisedBeforeTurn=int(hp < fresh < len(events)),
        notReadyAfterRaise=int(hp < fresh < len(events) and not events[fresh][2]),
        nextTurnSeen=int(fresh < len(events)),
        nextReady=exists(lambda x: x[0] == "patient" and x[2]),
        saveDue=exists(lambda x: x[0] == "patient" and x[1]),
        killedOnTurn=exists(lambda x: x[0] == "after" and x[2]),
        someDisabled=int(not actual and bool(unavailable)),
        allDisabled=int(not actual and bool(offers) and offers <= unavailable),
        exit=exists(lambda x: x[0] == "exit"),
    )


def verify_probe(book):
    expected = {"both", "standard", "nearby", "public", "protect", "save"}
    require(set(book) == expected, "incomplete opportunity")
    base = book["both"]
    for rule, ob in book.items():
        require(
            all(ob[k] == base[k] for k in ("turn", "actor", "target", "hp", "feet", "local")),
            "changed observation",
        )
        require(
            ob["hp"][ob["target"]] == 0 and ob["hp"][ob["actor"]] > 0 and ob["hp"].count(0) == 1,
            "wrong casualty",
        )
        require(
            ob["go"] == (rule != "both" and run.test.leave(rule, ob["local"], ob["window"])),
            "post hoc decision",
        )
        if rule == "standard":
            require(ob["offers"] == base["offers"] and ob["window"] == base["window"], "unmatched aid")
    public = {a[2]: a for a in book["public"]["offers"]}
    require(len(public) == len(base["offers"]), "order changed plan access")
    for a in base["offers"]:
        full = public[a[2]]
        require(
            a[1:6] == full[1:6]
            and all(
                shown is not None and (seen is None or seen == shown)
                for seen, shown in zip(a[6], full[6], strict=True)
            ),
            "witness contradicted by public order",
        )


def panels(dataset, records, modes, tables, original=None):

    entries = run.study.CANDIDATES
    expected = set(product(entries, modes))
    totals = Summary(dataset, COMPARISONS + PANEL)
    old = dict(original or [])
    windows = defaultdict(Counter)
    examples = []
    for (seed, seats, trio), (s, n, rows) in zip(sorted(run.cases(dataset)), records, strict=True):
        require(
            s == seed
            and n <= len(entries)
            and {(a, m) for a, m, _, _ in rows} == expected
            and len(rows) == len(expected),
            "panel mismatch",
        )
        opening(tables, dataset, s, seats, trio)
        prior = {(a, m): q for a, m, q in old.pop(seed)} if original else None
        hero = seats.index(0)
        for a, m, values, book in rows:
            require(values.keys() == set(run.test.PLANS), "partial policies")
            results = {k: status(bytes(v)) for k, v in values.items()}
            require(bool(book) == bool(results["both"][14]), "unreported opportunity")
            if prior:
                q, _ = secure_checks.checked(prior[a, m]["medical"])
                results["oldMedical"] = status(bytes([q[k] for k in CONTROL] + [0] * (SIZE - len(CONTROL))))
            require(len({r[4] for r in results.values()}) == 1, "changed approach")
            totals.collect(entrant(a), m, s, hero, results)
            if not book:
                continue
            verify_probe(book)
            base = book["both"]
            kind = base["window"]
            group = "Ref" if a == "Ref" else "Mercy" if "/" in a else "core"
            counts = event_counts(base)
            standard = results["standard"]
            both = results["both"]
            counts.update(
                early=book["standard"]["go"],
                publicEarlier=book["public"]["go"],
                protectEarlier=book["protect"]["go"],
                saveEarlier=book["save"]["go"],
                standardExit=standard[6],
                bothExit=both[6],
                deltaSafe=standard[0].bit_count() - both[0].bit_count(),
                deltaJoined=standard[2] - both[2],
                deltaProtect=results["protect"][0].bit_count() - standard[0].bit_count(),
                deltaJoinedProtect=results["protect"][2] - standard[2],
            )
            windows[m, s // 10000, group, kind].update(counts)
            who = {"sample": dataset, "seed": s, "mode": m, "identity": a, "window": kind}
            examples.append({**who, "observe": book, "results": {k: v.hex() for k, v in results.items()}})
    require(not old, "unmatched older row")
    for (m, b, group, kind), r in sorted(windows.items()):
        require(
            r["nextReady"] <= r["nextTurnSeen"] <= r["n"] and r["raisedBeforeTurn"] <= r["raised"] <= r["n"],
            "counted twice",
        )
        tables["windows"].append(
            {"sample": dataset, "mode": m, "batch": b, "group": group, "window": kind, **r}
        )
    totals.emit(tables)
    return examples
