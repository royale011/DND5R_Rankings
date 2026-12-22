"""Matched H6 offers and fourth attempts over all previously enrolled PaBTSO starts."""

import gzip
import json
import sys
from collections import Counter, defaultdict
from fractions import Fraction as F
from pathlib import Path

from strength.storage import ROOT

from . import ascent_report as climb
from . import turn_population as run
from . import turn_road_review as day
from . import turn_tables as tables
from .chain_catalog import require
from .chapter_trials import save
from .live_pilot import sha
from .validation import digest

PUBLIC = ROOT / "docs/work-notes/turn-party-20261222"
ARMS = ("first", "wait", "more", "both")
PAIRS = (("first", "wait"), ("more", "both"), ("more", "first"), ("both", "wait"))
SEATS = ("full", "ref")
OUT = (
    "cargo",
    "hostage",
    "openHostage",
    "guideDead",
    "openCargo",
    "safe",
    "dead",
    "unknown",
    "selfSafe",
    "othersSafe",
    "selfDead",
    "othersDead",
    "score",
)
REVIEW = (
    "offer",
    "timely",
    "saved",
    "eventual",
    "attack",
    "again",
    "natural",
    "tied",
    "noTurn",
    "tries",
    "breach",
    "retryDead",
    "retryOpen",
    "retryGift",
    "retryFall",
    "retryDied",
    "retryLost",
)
SCOUT = run.scout
CODE = ("origins", "receipts", "pairs", "totals", "net", "history")


def pins():
    return {
        str(t.relative_to(ROOT)): sha(t.read_bytes())
        for t in (
            Path(__file__),
            Path(run.__file__),
            SCOUT.PUBLIC / "evidence.json",
            climb.PUBLIC / "evidence.json",
        )
    }


def values(x):
    life = x["life"]
    require(len(life) == 4 and set(life) <= set("DV?"), "wrong team")
    m = {k: int(x[k]) for k in OUT[:5]}
    require(
        not m["hostage"] or not (m["guideDead"] or m["openHostage"]),
        "uncertain delivery",
    )
    return dict(
        **m,
        safe=life.count("V"),
        dead=life.count("D"),
        unknown=life.count("?"),
        selfSafe=int(life[0] == "V"),
        othersSafe=life[1:].count("V"),
        selfDead=int(life[0] == "D"),
        othersDead=life[1:].count("D"),
        score=75 * m["cargo"] + 25 * m["hostage"],
    )


def clean(x):
    return {
        k: v for k, v in x.items() if k not in ("turnLedger", "allocation", "deferred")
    }


