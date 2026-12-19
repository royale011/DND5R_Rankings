"""Explicit historical schemas. Only full paired openings with a shared endpoint enter."""

import csv
import re
from collections import defaultdict
from fractions import Fraction as F
from pathlib import Path

from .field_profiles import require
from .margin_review import Cells, Context, mask, read

# Source, day, cohort, person index, controlled variables, endpoint(s).
# A '?' marks a named control, not another potential actor.
SPLIT = {
    "agency/cases": ("4D", "block", "seat", "layout plan", "delivered verified"),
    "reaction/cases": ("4D", "", "seat", "enemy plan", "delivered verified"),
    "inscription/cases": ("4D", "block", "seat", "layout source", "delivered verified"),
    "passage/cases": (
        "4D",
        "cohort",
        "seat",
        "arm layout care plan",
        "observed verified",
    ),
    "frontier/cases": (
        "4D",
        "block",
        "seat",
        "enemy layout order inclination",
        "actual ability",
    ),
    "timing/cases": (
        "4D",
        "cohort",
        "seat",
        "layout care waitRounds",
        "physical verified",
    ),
    "choices/cases": ("4D", "", "seat", "layout care waitRounds", "physical verified"),
    "exit/cases": ("4D", "cohort", "secondSeat", "layout care plan", "@exit"),
    "retry/workshop": (
        "4D",
        "cohort",
        "control",
        "layout plan policy",
        "observed verified",
    ),
    "burden/gate-cases": ("1E", "", "party", "cost", "taskLow:taskHigh"),
    "burden/street-cases": ("2A", "", "party", "cost", "@delivered"),
    "attempt/2D-cases": ("2D", "panel", "seat", "choice", "low:high"),
    "attempt/4A-cases": ("4A", "panel", "seat", "choice", "low:high"),
    "attempt-briefing/cases": ("2D", "panel", "ref", "order", "low:high"),
    "attempt-panels/cases": ("4A", "panel", "ref", "choice", "low:high"),
    "backup/cases": ("2D", "block", "seat", "brief order", "low:high"),
    "frontier-crown/cases": (
        "4A",
        "block",
        "seat",
        "version inclination",
        "taskLow:taskHigh",
    ),
    "frontier-follow/wizard": ("4A", "block", "seat", "option", "taskLow:taskHigh"),
    "frontier-confirm/wizard": ("4A", "block", "seat", "option", "taskLow:taskHigh"),
    "rescue-focus/cases": (
        "4A",
        "block",
        "seat",
        "preparation tieOrder AC",
        "taskLow:taskHigh",
    ),
    "corridor/cases": ("4A", "", "seat", "activation plan sprint approach", "@living"),
    "receipt/cases": ("4A", "panel", "seat", "duty", "task:taskHigh"),
}
for family in (
    "guard",
    "camp",
    "sentence",
    "repeat-guard",
    "repeat-peril",
    "repeat-reserve",
):
    SPLIT["rescue-" + family + "/cases"] = (
        "4A",
        "block",
        "seat",
        "policy",
        "taskLow:taskHigh",
    )
for family in ("guard", "sentence"):
    SPLIT["recall-" + family + "/cases"] = (
        "4A",
        "",
        "seat",
        "order option",
        "taskLow:taskHigh",
    )

