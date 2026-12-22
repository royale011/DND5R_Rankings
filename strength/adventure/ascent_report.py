"""One bounded continuation, retaining both the previous retreat and each later consequence."""

import json
import sys
from collections import Counter, defaultdict
from pathlib import Path

from strength.storage import ROOT

from . import ascent_retry as check
from . import turn_report as parent
from . import turn_road_review as reason
from . import turn_tables as tables
from .chain_catalog import require
from .chapter_trials import save
from .cordon_grants import roll
from .live_pilot import sha
from .validation import digest

PUBLIC = ROOT / "docs/work-notes/ascent-20261222"
KEYS = (
    "hostage",
    "open",
    "safe",
    "dead",
    "uncertain",
    "active",
    "down",
    "gone",
    "home",
    "mouth",
    "split",
    "upper",
    "den",
    "walked",
    "other",
)
STOPS = KEYS[KEYS.index("mouth") :]
COUNTS = (
    "extra",
    "advanced",
    "slipped",
    "slow",
    "contact",
    "wounded",
    "alarm",
    "observed",
    "noAlly",
    "broughtHome",
    "diedBoth",
    "newDeath",
    "oldOnlyDeath",
    "restored",
    "extraDeath",
    "extraUnknown",
    "deathWithoutDelivery",
    "adverseStarts",
)


def pins():
    source = [
        Path(__file__),
        Path(check.__file__),
        parent.PUBLIC / "evidence.json",
        Path(__file__).with_name("cordon_grants.py"),
    ]
    return {str(t.relative_to(ROOT)): sha(t.read_bytes()) for t in source}


def status(t):
    group = reason.actors(t)
    live = reason.previous.book.day.status(t)
    require(
        len(live) == 4
        and set(live) <= set("DV?")
        and bool(t["cargo"]) == (t["objectives"][0][2] is True)
        and not t["rankEligible"],
        "unknown state",
    )
    stop = t["parley"] or t["stop"] or ""
    working = sum(a[1] > 0 for a in t["crew"])
    gone = all(a[2] for a in t["crew"])
    opened = t["objectives"][1][2] is None
    require(
        bool(t["delivered"]) == (t["objectives"][1][2] is True)
        and group["horizon"]["at"] == 72 * 3600,
        "wrong goal",
    )
    state = {
        "hostage": int(t["delivered"]),
        "open": int(opened),
        "safe": live.count("V"),
        "dead": live.count("D"),
        "uncertain": live.count("?"),
        "active": int(opened and bool(working)),
        "down": int(opened and not working and not gone),
        "gone": int(opened and gone),
    }
    position = {
        "mouth-open": "mouth",
        "split-open": "split",
        "cave-open": "upper",
        "no-response": "den",
        "returned-without-hostage": "walked",
    }.get(stop, "other")
    state.update({k: int(opened and k == position) for k in STOPS})
    state["home"] = int(opened and live == "VVVV")
    require(
        state["active"] + state["down"] + state["gone"]
        == sum(state[k] for k in STOPS)
        == int(opened),
        "lost unresolved outcome",
    )
    return dict(stop=stop, cut=t["cut"], life=live, operators=working, **state)


