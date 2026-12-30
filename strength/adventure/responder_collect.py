"""Keep original alarms paired. The three extra faces are alternatives, not new starts."""

from collections import Counter
from itertools import product
from math import ceil

from . import grid_policy as grid
from . import responder_aid as aid
from . import responder_common as base
from . import responder_exact as exact
from . import responder_finish as finish
from . import responder_physical as physical
from . import responder_reserve as reserve
from . import responder_shelter as shelter
from . import responder_verify as verify
from .chain_catalog import require
from .ritual_trials import load
from .validation import digest, verify_bundle

west = aid.west
run = west.run
prior = run.prior
OPTIONS = tuple(f"{b}-{p}" for p, b, s in exact.groups() if s == "full") + tuple(
    b + "-reserve" for b in reserve.BEHAVIORS
)
reference = prior.PUBLIC / "evidence.json"


def bind(k, root):
    codes = {}
    for name, inputs, fn in (
        ("source", k / "watch", run.programmes),
        ("passage", root / "source", west.programmes),
        ("aid", root / "passage", aid.programmes),
        ("cover", root / "aid", shelter.programmes),
        ("faces", root / "aid", exact.binding),
        ("reserve", root, reserve.binding),
        ("tail", root, finish.binding),
    ):
        folder = root / name
        codes[name] = fn(inputs, folder)
        for h in codes[name].values():
            verify_bundle(folder / "programs" / h, h)
    return codes


def geometry(rows):
    sets = {m: {} for m in grid.MODES}
    for x in rows:
        q = x["q"]
        key = q["relay"], q["posture"], q["level"], q["seed"], q["replacement"], q.get("d4", 0)
        dest = sets[q["grid"]]
        require(key not in dest, "duplicate start")
        dest[key] = x
    keys = sorted(set.union(*(set(group) for group in sets.values())))
    return grid.choose({m: {idx: y.get(idx) for idx in keys} for m, y in sets.items()}, physical.geography)


def cover_check(prev, x):
    a = x.get("withdraw")
    first = x.get("firstWest") or x["west"]
    require(
        all(prev[k] == x[k] for k in ("q", "exit", "contact", "cargo", "meeting"))
        and all(first[k] == v for k, v in prev["west"].items()),
        "changed before retreat",
    )
    if not a:
        require(not x.get("firstWest") and not x["delivered"], "unexplained departure")
        return
    idx = [t[0] for t in prev["crew"]].index(a["target"])
    require(
        not first["remainingSnake"]
        and not first.get("pending")
        and (first.get("surge") or not first["remainingGuard"])
        and first["positions"][idx] == a["patient"]
        and a["carrier"] != a["target"]
        and max(abs(u - v) for u, v in zip(a["from"], a["patient"], strict=True)) <= 1
        and a["before"][idx][0] == 0
        and a["before"][idx][4]
        and a["recovered"][idx][0] == 1
        and a["sheltered"] >= a["at"] + a["outbound"]
        and a["outbound"] == 6 + 6 * ceil(240 / a["pace"])
        and a["back"] >= a["awake"] + a["inbound"]
        and a["inbound"] == 6 * ceil(120 / a["pace"])
        and a["sheltered"] <= a["awake"] <= a["sheltered"] + 14460
        and x["west"]["at"] >= a["back"]
        and all(u[3] == v[3] for u, v in zip(a["before"], a["recovered"], strict=True)),
        "shelter or natural waking",
    )