MASKS = {
    "life-trial/pairs": "study order layout target",
    "life-trial/fresh-pairs": "study order layout target",
    **{
        "burden/" + n + "-pairs": "kit cost"
        for n in ("initial", "observed", "fresh", "reactions")
    },
    **{
        "signs/" + n + "-pairs": "kit cost"
        for n in ("fresh", "study", "identity", "lead")
    },
    "coord/pairs": "opening action information",
}
# endpoint, participant, control. One goal at a time; no substitute for a whole day.
EVENTS = {
    "tabletop/paired": ("split", "plan style", [("scope", "own", "reference")]),
    "recognition/pairs": (
        "batch",
        "plan route appearance",
        [("vane", "installed", "reference")],
    ),
    "lookout/paired": ("", "plan arm", [("vane", "installed", "reference")]),
    "placement/episodes": (
        "batch",
        "plan site",
        [("vane-guide", "installed", "guide"), ("vane-guard", "installed", "guard")],
    ),
    "threshold/episodes": (
        "batch",
        "plan order",
        [("vane-guide", "installed", "guide"), ("vane-guard", "installed", "guard")],
    ),
    "courier/paired": (
        "batch",
        "plan order",
        [("vane-guide", "installed", "rogue"), ("vane-guard", "installed", "cleric")],
    ),
    "wing/pairs": ("", "plan", [("vane", "install", "referenceInstall")]),
    "vigil/paired": ("phase", "arm choice", [("vane", "wizard", "substitute")]),
    "signal/paired": ("study", "plan condition", [("first", "first", "refFirst")]),
    "harbour/delivered": ("batch", "plan arm", [("vane", "corner", "reference")]),
}
# Legacy diagnostics remain explicitly identifiable rather than informing an ordinary policy.
ARCHIVE = {
    "burden/initial-pairs",
    "exit/cases",
    "tabletop/paired",
    "lookout/paired",
    "wing/pairs",
    "signal/paired",
}
KEYS = (
    set(SPLIT)
    | set(MASKS)
    | set(EVENTS)
    | {
        "shelter/contrasts",
        "pursuit/pairs",
        "outpost/pairs",
        "escape/pairs",
        "survival-pairs/cases",
        "frontier-town/cases",
        "cavern/matched",
        "contest/cases",
        "split/cases",
        "retry/openings",
        "grasp/adjacent",
        "grasp/fresh",
        "grasp/cases",
    }
)
TRANSLATE = {
    "kit": "gear",
    "care": "care",
    "source": "protocol",
    "choice": "protocol",
    "option": "protocol",
    "arm": "variant",
    "waitRounds": "waitRounds",
    "tieOrder": "seatOrder",
    "site": "protocol",
    "study": "protocol",
}


def variable(key, fields, row):
    return tuple(
        (
            (
                "action"
                if key.startswith("signs/") and key != "signs/fresh-pairs"
                else "style"
            )
            if field == "kit" and key.startswith("signs/")
            else TRANSLATE.get(field, field),
            row[field],
        )
        for field in fields.split()
    )


def context(r, day, subject, measure, panel):
    geo = r.get("grid", r.get("mode", r.get("rule", "straight")))
    return Context(
        day,
        subject,
        measure,
        geo,
        r[panel] if panel else "all",
        r.get("team", "-") if day == "2D" else "-",
    )


def side(row, field, key):
    s = row[field]
    if field in ("ref", "control"):
        require(s in ("0", "1", "True", "False"), "flag")
        return (
            "Ref"
            if s in ("1", "True")
            else "Wizard"
            if key == "attempt-briefing/cases"
            else "Cleric"
        )
    return {"reference": "Ref", "cleric": "Cleric"}.get(s, s)


def scalar(r, expr):
    if expr == "@exit":
        fields = [r[x] for x in ("disabled", "crossed", "mageStopped")]
        require(set(fields) <= {"0", "1"}, "bad goal")
        return "reconstructed", mask("".join("Y" if x == "1" else "-" for x in fields))
    if expr.startswith("@"):
        return expr[1:], read(r[expr[1:]], unit=100)
    a, *b = expr.split(":")
    return ("verified" if a in ("verified", "ability") else "actual"), read(
        r[a], r[b[0]] if b else None
    )