def branch(a, b):
    old = a["trace"]
    log = b["trace"]
    marks = [j for j, t in enumerate(log) if t["type"] == "one-more-climb"]
    if not marks:
        require(a == b, "changed without a decision")
        return None
    require(len(marks) == 1 and check.case(a), "new decision without reason")
    j = marks[0]
    m = log[j]
    require(
        a["q"] == b["q"]
        and old[:j] == log[:j]
        and m["time"] == a["retreat"]["at"]
        and [r for r in a["receipts"] if r["at"] <= m["time"]]
        == [r for r in b["receipts"] if r["at"] <= m["time"]]
        and all(
            a[k] == b[k]
            for k in (
                "survey",
                "road",
                "h6",
                "contact",
                "h6last",
                "west",
                "allocation",
            )
        ),
        "changed before choice",
    )
    require(
        [t for t in a["turnLedger"] if t["name"] != "h8"]
        == [t for t in b["turnLedger"] if t["name"] != "h8"],
        "unmatched prior fight",
    )
    actor = m["id"]
    seat = reason.SEATS.index(actor)
    require(
        m["lightLeft"] > 360
        and m["attempt"] == 3
        and m["hp"] == a["retreat"]["before"][seat][0] > 3,
        "wrong departure",
    )
    checks = [t for t in log if t["type"] == "shaft" and t["direction"] == "up"]
    require(len([t for t in checks if t["attempt"] > 3]) == 1, "multiple attempts")
    move = next(t for t in log[j + 1 :] if t["type"] == "shaft")
    seed = a["q"]["seed"]
    die = roll(seed, 20, "crag-deal", "shaft", "up", actor, 4)
    value = die + move["bonus"]
    wanted = "advance" if value >= 10 else "slow" if value >= 6 else "fall"
    damage = (
        roll(seed, 6, "crag-deal", "fall", "up", actor, 4) if wanted == "fall" else 0
    )
    require(
        (
            move["who"],
            move["attempt"],
            move["time"],
            move["die"],
            move["result"],
            move["damage"],
        )
        == (actor, 4, m["time"] + 6, die, wanted, damage),
        "unearned retry",
    )
    require(
        not move.get("paidFall")
        or any(
            t["type"] == "self-arrest"
            and t["id"] == actor
            and t["time"] == move["time"]
            for t in log[j:]
        ),
        "missing reaction",
    )
    door = next((v for v in log[j:] if v["type"] == "breach"), None)
    if wanted == "slow":
        require(b["cut"] >= m["time"] + 600, "shortcut")
    if door:
        require(
            wanted != "fall"
            and door["time"] >= m["time"] + (600 if wanted == "slow" else 6),
            "early arrival",
        )
        cues = door["cues"]
        require(
            any(v["kind"] == "fall" and v["when"] <= m["time"] for v in door["noise"]),
            "forgot sound",
        )
    reason.timeline.episodes(b)
    earlier = status(a)
    final = status(b)
    fate = Counter(zip(earlier["life"], final["life"], strict=True))
    oldOnly = fate["D", "V"] + fate["D", "?"]
    died = fate["V", "D"] + fate["?", "D"]
    require(
        died - oldOnly == final["dead"] - earlier["dead"],
        "inconsistent individual outcomes",
    )
    return {
        "actor": actor,
        "hp": m["hp"],
        "light": m["lightLeft"],
        "at": m["time"],
        "die": die,
        "bonus": move["bonus"],
        "hurt": damage,
        "extra": 1,
        "advanced": int(wanted == "advance"),
        "slipped": int(wanted == "fall"),
        "slow": int(wanted == "slow"),
        "contact": int(bool(door)),
        "wounded": int(bool(damage and not move.get("paidFall"))),
        "alarm": int(bool(door and cues["warned"])),
        "observed": int(bool(door and cues["aware"])),
        "noAlly": int(not final["operators"]),
        "broughtHome": int(final["life"] == "VVVV"),
        "diedBoth": fate["D", "D"],
        "newDeath": died,
        "oldOnlyDeath": oldOnly,
        "restored": fate["D", "V"],
        "extraDeath": final["dead"] - earlier["dead"],
        "extraUnknown": final["uncertain"] - earlier["uncertain"],
        "deathWithoutDelivery": died * (1 - final["hostage"]),
        "adverseStarts": int(bool(died)),
        "prefix": digest(log[:j]),
    }


def observe(root, arm, prior, receipts, meta):
    base, dest, codes, requests = check.setup(root, arm)
    original = {}
    for tag, block in check.delay.families(base):
        require(
            digest(block) == prior["1A"]["blocks"][arm + "/" + tag][1], "unknown source"
        )
        for x in block:
            k = reason.slotkey(x)
            receipt = digest([arm, x])
            require(receipt in receipts and k not in original, "unconfirmed turn")
            original[k] = x, receipt
    changed = {}

    def take(label, qs):
        name = arm + "/" + label
        raw = reason.previous.book.inspect(dest, dest, name, codes[label], qs, meta)
        reason.review.geometry(raw, meta, name, dest, codes[label])
        for y in raw:
            key = reason.slotkey(y)
            require(key not in changed, "duplicate replay")
            changed[key] = y
        return raw

    if requests:
        main = take(check.replay.TAG, requests)
        for phase, qs in check.replay.old.road.faces(main).items():
            if qs:
                take(phase + "-main", qs)
    active = {k[:2] for k, (a, _) in original.items() if check.case(a)}
    require(
        set(changed) == {k for k in original if k[:2] in active},
        "missing conditional sibling",
    )
    for key, (a, receipt) in original.items():
        b = changed.get(key, a)
        event = branch(a, b)
        old = status(a)
        fresh = status(b)
        if event:
            require(
                not old["hostage"]
                and old["open"]
                and old["stop"] == "returned-without-hostage"
                and "?" not in old["life"],
                "unresolved retreat",
            )
        tag = {k: 0 for k in COUNTS} | {
            k: ""
            for k in ("prefix", "actor", "hp", "light", "at", "die", "bonus", "hurt")
        }
        yield dict(
            grid=key[0],
            seed=key[1],
            face=key[2],
            arm=arm,
            receipt=receipt,
            revision=digest([arm, b]),
            **(tag | (event or {})),
            **{
                stage + "_" + k: v
                for stage, row in (("stop", old), ("go", fresh))
                for k, v in row.items()
            },
        )


