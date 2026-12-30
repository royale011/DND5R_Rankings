"""Read the materialized runs. Refuse partial siblings and different parent editions."""

from . import scout_armor as armor
from . import scout_carry as carry
from . import scout_cover as cover
from . import scout_layout as layout
from . import scout_options as options
from . import scout_reserve as reserve
from . import scout_runs as run
from . import scout_timing as timing
from . import scout_verify as proof
from . import town_dice
from .chain_catalog import require
from .ritual_trials import load
from .validation import digest

base = run.census
t = base.proof
book = t.base


def collect(work):
    parent = base.public()
    for tag in ("resupply", "together"):
        require(
            load(work / tag, "links") == parent["programs"][tag], "unverified parent"
        )
    run.old.edition(work / "together", work / "equal", town_dice.patch)
    probes = {
        (book.v.address(x), side): x
        for side in ("full", "ref")
        for x in load(work / "starts", side)
    }
    for label, (_, h, _, _) in parent["probes"].items():
        revised = load(work / "comparison", label.split("/")[-1])
        require(digest(revised) == h, "rest probe changed")
        for x in revised:
            probes[book.v.address(x), "ref"] = x
    qs = run.plan(work)
    meta = {"blocks": {}, "geometry": {}}
    records = []
    for tag, slot in options.GROUPS:
        root = options.folder(work, tag)
        run.bind(work, root, tag)
        run.old.edition(root, work / "offset" / tag, layout.patch)
        seat = t.place(slot)

        def batch(
            style, questions, anchor=None, *, tag=tag, slot=slot, seat=seat, root=root
        ):
            home = work / "offset" / tag if style in ("space", "offset") else root
            if style == "carry":
                home = work / "carry" / tag
                run.old.edition(root, home, carry.patch)
            if style == "reserve":
                home = work / "reserve" / tag
                run.old.edition(root, home, reserve.patch)
            if style == "armor" and questions:
                home = work / "armor" / tag
                run.old.edition(root, home, armor.patch)
            target = root if style == "standard" else work / style / tag
            codes = load(home, "links")
            free = {}
            affected = set()
            adjusted = False
            if not questions:
                return free

            def take(phase, requests):
                if not requests:
                    return
                key = phase + "-" + slot
                label = f"{style}/{tag}/{key}"
                if adjusted:
                    label = "arcs/" + label
                code = codes[key]
                rows = book.inspect(target, home, label, code, requests, meta)
                geometry(rows, meta, label, home, code)
                for x in rows:
                    addr = t.identity(x)
                    if phase == "aid":
                        require(addr not in free, "duplicate")
                        free[addr] = x
                        if anchor is not None:
                            unchanged(anchor[addr], x)
                            if adjusted:
                                cover.match_start(anchor[addr], x)
                    else:
                        y = free[addr]
                        require(
                            x.get("first") == y.get("first")
                            and x.get("survey") == y.get("survey"),
                            "first visit",
                        )
                        book.evidence.exact_join(y, x)
                    proof.verify(x, probes[book.v.address(x), seat], seat)
                    if cover.affected(x):
                        require(not adjusted, "unremoved cover")
                        affected.add(addr)
                    records.append(line(x, key, style))
                print("audited", label, len(rows), flush=True)

            take("aid", questions)
            for phase, siblings in run.faces(free.values()).items():
                take(phase, siblings)
            if affected:
                originals = free
                adjusted = True
                target = work / "arcs" / style / tag
                codes = run.old.edition(home, target, cover.patch)
                home = target
                anchor = originals
                free = {}
                take("aid", cover.matches(originals.values(), affected))
                for phase, siblings in run.faces(free.values()).items():
                    take(phase, siblings)
                return originals
            return free

        group = qs[tag, slot]
        main = batch("standard", [dict(x, recon="standard") for x in group])
        controls = {
            s: batch(s, options.inputs(main.values(), s), main) for s in options.OPTIONS
        }
        if tag == "together":
            # Compare with the same actual return after the same observation.
            res = batch(
                "reserve",
                reserve.inputs(controls["strict"].values()),
                main | controls["quiet"],
            )
            batch("carry", carry.inputs(res.values()), res)
        del controls
        batch("armor", armor.queries(main.values()), main)
        far = batch("offset", layout.select(group), main)
        batch("space", layout.adapt(far.values()), far)
    meta["primary"] = base.captive_report.primary(parent, meta["geometry"])
    return records, meta