def check(before, original, plays, phase):
    q = before["q"]
    scheduled = run.might(before)
    require(bool(plays) == scheduled, "unreachable replay")
    events = {}
    for label, x in plays.items():
        changes = {}
        if label in ("wait", "both"):
            changes["skipWord"] = "h6"
        if label in ("more", "both"):
            changes["additional"] = True
        require(
            x["q"] == (q | changes)
            and x["road"] == before["road"]
            and x["contact"] == before["contact"]
            and x["survey"] == before["survey"]
            and day.slotkey(x) == day.slotkey(before),
            "changed approach or freight",
        )
        cutoff = next(p["at"] for p in before["marks"] if p["label"] == "den")
        require(
            [r for r in before["receipts"] if r["at"] <= cutoff]
            == [r for r in x["receipts"] if r["at"] <= cutoff],
            "changed prior handover",
        )
        signatures = [r for r in x["receipts"] if r["id"] == "hand-over"]
        require(
            len(signatures) == int(bool(x["cargo"]))
            and bool(x["cargo"]) == (x["objectives"][0][2] is True)
            and all(
                r["at"] == x["cargo"] <= 72 * 3600 and r["at"] > r["start"]
                for r in signatures
            ),
            "undocumented cargo",
        )
        events[label] = day.timeline.episodes(x)
    saved = None
    rescues = {}
    if scheduled:
        current = plays["first"]
        require(
            clean(current) == before and not current["deferred"],
            "observer changed history",
        )
        offer = run.delay.offer(current, "h6")
        require(bool(offer) == ("wait" in plays), "missing opportunity")
        if offer:
            saved = day.pair.link(
                current, plays["wait"], offer, events["first"], events["wait"]
            )
        for src, dst in (("first", "more"), ("wait", "both")):
            require(
                (src in plays and run.extra.case(plays[src])) == (dst in plays),
                "missing fourth check",
            )
            if dst in plays:
                m, n = plays[src], plays[dst]
                require(m["deferred"] == n["deferred"], "changed rescue")
                rescues[dst] = climb.branch(m, n | {"q": m["q"]})
    head = SCOUT.review.line(before, phase, "standard")
    require(
        all(
            ("" if value is None else str(value)) == original[t]
            for t, value in head.items()
        ),
        "not a confirmed baseline",
    )
    address = {
        k: head[k]
        for k in ("level", "side", "seed", "grid", "face", "forced", "loss", "receipt")
    }
    raw = dict(
        **address,
        observed=int(scheduled),
        offer=int(bool(saved)),
        actor=saved["patient"] if saved else "",
        activity=saved["action"] if saved else "",
        prefix=saved["prefix"] if saved else "",
        **{k: saved[k] if saved else 0 for k in REVIEW[1:9]},
    )
    outcomes = []
    for mode in ARMS:
        key = mode
        if key == "both" and "wait" not in plays:
            key = "more"
        if key not in plays:
            key = "wait" if key == "both" else "first"
        x = plays.get(key, before)
        attempt = rescues.get(key)
        val = (
            SCOUT.review.book.facts(x, phase, "fresh", "standard", None, None)
            if key != "first"
            else head
        )
        base = values(val)
        require(
            val["face"] == head["face"] and val["forced"] == head["forced"],
            "changed chance",
        )
        extra = {
            "tries": 0,
            "breach": 0,
            "retryDead": 0,
            "retryOpen": 0,
            "retryGift": 0,
            "retryFall": 0,
            "retryDied": 0,
            "retryLost": 0,
        }
        if attempt:
            extra.update(
                tries=1,
                breach=attempt["contact"],
                retryDead=attempt["extraDeath"],
                retryOpen=attempt["extraUnknown"],
                retryGift=base["hostage"],
                retryFall=attempt["slipped"],
                retryDied=attempt["newDeath"],
                retryLost=attempt["deathWithoutDelivery"],
            )
        outcomes.append(
            dict(
                **address,
                mode=mode,
                actual=key,
                life=val["life"],
                signed=x["cargo"] or "",
                denAt=next((v["at"] for v in x["marks"] if v["label"] == "den"), ""),
                variant=val["receipt"],
                **extra,
                **base,
            )
        )
    return raw, outcomes


def observe(source, root, info):
    previous = SCOUT.review.base.public()
    probes = {
        (SCOUT.review.book.v.address(x), side): x
        for side in SEATS
        for x in run.load(source / "starts", side)
    }
    for name, (_, h, _, _) in previous["probes"].items():
        revised = run.load(source / "comparison", name.split("/")[-1])
        require(digest(revised) == h, "altered reference")
        for x in revised:
            probes[SCOUT.review.book.v.address(x), "ref"] = x
    choices = run.selected()
    originals = []
    receipts = []
    for label, base, phase, entries in run.original(source):
        prog = (
            run.build(base, phase, root, label)
            if any(map(run.might, entries.values()))
            else None
        )
        motions = defaultdict(list)
        stamps = []
        for k, x in entries.items():
            plays = {}
            if run.might(x):
                payload = run.dest(root, prog, k)
                plays = json.loads(gzip.decompress(payload.read_bytes()))
                stamps.append(digest(plays))
                require(set(plays) <= set(ARMS), "unexpected choice")
            t, v = check(x, choices[k], plays, phase)
            originals.append(t)
            receipts.extend(v)
            for policy, y in plays.items():
                if policy != "first":
                    side = choices[k]["side"]
                    SCOUT.review.proof.verify(
                        y, probes[SCOUT.review.book.v.address(x), side], side
                    )
                motions[policy].append(y)
        for mode, rows in motions.items():
            SCOUT.review.geometry(rows, info, label + "/" + mode, root, prog.name)
        info["sources"][label] = [
            len(entries),
            len(stamps),
            digest(stamps),
            prog.name if prog else None,
        ]
        print("checked", label, len(entries), len(stamps), flush=True)
    require(
        len(originals) == len(choices) == len({x["receipt"] for x in originals}),
        "different receipts",
    )
    return originals, receipts


