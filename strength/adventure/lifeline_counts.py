"""Turn real costs into paired observations. All four original PCs and three militia have permanent seats."""

from . import lifeline_choice as choice
from . import lifeline_grid as geometry
from . import lifeline_trials as trials
from . import secure_checks
from .chain_catalog import require
from .grid_policy import RangeConflict, choose, consistent
from .timely_review import REF, identity

CORE = frozenset(trials.trial.study.CANDIDATES[1:-1])
OBS = ("safe", "dead", "open", "personal", "others", "allSafe", "patrol", "patrolDead", "joined")
EXTRA = (
    "joined",
    "trip",
    "station",
    "roadClear",
    "laterHome",
    "laterScroll",
    "laterSlot",
    "cast",
    "scroll",
    "start",
    "released",
    "broken",
    "reactionLost",
    "expired",
    "ended",
    "dying",
    "saves",
    "afterDeath",
    "presentCount",
    "moves",
    "multi",
    "blocked",
    "offers",
    "backups",
    "aidAvailable",
    "damage",
    "control",
    "last",
    "handoff",
    "together",
    "capable",
    "slots",
)
ARM_PAIRS = (
    ("stand", "last"),
    ("last", "unanswered"),
    ("stand", "unanswered"),
    ("stand", "respond"),
    ("unanswered", "respond"),
    ("respond", "wait"),
    ("unanswered", "waitAlone"),
    ("respond", "ready"),
    ("ready", "prepay"),
    ("single", "respond"),
    ("noCare", "respond"),
    ("all", "respond"),
    ("unseen", "respond"),
    ("respond", "declared"),
    ("harm", "respond"),
    ("late", "respond"),
    ("respond", "early"),
)
BANK_PAIRS = (
    ("stand", "unanswered"),
    ("unanswered", "respond"),
    ("stand", "respond"),
    ("respond", "ready"),
    ("stand", "ready"),
)


def receipt(z, note, mode, style):
    require(
        z["safe"] & z["dead"] == 0
        and z["safe"] | z["dead"] <= 15
        and z["patrol"] & z["patrolDead"] == 0
        and z["patrol"] | z["patrolDead"] <= 7
        and z["joined"] <= z["station"] <= z["roadClear"]
        and z["roadClear"] + z["trip"] <= 1
        and z["joined"] + z["laterHome"] <= z["station"]
        and z["laterHome"] == z["laterScroll"] + z["laterSlot"]
        and z["start"] == z["released"] + z["broken"] + z["reactionLost"] + z["expired"] + z["ended"] <= 1
        and z["offers"] == sum(z["active" + str(i)] for i in range(1, 5))
        and z["offers"] >= z["start"],
        "inconsistent timeline",
    )
    require(
        (not z["signal"] and not z["present"] or trials.play.PLANS[style].agreement)
        and z["present"] & ~z["patrol"] == 0
        and z["trip"] == int("operator" in note),
        "unproven consent",
    )
    if z["trip"]:
        spent = z["alreadyDead"].bit_count()
        require(
            z["travellers"] + spent == 4
            and z["safe"] | z["dead"] == 15
            and z["dead"].bit_count() == z["afterDeath"] + spent
            and z["alreadyDead"] & ~z["dead"] == 0
            and z["actor"] == note["operator"] + 1
            and z["round"] == note["round"]
            and len(note["passengers"]) == z["travellers"] + z["present"].bit_count()
            and {v[0] for v in note["passengers"]}
            == {
                i
                for i in range(7)
                if (i < 4 and not z["alreadyDead"] >> i & 1) or i >= 4 and z["present"] >> (i - 4) & 1
            },
            "wrong passenger",
        )
        require(
            (z["released"] and note["walk"] is None and note["owner"] >= 4 and z["present"] == 7)
            or (not z["released"] and note["walk"] and note["owner"] == note["operator"]),
            "unpaid reaction",
        )
    if z["start"]:
        require(note["prepare"][0] <= z["round"] or not z["trip"], "ready too late")
    if z["signal"]:
        require(note["call"][0] == z["signal"], "unheard signal")
    require(
        z["scroll"] + z["cast"] == len(note.get("payments", ()))
        and sum(1 for p in note.get("payments", ()) if p[-1]) == z["start"],
        "unreceipted cast",
    )
    if style == "stand":
        # Standing never spends the scroll or slot on the road. The census
        # stores the later station cost but omits the unused early choice.
        require(
            not any(z[k] for k in ("cast", "scroll", "trip", "start", "offers", "signal")),
            "early payment while standing",
        )
    else:
        trials.play.reconcile(z, note)
    if "first" in note:
        raw = note["first"][8]
        options = tuple(choice.Exit(*x[:4], tuple(choice.Exposure(*a) for a in x[4]), x[5]) for x in raw[9])
        facts = choice.Facts(*raw[:9], options)
        require(options[0].actor == note["first"][1], "other reader")
        wanted = choice.decide(facts, trials.play.PLANS[style].style)
        if note["choice"] == "ready":
            require(wanted == "assemble" or wanted == "wait" and style == "prepay", "uncued ready")
        else:
            require(wanted == note["choice"], "hindsight")
    geometry.audit(mode, note)