def encode(x, side, block, stages=None):
    q = x["q"]
    w = verify.wave(x)
    caller = w["asked"] or 0
    original = w.get("rolled", caller)
    pc = x["exit"]["body"]
    arrived = [r for r in w["arrivals"] if not r.get("late")]
    sent = Counter(r["source"] for r in w["plan"])
    sender = w.get("reporter") or {}
    area = x.get("west") or {}
    flags = Counter(r["kind"] for r in area.get("log", []))
    a, b, c, d = stages or (None,) * 4
    observed = x["delivered"]
    require(not observed or x.get("parley") == "delivered", "guide not returned")
    return {
        "option": f"{q['behavior']}-{q['relay']}" if caller else "common",
        "arm": q["replacement"] if caller else "common",
        "case": q["posture"],
        "side": side,
        "grid": q["grid"],
        "source": block,
        "level": q["level"],
        "seed": q["seed"],
        "driver": q["driver"],
        "roll": original,
        "face": caller,
        "called": int(bool(caller)),
        "time": verify.op(x)["pack"]["alarm"]["at"] if caller else None,
        "due": w["join"]["at"] if caller else None,
        "h6Out": sent["h6"],
        "h7Out": sent["h7"],
        "h8Out": sent["h8"],
        "noPool": int(sent["h7"] == 3),
        "assignments": " ".join(r["id"] for r in w["plan"]),
        "arrived": " ".join(r["id"] for r in arrived),
        "total": len(arrived),
        "late": len(w["arrivals"]) - len(arrived),
        "deficit": caller - len(arrived),
        "short": int(caller > len(arrived)),
        "patrol": sent["patrol"],
        "lost": len(w["casualties"]),
        "slow": sum(t.get("condition") == "climbing" for t in w["movement"]),
        "saw": len(w["seen"]),
        "patrolSight": sum(t["id"] in verify.PATROL for t in w["seen"]),
        "patrolShots": sum(t["type"] == "attack" and t["id"] in verify.PATROL for t in verify.op(x)["log"]),
        "report": int(bool(sender.get("to"))),
        "surge": int(bool(sender.get("water"))),
        "stop": x["exit"]["stop"],
        "down": int(x["exit"]["stop"] == "down"),
        "encounterDeaths": sum(t[1] for t in pc),
        "slots": sum(sum(t[3]) for t in pc),
        "kit": x["exit"]["stock"]["kit"],
        "arrows": x["exit"]["stock"]["arrows"],
        "rejoin": int(bool(x["meeting"])),
        "bridge": int(bool(area.get("receipt"))),
        "flood": int(bool(area.get("surge"))),
        "aid": flags["aid"],
        "reached": int(bool(x["h6"])),
        "defenders": len(x["opponents"]),
        "chief": x.get("chief"),
        "outcome": x.get("parley") or x["stop"],
        "cut": x["cut"],
        "freightAt": x["cargo"],
        "cargo": int(bool(x["cargo"])),
        "delivered": int(observed),
        "guideAt": x["legs"][-1]["at"] if observed else None,
        "guideDead": int(x["guide"]["dead"]),
        "open": int(not observed and not x["guide"]["dead"]),
        "deaths": sum(t[2] for t in x["crew"]),
        "subjectDeaths": int(x["crew"][0][2]),
        "cleared": int(observed and not any(t[2] for t in x["crew"])),
        "beforePath": int(a["delivered"]) if a else None,
        "beforeAid": int((b or a)["delivered"]) if a else None,
        "careTest": int(c is not None) if a else None,
        "coverTest": int(d is not None) if a else None,
        "sheltered": int(bool(d and d["withdraw"])) if a else None,
        "withCover": int((d or x)["delivered"]) if a else None,
        "coverDeaths": sum(t[2] for t in (d or x)["crew"]) if a else None,
        "trace": digest(x),
        "stages": " ".join(digest(z) for z in (a, b, c, d) if z) if a else "",
    }


def unique(rows):
    table = {verify.address(x): x for x in rows}
    require(len(table) == len(rows), "overlapping starts")
    return table