def summarize(origins, receipts):
    originals = {x["receipt"]: x for x in origins}
    require(
        len(originals) == len(origins) and originals.keys() == run.selected().keys(),
        "missing turn",
    )
    total = defaultdict(Counter)
    rows = defaultdict(dict)
    groups = defaultdict(dict)
    for x in receipts:
        addr = int(x["level"]), x["grid"], int(x["seed"]), x["side"], x["mode"]
        f = int(x["face"])
        family = groups[addr]
        require(f not in family and addr[-1] in ARMS, "duplicate or undeclared mode")
        family[f] = x
    prev = {
        (int(x["level"]), x["grid"], int(x["seed"])): x
        for x in SCOUT.rows("paired")
        if x["policy"] == "standard"
    }
    tags = {s: p for p in ("A", "B") for s in tables.town_tables.seeds[p]}
    cards = (*REVIEW, *OUT)
    for (level, g, seed, who, mode), fam in sorted(groups.items()):
        tables.branch_tables.domains(fam)
        local = Counter()
        for face, y in fam.items():
            w = tables.dose(face)
            orig = originals[y["receipt"]]
            require(
                all(
                    str(orig[k]) == str(y[k])
                    for k in ("level", "seed", "side", "grid", "face", "forced")
                ),
                "crossed branches",
            )
            tables.accumulate(local, "n", w, orig | y, cards)
        require(
            local["n"] == 1 and local["safe"] + local["dead"] + local["unknown"] == 4,
            "incomplete terminal state",
        )
        if mode == "first":
            baseline = prev[level, g, seed]
            for name in ("score", *SCOUT.table.DELTA):
                require(
                    local["safe" if name == "village" else name]
                    == F(baseline[who + "_" + name]),
                    "different published outcome",
                )
        rows[level, g, seed, mode][who] = local
        for panel in (tags[seed], "all"):
            total[level, g, panel, mode, who].update(local)
    require(
        len(rows) == len(prev) * len(ARMS) == 8192 and len(total) == 96,
        "incomplete levels",
    )
    pairs = []
    for (lv, g, s, mode), people in sorted(rows.items()):
        require(set(people) == set(SEATS), "lost teammate")
        a, b = people["full"], people["ref"]
        pairs.append(
            dict(
                level=lv,
                grid=g,
                seed=s,
                part=tags[s],
                mode=mode,
                net=a["score"] - b["score"],
                **{
                    seat + "_" + key: v[key]
                    for seat, v in people.items()
                    for key in (*OUT, "offer", "saved", "tries")
                },
            )
        )
    summary = []
    margins = []
    for (lv, g, p, mode, seat), q in sorted(total.items()):
        n = q["n"]
        require(n == (512 if p == "all" else 256), "wrong opening count")
        summary.append(
            dict(
                level=lv,
                grid=g,
                part=p,
                mode=mode,
                side=seat,
                n=n,
                average=q["score"] / n,
                **tables.counts(q, cards),
            )
        )
        if seat != "full":
            continue
        for now, base in PAIRS:
            if now != mode:
                continue
            us, them = [total[lv, g, p, base, k] for k in SEATS]
            ref = total[lv, g, p, mode, "ref"]
            f = q["score"] - us["score"]
            r = ref["score"] - them["score"]
            require(
                f
                == 75 * (q["cargo"] - us["cargo"]) + 25 * (q["hostage"] - us["hostage"])
                and r
                == 75 * (ref["cargo"] - them["cargo"])
                + 25 * (ref["hostage"] - them["hostage"]),
                "invalid transport score",
            )
            dx = (q["score"] - ref["score"]) / n
            dy = (us["score"] - them["score"]) / n
            require(dx - dy == (f - r) / n, "wrong contrast")
            key = now + "-" + base

            def classification(l, r):
                return tables.classify((l, l), (r, r))

            row = {
                "level": lv,
                "grid": g,
                "part": p,
                "test": key,
                "n": n,
                "fullChange": f / n,
                "refChange": r / n,
                "net": dx,
                "prior": dy,
                "change": dx - dy,
                "direction": classification(f, r),
            }
            for k in (
                "cargo",
                "openCargo",
                "hostage",
                "openHostage",
                "guideDead",
                "dead",
                "safe",
                "unknown",
                "selfSafe",
                "othersSafe",
            ):
                row[k + "Full"] = q[k] - us[k]
                row[k + "Ref"] = ref[k] - them[k]
                row[k + "Net"] = row[k + "Full"] - row[k + "Ref"]
            margins.append(row)
    history = parenthistory()
    for name in sorted({x["test"] for x in margins}):
        c = Counter(
            x["direction"] for x in margins if x["part"] != "all" and x["test"] == name
        )
        history.append(
            dict(
                scope="turns-full-1A-" + name,
                n=sum(c.values()),
                **tables.counts(c, tables.LABELS),
            )
        )
    return pairs, summary, margins, history