def paired_sides(key, rows, cells):
    day, panel, role, fields, measures = SPLIT[key]
    by_seed = defaultdict(dict)
    proofs = defaultdict(dict)
    for r in rows:
        who = side(r, role, key)
        require(who in ("Ref", "Cleric", "Wizard"), "unknown subject " + who)
        params = variable(key, fields, r)
        for field in measures.split():
            name, points = scalar(r, field)
            ctx = context(r, day, "", name, panel)
            pair = by_seed[ctx, params, int(r["seed"])]
            require(who not in pair, "duplicate side " + key + repr((ctx, params)))
            pair[who] = points
            if day == "4D":

                def bit(*cols, r=r):
                    z = next(r[i] for i in cols if i in r)
                    require(z in ("0", "1"), "bad objective")
                    return int(z)

                armed = bit("disabled", "workshop", "work", "stopped", "stop")
                through = bit("moved", "crossed")
                body = bit("mage", "mageStopped")
                if name == "verified":
                    if key == "passage/cases":
                        through = through or r["source"] in (
                            "immediate",
                            "last-attempt",
                            "next-turn",
                        )
                    else:
                        through = through or bit("access", "eligible", "proof")
                proofs[ctx, params, int(r["seed"])][who] = "".join(
                    "Y" if z else "-" for z in (armed, through, body)
                )
    for (ctx, params, seed), pair in by_seed.items():
        if key == "backup/cases" and dict(params)["order"] not in ("stay", "follow"):
            # /backup/pairs explicitly reuses 'stay' for every other plan.
            twin = by_seed[ctx, params[:-1] + (("order", "stay"),), seed]
            require(set(pair) == {"Wizard"} and "Ref" in twin, "bad stand-in")
            pair = {**pair, "Ref": twin["Ref"]}
        if key.startswith("recall-") and dict(params)["protocol"] in (
            "intervention",
            "combined",
        ):
            # The control lacks Intervention. Only the combined arm has
            # a known replacement (the wizard may still use Wish).
            require(set(pair) == {"Cleric"}, "unexpected recovery arm")
            if dict(params)["protocol"] == "intervention":
                cells.excluded["unpaired-intervention"] += 1
                continue
            pair = {
                **pair,
                "Ref": by_seed[ctx, params[:-1] + (("protocol", "wish"),), seed]["Ref"],
            }
        require(
            "Ref" in pair and len(pair) == 2, "asymmetric " + key + repr((ctx, params))
        )
        subject = next(v for v in pair if v != "Ref")
        goals = proofs.get((ctx, params, seed))
        cells.add(
            Context(**{**vars(ctx), "subject": subject}),
            params,
            seed,
            pair[subject],
            pair["Ref"],
            (goals[subject], goals["Ref"]) if goals else None,
        )


def town(rows, cells):
    groups = defaultdict(dict)
    for r in rows:
        params = variable("town", "inclination", r)
        for outcome, unit in [("residents", 1), ("relic", 100), ("message", 100)]:
            ctx = context(r, "2A", "Cleric", outcome, "block")
            pair = groups[ctx, params, int(r["seed"])]
            require(r["protection"] not in pair, "duplicate town")
            pair[r["protection"]] = read(r[outcome + "Low"], r[outcome + "High"], unit)
    for (ctx, params, seed), pair in groups.items():
        require(
            set(pair) == {"without", "reference", "party", "residents"},
            "missing protection",
        )
        for tag in ("party", "residents", "without"):
            cells.add(
                ctx, params + (("focus", tag),), seed, pair[tag], pair["reference"]
            )