def observation(z, hero):
    safe = z["safe"].bit_count()
    dead = z["dead"].bit_count()
    p = z["patrol"].bit_count()
    fallen = z["patrolDead"].bit_count()
    return {
        **{k: z[k] for k in EXTRA if k != "presentCount"},
        "n": 1,
        "safe": safe,
        "dead": dead,
        "open": 4 - safe - dead,
        "personal": z["safe"] >> hero & 1,
        "others": safe - (z["safe"] >> hero & 1),
        "allSafe": int(safe == 4),
        "patrol": p,
        "patrolDead": fallen,
        "patrolOpen": 3 - p - fallen,
        "presentCount": z["present"].bit_count(),
        "partial": int(z["present"] not in (0, 7)),
        "full": int(z["present"] == 7),
        "signal": int(bool(z["signal"])),
        "own": int(z["actor"] == hero + 1),
        "earlyMove": int(bool(z["trip"] and z["multi"])),
    }


def compare(old, z):
    a, b = old["safe"], z["safe"]
    v, w = old["patrol"], z["patrol"]
    return {
        "gain": (b & ~a).bit_count(),
        "loss": (a & ~b).bit_count(),
        "fromDead": (b & old["dead"]).bit_count(),
        "fromOpen": (b & ~(old["dead"] | a)).bit_count(),
        "guardGain": (w & ~v).bit_count(),
        "guardLoss": (v & ~w).bit_count(),
        "newAlliance": int(z["joined"] > old["joined"]),
        "lostAlliance": int(z["joined"] < old["joined"]),
        "conflict": int((b.bit_count() - a.bit_count()) * (w.bit_count() - v.bit_count()) < 0),
    }


def combine(values):
    return {key: sum(r[key] for r in values) for key in values[0]}


def emit(table, sample, counters, pairs, batches):
    require(len(batches) == 2, "separate replications")
    for (key, pol, m, b), c in sorted(counters.items()):
        if b != batches[0]:
            continue
        merged = combine([c, counters[key, pol, m, batches[1]]])
        ref = combine([counters[REF, pol, m, k] for k in batches])
        scale = 13 if key[0] == "13" else 1
        n = merged["n"]
        require(
            n == scale * 572
            and merged["safe"] + merged["dead"] + merged["open"] == 4 * n
            and merged["patrol"] + merged["patrolDead"] + merged["patrolOpen"] == 3 * n
            and merged["personal"] + merged["others"] == merged["safe"]
            and merged["gain"] == merged["fromDead"] + merged["fromOpen"],
            "wrong denominator",
        )
        net = {k + "Net": merged[k] - ref[k] * scale for k in OBS}
        fields = {"sample": sample, **identity(key), "mode": m, "plan": pol}

        def gap(k, unit, net=net, n=n):
            return round(100 * net[k + "Net"] / (unit * n), 6)

        row = {
            **fields,
            **merged,
            **net,
            "selfPP": gap("personal", 1),
            "othersPP": gap("others", 3),
            "teamPP": gap("safe", 4),
            "militiaPP": gap("patrol", 3),
            "taskPP": gap("joined", 1),
            "floor": round(25 * (net["safeNet"] - ref["open"] * scale) / n, 6),
            "ceiling": round(25 * (net["safeNet"] + merged["open"]) / n, 6),
        }
        table["roster" if sample == "whole" else "actions"].append(row)
        for other in batches:
            individual = counters[key, pol, m, other]
            require(individual["n"] == n // 2, "absent replication")
            table["batches"].append({**fields, "batch": other, **{k: individual[k] for k in OBS}})
    secure_checks.direction(
        table,
        "lifeline-" + sample,
        {key: d for key, d in counters.items() if key[0][0] != "13"},
        REF,
        pairs,
        OBS,
        batches,
    )


def record(sums, key, mode, batch, hero, plans):
    for plan, z in plans.items():
        row = observation(z, hero)
        row.update(compare(plans["stand"], z))
        sums[key, plan, mode, batch].update(row)
        if key[1] == "base" and key[0] in CORE:
            sums[("13", "mean", ""), plan, mode, batch].update(row)


class Measures:
    def __init__(self):
        self.checked = {"square": {}, "alternating": {}}

    def verify(self, k, m, plan, z, note):
        require(k not in self.checked[m], "duplicate")
        try:
            receipt(z, note, m, plan)
        except RangeConflict as x:
            self.checked[m][k] = str(x)
        else:
            self.checked[m][k] = None

    def ruling(self):
        return choose(self.checked, lambda m, k, s: consistent(s is None, s))