def geometry(rows, meta, label, home, code):
    floor = book.evidence.floor(home, code)
    by = {m: {} for m in proof.grid.MODES}
    for x in rows:
        lv, s, g, arm = t.identity(x)
        k = (lv, s, arm, x["q"].get("d4", 0), x["q"].get("face", 0))
        require(k not in by[g], "duplicate physical replay")
        by[g][k] = x
    keys = sorted(set.union(*(set(a) for a in by.values())))
    meta["geometry"][label] = proof.grid.choose(
        {m: {k: b.get(k) for k in keys} for m, b in by.items()},
        lambda m, k, x: proof.field(m, floor, x),
    )


def unchanged(prev, x):
    require(
        all(prev[k] == x[k] for k in ("road", "roadFacts", "obstacles", "start"))
        and prev.get("purchase") == x.get("purchase"),
        "different approach",
    )
    s = prev.get("survey")
    now = x.get("survey")
    if not s or not now:
        require(s == now, "different arrival")
        return
    require(
        all(
            s[k] == now[k]
            for k in (
                ("members", "start", "light", "help")
                if x["q"]["recon"] == "armor"
                else ("members", "lead", "outbound", "start", "light", "help")
            )
        ),
        "hindsight",
    )
    if x["q"].get("keepWest"):
        require(
            x["contact"] == prev["contact"] and x["exit"] == prev["exit"],
            "post changed by later reserve",
        )
    if x["q"].get("keepOne"):
        require(
            s == now
            and s["meeting"] == now["meeting"]
            and all(
                x["contact"][k] == prev["contact"][k]
                for k in ("guards", "party", "dc", "at", "first")
            ),
            "changed rest or arrival",
        )
    if x["q"]["recon"] != "offset":
        require(s["report"] == now["report"], "new location")
    if x["q"]["recon"] in ("quiet", "escape"):
        require(s.get("inbound") == now.get("inbound"), "reroll")
    if x["q"]["recon"] == "escape":
        left = proof.travel.exterior(x)["contact"]
        right = proof.travel.exterior(prev)["contact"]
        require(
            all(left[k] == right[k] for k in ("party", "guards", "at", "dc", "first")),
            "changed first turn",
        )


def line(x, tag, style):
    y = book.facts(x, tag, "fresh", style, None, None)
    s = x.get("survey") or {}
    back = s.get("inbound", {})
    return {
        k: y[k]
        for k in (
            "level",
            "grid",
            "side",
            "seed",
            "method",
            "arm",
            "driver",
            "face",
            "forced",
            "second",
            "post",
            "west",
            "westClear",
            "den",
            "cargo",
            "hostage",
            "guideDead",
            "openCargo",
            "openHostage",
            "cut",
            "signedAt",
            "life",
            "stop",
            "receipt",
        )
    } | {
        **timing.measurements(x),
        "loss": t.gear_key(x),
        "lead": s.get("lead", ""),
        "light": int(s.get("light", False)),
        "care": int(s.get("help", False)),
        "members": len(s.get("members", [])),
        "notice": s.get("outbound", {}).get("total", ""),
        "back": back.get("total", ""),
        "plan": s.get("plan", ""),
        "event": s.get("outcome", "before"),
        "disengage": int(s.get("disengage", False)),
        "shared": s.get("shared", ""),
        "contactAt": proof.travel.exterior(x)["contact"]["at"]
        if x.get("contact")
        else "",
        "corrected": int(
            style not in ("reserve", "carry") and x["q"].get("arcs") == "post"
        ),
        "reverse": int(cover.affected(x)),
        "mailTie": int(armor.relevant(x)),
        "canPress": int(bool(layout.eligible(x))),
        "hdSpent": len(x.get("refDice", [])),
        "arrived": int(any(l["to"] == "h6" for l in x["legs"])),
        "firstStatus": proof.travel.v.op(proof.travel.exterior(x))["stop"]
        if x["contact"]
        else "",
        "changedWolf": int(bool(x.get("first") and proof.locate(x) is not x)),
    }