def load(key, rows):
    cells = Cells()
    if key in SPLIT:
        paired_sides(key, rows, cells)
    elif key == "frontier-town/cases":
        town(rows, cells)
    elif key in MASKS:
        for r in rows:
            a, b = mask(r["goals"]), mask(r["refGoals"])
            require(
                a[0] - b[0] == 2 * F(r.get("task", r.get("taskDelta"))),
                "mismatched goal order: " + key,
            )
            panel = "panel" if key == "coord/pairs" else ""
            cells.add(
                context(r, "4D", r["class"], "actual", panel),
                variable(key, MASKS[key], r),
                int(r["seed"]),
                a,
                b,
                (r["goals"], r["refGoals"]),
            )
    elif key == "shelter/contrasts":
        from . import shelter_report
        from .margin_review import bounded
        from .outpost_entry import STARTS
        from .outpost_trials import N

        plans = {s: set(shelter_report.schedule(s)) for s in shelter_report.SERIES}
        plans["base"] = {
            k
            for who in shelter_report.group.SUBJECTS
            for _, k in shelter_report.parent.cases(who)
        }
        arms = {
            "identity": ("portrait", "reaction"),
            "group": ("proof", "actual-cast"),
            "outer": ("formation", "extraction", "sound"),
            "base": ("last-cast",),
            "strike": ("assignment", "spell-support", "target"),
            "shop": ("purchase",),
            "bow": ("range-kit",),
            "style": ("training", "purchase"),
        }
        for r in rows:
            w = r["class"]
            series, gate, route, condition = r["experiment"].split("/")
            n = int(r["panel"])
            seed = int(r["seed"])
            require(
                w != "Ref"
                and series in plans
                and r["axis"] in arms[series]
                and (w, gate, route, condition) in plans[series]
                and (
                    ("Ref", gate, route, condition) in plans[series]
                    or (
                        series == "style"
                        and ("Ref", gate, "linked", condition)
                        in plans["shop" if route == "finesse" else "strike"]
                    )
                )
                and r["grid"] in ("square", "alternating")
                and n in (1, 2)
                and STARTS[n - 1] <= seed < STARTS[n - 1] + N
                and r["choice"] in ("initial", "changed"),
                "unmatched workshop branch",
            )
            ctx = Context("4D", w, r["axis"], r["grid"], r["panel"], r["experiment"])
            options = (
                (r["axis"], "0-initial" if r["choice"] == "initial" else "1-changed"),
            )
            a, b = r["goals"], r["refGoals"]
            cells.add(ctx, options, seed, bounded(a), bounded(b), (a, b))
        for values in cells.data.values():
            require(
                len(values) == 2 and all(len(v) == N for v in values.values()),
                "partial contrast",
            )
    elif key == "pursuit/pairs":
        from . import pursuit_support, pursuit_trials
        from .margin_review import bounded

        plans = set(pursuit_trials.schedule()) | set(pursuit_support.schedule())
        for r in rows:
            name, g, m, opt = (r[z] for z in ("class", "gate", "method", "condition"))
            panel, seed = int(r["panel"]), int(r["seed"])
            require(
                name != "Ref"
                and (name, g, m, opt) in plans
                and ("Ref", g, m, opt) in plans
                and r["grid"] in ("square", "alternating")
                and panel in (1, 2)
                and r["measure"] in ("actual", "verified", "rally", "next"),
                "unpaired pursuit",
            )
            start = pursuit_trials.gate.STARTS[panel - 1]
            require(start <= seed < start + pursuit_trials.field.N, "different opening")
            ctx = Context("4D", name, r["measure"], r["grid"], r["panel"], "pursuit")
            arms = (
                ("start", "two" if g == "after" else g),
                ("timer", "breach" if g == "after" else "first"),
                ("extraction", m),
                ("pursuit", "stay" if opt == "hold" else "follow"),
                ("door", "wide" if opt == "wide" else "narrow"),
                ("opening", "rear" if opt == "last" else "first"),
                ("entrance", "east" if opt == "east" else "west"),
                ("deploy", "ethereal" if opt == "veil" else "invisible"),
                ("movement", "disengage" if opt in ("step", "reserve") else "dash"),
                ("reserve", "yes" if opt == "reserve" else "no"),
                ("sound", opt if opt in ("normal", "clash", "hush") else "watch"),
            )
            one, two = r["goals"], r["refGoals"]
            cells.add(ctx, arms, seed, bounded(one), bounded(two), (one, two))
    elif key == "outpost/pairs":
        from .margin_review import bounded
        from .outpost_entry import STARTS as doors
        from .outpost_trials import STARTS as routes
        from .outpost_trials import N

        for r in rows:
            require(
                r["measure"] in ("boundary", "rally", "local")
                and r["batch"] in ("route", "door"),
                "wrong task",
            )
            if r["plan"] == "held" and r["measure"] != "rally":
                # These are the very same outcomes as 'two'. Reusing them
                # would count the same uncertainty in two opposite directions.
                cells.excluded["unchanged-local-history"] += 1
                continue
            panel = int(r["panel"])
            seed = int(r["seed"])
            require(panel in (1, 2), "unknown group")
            start = (doors if r["batch"] == "door" else routes)[panel - 1]
            require(start <= seed < start + N, "foreign opening")
            ctx = Context(
                "4D", r["class"], r["measure"], r["grid"], r["panel"], r["batch"]
            )
            # Changing the deadline does not also change the opening.
            # An evasive defender and an allied Web are two separate choices.
            arm = r["approach"]
            require(
                arm
                in (
                    "normal",
                    "wizard",
                    "web",
                    "evasive",
                    "blind",
                    "noise",
                    "brief",
                    "narrow",
                    "name",
                ),
                "undocumented condition",
            )
            arms = (
                ("start", "two" if r["plan"] in ("after", "held") else r["plan"]),
                (
                    "timer",
                    {"held": "frozen", "after": "breach"}.get(r["plan"], "first"),
                ),
                ("opening", r["order"]),
                ("payer", "wizard" if arm == "wizard" else "warlock"),
                (
                    "guards",
                    "dodge"
                    if arm in ("web", "evasive")
                    else "withdraw"
                    if arm == "blind"
                    else "block",
                ),
                ("web", "adapt" if arm == "web" else "bow"),
                ("cover", "half" if arm == "narrow" else "none"),
                ("warning", "loud" if arm == "noise" else "quiet"),
                ("attempts", "once" if arm == "brief" else "usual"),
                ("identification", "name" if arm == "name" else "portrait"),
            )
            one, two = r["goals"], r["refGoals"]
            cells.add(ctx, arms, seed, bounded(one), bounded(two), (one, two))
    elif key == "escape/pairs":
        for r in rows:
            ctx = Context(
                "4D",
                r["class"],
                "actual",
                "straight",
                "all",
                r["opening"] + "/" + r["action"],
            )
            for mode in ("old", "new"):
                a, b = r[mode + "Goals"], r[mode + "RefGoals"]
                cells.add(
                    ctx, (("exitMode", mode),), int(r["seed"]), mask(a), mask(b), (a, b)
                )
    elif key == "survival-pairs/cases":
        for r in rows:
            if r["rightRole"] != "Ref":
                cells.excluded["not-replacement"] += 1
                continue
            cells.add(
                context(r, r["card"], r["leftRole"], "actual", "cohort"),
                variable(key, "pace plan", r),
                int(r["seed"]),
                read(r["leftTaskLo"], r["leftTaskHi"]),
                read(r["rightTaskLo"], r["rightTaskHi"]),
            )
    elif key in EVENTS:
        panel, fields, measures = EVENTS[key]
        for r in rows:
            if r.get("seat") == "Ref":
                cells.excluded["reference-diagnostic"] += 1
                continue
            for title, own, ref in measures:
                if r[ref] == "" or r[own] == "":
                    cells.excluded["missing-comparator"] += 1
                    continue
                measure = r["scope"] if title == "scope" else title
                a, b = read(r[own], unit=100), read(r[ref], unit=100)
                if key in ("tabletop/paired", "recognition/pairs", "signal/paired"):
                    require(a[0] - b[0] == 200 * F(r["net"]), "goal mismatch")
                cells.add(
                    context(r, "2D", r.get("seat", "Wizard"), measure, panel),
                    variable(key, fields, r),
                    int(r["seed"]),
                    a,
                    b,
                )
    elif key == "retry/openings":
        pair = {}
        for row in rows:
            k = tuple(
                row[u]
                for u in (
                    "grid",
                    "team",
                    "seat",
                    "plan",
                    "seed",
                    "batch",
                    "kind",
                    "mode",
                )
            )
            require(k not in pair, "duplicate retry")
            pair[k] = row
        for (grid, team, seat, plan, seed, batch, kind, mode), r in pair.items():
            if seat == "Ref":
                continue
            for who in ("owl",) if team == "fixed" else ("cleric", "rogue"):
                ref = pair[
                    grid,
                    team,
                    "Ref",
                    who,
                    seed,
                    batch,
                    "bard" if team == "fixed" else "foot",
                    mode,
                ]
                ctx = Context("2D", seat, "vane-" + who, grid, batch, team)
                cells.add(
                    ctx,
                    (("kind", kind), ("plan", plan), ("policy", mode)),
                    int(seed),
                    read(r["installed"], unit=100),
                    read(ref["installed"], unit=100),
                )
    elif key in ("grasp/adjacent", "grasp/fresh"):
        pairs = defaultdict(dict)
        for r in rows:
            arms = (
                [("east", "eastDelivered"), ("west", "westDelivered")]
                if key.endswith("adjacent")
                else [("fresh", "delivered")]
            )
            for arm, field in arms:
                pair = pairs[r["grid"], r.get("wave", "all"), int(r["seed"]), arm]
                require(r["seat"] not in pair, "duplicate position")
                pair[r["seat"]] = read(r[field], unit=100)
        for (grid, panel, seed, arm), pair in pairs.items():
            require(set(pair) == {"Wizard", "Ref", "Barbarian"}, "unpaired position")
            for who in ("Wizard", "Barbarian"):
                cells.add(
                    Context("2D", who, "vane", grid, panel, "-"),
                    (("side", arm),),
                    seed,
                    pair[who],
                    pair["Ref"],
                )
    elif key == "grasp/cases":
        # As in grasp_report, the field control selects the guard. A quiet
        # route has no matched replacement and is not silently changed.
        group = {}
        for r in rows:
            k = tuple(r[f] for f in ("grid", "phase", "seat", "rider", "plan", "seed"))
            require(k not in group, "duplicated retrieval")
            group[k] = r
        for (grid, phase, seat, rider, plan, seed), r in group.items():
            if (
                phase not in ("force", "ready", "field")
                or seat not in ("Wizard", "Barbarian")
                or plan == "quiet"
            ):
                cells.excluded["not-a-registered-pair"] += 1
                continue
            peer = group[
                grid, phase, "Ref", "guard" if phase == "field" else rider, plan, seed
            ]
            cells.add(
                Context("2D", seat, "vane", grid, phase, "-"),
                (("rider", rider), ("plan", plan)),
                int(seed),
                read(r["installed"], unit=100),
                read(peer["installed"], unit=100),
            )
    elif key == "cavern/matched":
        for r in rows:
            for name in ("corrected", "ordinary", "quiet"):
                cells.add(
                    context(r, "2D", r["seat"], "vane", "batch"),
                    variable(key, "plan", r) + (("version", name),),
                    int(r["seed"]),
                    read(r[name], unit=100),
                    read(r["reference"], unit=100),
                )
    elif key in ("contest/cases", "split/cases"):
        for r in rows:
            who = (
                r["subject"] + "+" + r["partner"]
                if key == "contest/cases"
                else "Wizard"
            )
            controls = variable(
                key,
                "formation policy shape method enemy casualties"
                if key == "contest/cases"
                else "watch policy waitSeconds",
                r,
            )
            # contest_scores.compare uses independent extrema, not rounded estimates.
            ref = read(
                F(r["dayHigh"]) - F(r["dayNetHigh"]), F(r["dayLow"]) - F(r["dayNetLow"])
            )
            cells.add(
                context(r, "2D", who, "actual", "cohort"),
                controls,
                int(r["seed"]),
                read(r["dayLow"], r["dayHigh"]),
                ref,
            )
    else:
        raise ValueError("unregistered source")
    return cells


def paths(root: Path):
    entries = {}
    for p in sorted(root.rglob("*.csv")):
        if p.parent.name.startswith("margin-"):
            continue
        name = re.sub(r"-20[0-9]{6}/", "/", p.relative_to(root).as_posix()[:-4])
        require(name not in entries, "ambiguous version of " + name)
        entries[name] = p
    return entries


def parse(key, path):
    with path.open(encoding="utf-8-sig", newline="") as f:
        data = csv.DictReader(f)
        require(
            data.fieldnames and len(set(data.fieldnames)) == len(data.fieldnames),
            "bad columns",
        )
        return load(key, data)