def collect(k, z, root):
    parent = prior.public()
    programs = bind(k, root)
    adjusted = load(k / "life", "life")["rows"]
    masks = {}
    batches = {}

    def check(batch, rows):
        batches[batch] = [len(rows), digest(rows)]
        if rows:
            masks[batch] = geometry(rows)

    sources = {
        (r["case"], r["side"], (int(r["level"]), int(r["seed"]), r["grid"])): r
        for r in prior.read(prior.prior.PUBLIC / "arrival.csv.gz")
        if r["plan"] == "ordinary"
    }
    original = {}
    for c, s in product(run.CASES, run.SIDES):
        key = f"ordinary-{c}-{s}"
        previous = load(k / "watch", key)
        require(
            parent["cells"][key] == [len(previous), digest([adjusted.get(digest(x), x) for x in previous])],
            "kennel provenance",
        )
        original[c, s] = unique(previous)
    follow = {}
    for tags, starts in finish.groups(root).items():
        name = "-".join(tags)
        done = load(root / "tail", name)
        check("tail-" + name, done)
        for old, new in zip(starts, done, strict=True):
            finish.compare(old, new)
            signature = digest(old)
            require(signature not in follow, "ambiguous rescue")
            follow[signature] = new
    table = []
    paired = {}

    def add(x, s, stages=None):
        q = x["q"]
        c = q["posture"]
        addr = verify.address(x)
        held = finish.pending(x)
        previous = sum(t[2] for t in x["crew"])
        if held:
            originalTrace = digest(x)
            x = follow.pop(originalTrace)
            audit(x, s)
            if x.get("west"):
                physical.west_audit(x, x)
            require(not shelter.eligible(x), "new recovery")
        anchor = sources[c, s, addr]
        require(anchor["driver"] == q["driver"], "switched driver")
        if verify.wave(x)["asked"]:
            pair = (q["relay"], q["behavior"], c, s, addr, verify.wave(x)["asked"])
            if q["replacement"] == "local":
                require(pair not in paired, "duplicate incumbent")
                paired[pair] = x
            else:
                verify.verify_pair(paired.pop(pair), x)
        table.append(
            encode(x, s, anchor["source"], stages)
            | {
                "extended": int(held),
                "beforeSignal": originalTrace if held else "",
                "addedDeaths": sum(t[2] for t in x["crew"]) - previous,
            }
        )

    def audit(x, s):
        verify.outcomes(x)
        if verify.wave(x)["asked"]:
            verify.verify_wave(x, original[x["q"]["posture"], s][verify.address(x)])
            physical.audit_arrival(x)

    for tag, s in west.tags():
        common = tag.startswith("base-")
        if common:
            c = tag.split("-")[1]
            enrolled = base.admission(k / "watch", z / "road", c, s)
        else:
            b, p, c, _, r = tag.split("-")
            enrolled = run.select(original[c, s].values(), r, p, b)
        previous = None
        stages = []
        for folder, condition in (
            ("source", None),
            ("passage", west.affected),
            ("aid", aid.exposed),
            ("cover", shelter.eligible),
        ):
            rows = load(root / folder, tag)
            expected = enrolled if condition is None else [u["q"] for u in previous if condition(u)]
            require([x["q"] for x in rows] == expected, "changed selection " + folder + " " + tag)
            check(folder + "-" + tag, rows)
            stages.append(unique(rows))
            previous = rows
        for addr, a in stages[0].items():
            b, c1, d = (t.get(addr) for t in stages[1:])
            require(bool(verify.wave(a)["asked"]) != common, "wrong branch")
            for u in (a, b, c1, d):
                if u is None:
                    continue
                audit(u, s)
                if u is not a:
                    physical.west_audit(u, a)
            if c1:
                physical.verify_aid(b, c1)
            if d:
                cover_check(c1, d)
            add(c1 or b or a, s, (a, b, c1, d))
    for p, b, s in exact.groups():
        rows = exact.results(root / "faces", p, b, s)
        require(
            Counter(digest(x["q"]) for x in rows) == Counter(digest(q) for q in exact.queries(root, p, b, s)),
            "missing die face",
        )
        check(f"faces-{p}-{b}-{s}", rows)
        for x in rows:
            audit(x, s)
            if x.get("west"):
                physical.west_audit(x, x)
            add(x, s)
    for tag, s, key, qs in reserve.tasks(root):
        rows = load(root / "reserve", tag)
        require([x["q"] for x in rows] == qs, "reserve roster")
        check("reserve-" + tag, rows)
        for x in rows:
            audit(x, s)
            if x.get("west"):
                physical.west_audit(x, x)
            require(not shelter.eligible(x), "new shelter cohort")
            add(x, s)
    require(not follow and not paired and len(sources) == 756, "incomplete roster")
    return table, {
        "programs": programs,
        "batches": batches,
        "geometry": masks,
        "primary": prior.I.j.parent.prior.primary(parent, masks),
    }