def parenthistory():
    return climb.parent.rows("history")


def rows(name, folder=PUBLIC):
    require(name in CODE, "unexpected table")
    return climb.parent.captive_report.data(
        folder / (name + (".csv.gz" if name in CODE[:3] else ".csv"))
    )


def verified(folder=PUBLIC):
    prev = climb.verified()
    h = json.loads((folder / "evidence.json").read_bytes())
    require(
        h["files"] == pins() and h["scoresWritten"] is h["rankEligible"] is False,
        "stale controls",
    )
    require(
        h["geometry"]
        and all(
            set(v["quarantined"]) <= {"square"}
            and v["primary"] == ("alternating" if v["quarantined"] else "square")
            for v in h["geometry"].values()
        )
        and h["primary"] == climb.parent.captive_report.primary(prev, h["geometry"]),
        "mixed maps",
    )
    require(
        len(h["tables"]) == len(CODE)
        and sum(v[0] for v in h["sources"].values()) == len(run.selected()),
        "wrong sample count",
    )
    for k, (f, n, stamp) in zip(CODE, h["tables"], strict=True):
        require(
            f == k + (".csv.gz" if k in CODE[:3] else ".csv")
            and sha((folder / f).read_bytes()) == stamp
            and len(rows(k, folder)) == n > 0,
            "missing evidence",
        )
    return h


def emit(source, root, out):
    require(
        all(
            not t.resolve().is_relative_to(ROOT.resolve()) for t in (source, root, out)
        ),
        "external verification",
    )
    SCOUT.verified()
    prior = climb.verified()
    h = {
        "files": pins(),
        "sources": {},
        "geometry": {},
        "scoresWritten": False,
        "rankEligible": False,
    }
    original, receipts = observe(source, root, h)
    h["primary"] = climb.parent.captive_report.primary(prior, h["geometry"])
    out.mkdir(parents=True, exist_ok=True)
    h["tables"] = [
        save(out, k, series, compress=k in CODE[:3])
        for k, series in zip(
            CODE, (original, receipts, *summarize(original, receipts)), strict=True
        )
    ]
    (out / "evidence.json").write_text(json.dumps(h, sort_keys=True, indent=2) + "\n")
    verified(out)
    print(h["primary"], sum(v[1] for v in h["sources"].values()), flush=True)


if __name__ == "__main__":
    if len(sys.argv) == 1:
        verified()
    else:
        emit(*map(Path, sys.argv[1:]))