def summarize(raw):
    starts = tables.reduce_group(parent.rows("1A-records"))
    index = {x["receipt"]: x for x in raw}
    require(len(index) == len(raw), "overlap")
    tag = {s: p for p in ("A", "B") for s in tables.town_tables.seeds[p]}
    cols = (*COUNTS, *(v + "_" + k for v in ("stop", "go") for k in KEYS))
    cells = defaultdict(Counter)
    for (grid, seed, arm), group in starts.items():
        if arm not in check.ARMS:
            continue
        for face, base in group.items():
            r = index[base["receipt"]]
            require(
                r["grid"] == grid
                and int(r["seed"]) == seed
                and int(r["face"]) == face
                and int(r["stop_hostage"]) == int(base["hostage"])
                and r["stop_life"] == base["life"],
                "mismatched sample",
            )
            for p in (tag[seed], "all"):
                tables.accumulate(cells[grid, arm, p], "n", tables.dose(face), r, cols)
    rows = []
    for (grid, arm, p), c in sorted(cells.items()):
        require(
            c["extra"] == c["advanced"] + c["slow"] + c["slipped"]
            and c["extraDeath"] == c["go_dead"] - c["stop_dead"]
            and c["extraUnknown"] == c["go_uncertain"] - c["stop_uncertain"],
            "new casualties",
        )
        rows.append(
            dict(grid=grid, arm=arm, part=p, n=c["n"], **tables.counts(c, cols))
        )
    return rows


def verified(folder=PUBLIC):
    prior = parent.verified()
    info = json.loads((folder / "evidence.json").read_bytes())
    require(
        info["sources"] == pins()
        and info["scoresWritten"] is info["rankEligible"] is False,
        "wrong edition",
    )
    require(
        info["geometry"].keys() == info["blocks"].keys()
        and all(
            v["primary"] == ("alternating" if v["quarantined"] else "square")
            and set(v["quarantined"]) <= {"square"}
            for v in info["geometry"].values()
        )
        and info["primary"] == parent.captive_report.primary(prior, info["geometry"]),
        "missing map",
    )
    require(
        [t[0] for t in info["tables"]] == ["records.csv.gz", "summary.csv"],
        "missing records",
    )
    for key, count, stamp in info["tables"]:
        require(
            sha((folder / key).read_bytes()) == stamp
            and len(parent.captive_report.data(folder / key)) == count > 0,
            "stale records",
        )
    return info


def emit(root, out):
    require(
        not any(p.resolve().is_relative_to(ROOT.resolve()) for p in (root, out)),
        "external only",
    )
    prior = parent.verified()
    info = {
        "geometry": {},
        "blocks": {},
        "sources": pins(),
        "scoresWritten": False,
        "rankEligible": False,
    }
    receipts = {
        x["receipt"] for x in parent.rows("1A-records") if x["arm"] in check.ARMS
    }
    data = []
    for arm in check.ARMS:
        data.extend(observe(root, arm, prior, receipts, info))
        print(arm, len(data), flush=True)
    require({x["receipt"] for x in data} == receipts, "partial enrollment")
    info["primary"] = parent.captive_report.primary(prior, info["geometry"])
    out.mkdir(exist_ok=True, parents=True)
    info["tables"] = [
        save(out, "records", data, compress=True),
        save(out, "summary", summarize(data)),
    ]
    (out / "evidence.json").write_text(
        json.dumps(info, indent=2, sort_keys=True) + "\n"
    )
    verified(out)
    print(info["primary"], sum(q[0] for q in info["blocks"].values()), flush=True)


if __name__ == "__main__":
    if len(sys.argv) == 1:
        verified()
    else:
        emit(*map(Path, sys.argv[1:]))
