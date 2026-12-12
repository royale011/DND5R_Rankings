"""Fresh hypothetical XPHB builds. No actor lookup, qualification, or grants."""

from .warlock_invocation_choices import (
    CATALOGUE_SHA,
    CLASS_FEATURE_SHA,
    CLASS_PATH,
    PARAMETERIZED,
    _read,
    catalogue,
    encode,
    need,
    sha,
)

EB = "Eldritch Blast|XPHB"
BLAST = ("Agonizing Blast", "Repelling Blast")
BLADE, CHAIN, TOME = ("Pact of the " + p for p in ("Blade", "Chain", "Tome"))
DEVOUR, WHISPERS = "Devouring Blade", "Whispers of the Grave"
CANTRIPS = (EB, "Mage Hand|XPHB", "Minor Illusion|XPHB", "Prestidigitation|XPHB")
FILL = (
    *BLAST,
    "Devil's Sight",
    "Eldritch Mind",
    "Mask of Many Faces",
    "Gift of the Protectors",
    "Armor of Shadows",
    "Misty Visions",
    "Fiendish Vigor",
    "Otherworldly Leap",
    "Ascendant Step",
    "One with Shadows",
)
STRATEGIES = (
    ("blade-chain", (BLADE, CHAIN, DEVOUR, "Thirsting Blade", "Eldritch Smite")),
    ("tome-whispers", (TOME, WHISPERS)),
    ("chain-tome", (CHAIN, TOME)),
)


def uid(name):
    return name + "|XPHB"


def _sources():
    data, version = _read(CLASS_PATH, "", "Warlock class file")
    need(
        version["sha256"] == "34d319fdef0b5184150b5c182038fe3ee7be89746efca4579a50e6a58fc93bb4",
        "check class, feature, and level table against the new printing",
    )

    def warlock(row):
        return row["name"] == "Warlock" and row["source"] == "XPHB"

    indices = [i for i, row in enumerate(data["class"]) if warlock(row)]
    need(len(indices) == 1, "expected one XPHB Warlock class")
    path = f"/class/{indices[0]}"
    cls, cref = _read(CLASS_PATH, path)
    need(warlock(cls), "wrong class provenance")
    links = [s.get("classFeature") if isinstance(s, dict) else s for s in cls["classFeatures"]]
    need(
        any(
            s in ("Eldritch Invocations|Warlock|XPHB|1", "Eldritch Invocations|Warlock|XPHB|1|XPHB")
            for s in links
        ),
        "class does not link the XPHB level-one acquisition feature",
    )
    rules = [
        i
        for i, r in enumerate(data["classFeature"])
        if (r["name"], r["className"], r["classSource"], r["source"], r["level"])
        == ("Eldritch Invocations", "Warlock", "XPHB", "XPHB", 1)
    ]
    need(len(rules) == 1, "ambiguous invocation acquisition feature")
    rule, rref = _read(CLASS_PATH, f"/classFeature/{rules[0]}")
    need(sha(encode(rule)) == CLASS_FEATURE_SHA, "changed invocation acquisition rule")
    table, tref = _read(CLASS_PATH, path + "/classTableGroups/0", "XPHB Warlock progression")
    labels = tuple(s.lower() for s in table["colLabels"])
    marks = ("invocation", "cantrip", "prepar", "spell slot", "slot level")
    need(
        len(labels) == len(marks) and all(m in s for m, s in zip(marks, labels)),
        "changed Warlock progression columns",
    )
    rows = table["rows"]
    need(
        type(rows) is list
        and len(rows) == 20
        and all(
            type(r) is list and len(r) == len(labels) and all(type(n) is int and n > 0 for n in r[:2])
            for r in rows
        ),
        "expected 20 rectangular progression rows with integer capacities",
    )
    caps, ctcaps = (tuple(r[i] for r in rows) for i in (0, 1))
    need(
        all(tuple(sorted(c)) == c for c in (caps, ctcaps)) and max(ctcaps) == len(CANTRIPS),
        "changed capacity progression or cantrip coverage",
    )
    spells, sref = _read("5etools-src/data/spells/spells-xphb.json", "", "XPHB spells")
    need(
        sref["sha256"] == "4f5dc87ee487a9c2efb461bfe392cb5a7f4a47757edd8a87ab58d3821728dcf7",
        "review XPHB cantrips",
    )
    need(
        {
            uid(r["name"])
            for r in spells["spell"]
            if r.get("source") == "XPHB" and r.get("level") == 0 and uid(r["name"]) in CANTRIPS
        }
        == set(CANTRIPS),
        "changed cantrip print",
    )
    membership, mref = _read("5etools-src/data/spells/sources.json", "/XPHB", "XPHB spell lists")
    need(
        mref["sha256"] == "c05fb0cf188a5e2cb7c09b1677ba66c926fb1819867e2623754a923ccfdb6aee"
        and all(
            {"name": "Warlock", "source": "XPHB"} in membership[spec.split("|")[0]]["class"]
            for spec in CANTRIPS
        ),
        "class list or membership changed",
    )
    blasts = [
        r for r in spells["spell"] if (r["name"], r["source"], r["level"]) == ("Eldritch Blast", "XPHB", 0)
    ]
    need(len(blasts) == 1, "expected one XPHB Eldritch Blast cantrip")
    return (
        caps,
        ctcaps,
        {o["uid"]: o for o in catalogue()},
        blasts[0],
        dict(
            classRef=cref,
            ruleRef=rref,
            spellRef=sref,
            membership=mref,
            tableRef=tref,
            tableSha256=sha(encode(table)),
            catalogueSha256=CATALOGUE_SHA,
        ),
    )


def _eligible(item, others, level, cantrips, opts, blast):
    if type(item) is not dict or type(item.get("invocation")) is not str:
        return False
    opt = opts.get(item["invocation"])
    if not opt or opt["choiceBinding"] != "source-initial-journal":
        return False
    row = opt["row"]
    name = row["name"]
    if name in PARAMETERIZED:
        if (
            name not in BLAST
            or set(item) != {"invocation", "cantrip"}
            or item["cantrip"] != EB
            or EB not in cantrips
        ):
            return False
        # Same damage/attack distinction as the sealed initial-journal interpreter.
        if not blast.get("spellAttack" if name == "Repelling Blast" else "damageInflict"):
            return False
    elif set(item) != {"invocation"}:
        return False
    reqs = row.get("prerequisite", [])
    if len(reqs) > 1:
        return False
    req = reqs[0] if reqs else {}
    if set(req) - {"level", "optionalfeature", "spell"} or ("spell" in req and name not in BLAST):
        return False
    q = req.get("level")
    if q and (q["class"]["name"] != "Warlock" or q["class"]["source"] != "XPHB" or level < q["level"]):
        return False
    owned = {x["invocation"].lower() for x in others}
    return item["invocation"].lower() not in owned and all(
        s.lower() in owned for s in req.get("optionalfeature", [])
    )


def _turn(turn, level):
    need(
        type(turn) is dict
        and set(turn) == {"level", "gained", "replaced"}
        and type(turn["level"]) is int
        and turn["level"] == level
        and all(type(turn[k]) is list for k in ("gained", "replaced")),
        "invalid history turn",
    )
    return turn["gained"], turn["replaced"]


def _validate(choice, sources):
    caps, ctcaps, opts, blast, _ = sources
    need(type(choice) is dict and set(choice) == {"levels", "cantripHistory"}, "unexpected journal fields")
    levels, ct = choice["levels"], choice["cantripHistory"]
    need(
        type(levels) is list and type(ct) is list and 1 <= len(levels) == len(ct) <= len(caps),
        "expected matched chronological histories",
    )
    known, cantrips, history = (), (), ()
    for level, (turn, cturn, cap, ctcap) in enumerate(zip(levels, ct, caps, ctcaps), 1):
        gains, changes = _turn(turn, level)
        cg, cr = _turn(cturn, level)
        need(
            not cr and len(cg) == ctcap - len(cantrips) and all(type(c) is str and c in CANTRIPS for c in cg),
            "invalid declared cantrip gains",
        )
        cantrips += tuple(cg)
        need(len(set(cantrips)) == ctcap, "duplicate cantrip")
        need(len(gains) == cap - len(known), "wrong invocation gain count")
        need(len(changes) <= (1 if level > 1 else 0), "at most one replacement per level-up")

        def eligible(item, others):
            return _eligible(item, others, level, cantrips, opts, blast)

        # Declared order: current cantrip gains, replacement, then ordered invocation gains.
        if changes:
            (swap,) = changes
            need(type(swap) is dict and set(swap) == {"out", "in"}, "invalid replacement")
            need(type(swap["out"]) is str, "exact outgoing invocation required")
            retained = tuple(x for x in known if x["invocation"] != swap["out"])
            need(len(retained) == len(known) - 1, "replacement must remove a known invocation")
            need(
                all(eligible(x, retained[:i] + retained[i + 1 :]) for i, x in enumerate(retained)),
                "replacement would break a retained prerequisite",
            )
            incoming = swap["in"]
            need(
                eligible(incoming, retained) and incoming["invocation"] != swap["out"],
                "invalid incoming invocation",
            )
            known = retained + (dict(incoming),)
        for item in gains:
            need(eligible(item, known), "ineligible or duplicate invocation gain")
            known += (dict(item),)
        need(len(known) == cap, "invocation capacity not filled")
        history += (dict(level=level, known=[dict(x) for x in known], cantrips=list(cantrips)),)
    return history


def validate_history(choice):
    """Replay a hypothetical input (any prefix of levels 1–20); return level endpoints."""
    return _validate(choice, _sources())


def _build(priority, sources):
    caps, ctcaps, opts, blast, _ = sources
    known, levels, ct = (), (), ()
    for level, (cap, ctcap) in enumerate(zip(caps, ctcaps), 1):
        previous = ctcaps[level - 2] if level > 1 else 0
        ct += (dict(level=level, gained=list(CANTRIPS[previous:ctcap]), replaced=[]),)
        before = len(known)
        while len(known) < cap:
            menu = (
                dict(invocation=uid(n), **({"cantrip": EB} if n in BLAST else {})) for n in (*priority, *FILL)
            )
            item = next((x for x in menu if _eligible(x, known, level, CANTRIPS[:ctcap], opts, blast)), None)
            need(item is not None, "strategy cannot fill source capacity")
            known += (item,)
        levels += (dict(level=level, gained=list(known[before:]), replaced=[]),)
    return dict(levels=list(levels), cantripHistory=list(ct))


def build_histories():
    """Return three fresh journals and validated endpoints for every Warlock level."""
    sources = _sources()
    builds = tuple(
        dict(
            strategy=name,
            choice=choice,
            history=_validate(choice, sources),
            tomeIntent=(
                dict(
                    cantrips=list(map(uid, ("Guidance", "Resistance", "Spare the Dying"))),
                    rituals=list(map(uid, ("Detect Magic", "Comprehend Languages"))),
                )
                if TOME in priority
                else None
            ),
        )
        for name, priority in STRATEGIES
        for choice in (_build(priority, sources),)
    )

    def at(build, level):
        return {x["invocation"] for x in builds[build]["history"][level - 1]["known"]}

    need(
        set(map(uid, (BLADE, CHAIN, DEVOUR))) <= at(0, 12)
        and set(map(uid, (TOME, WHISPERS))) <= at(1, 20)
        and set(map(uid, (CHAIN, TOME))) <= at(2, 20),
        "strategy objective not met",
    )
    return dict(
        phase="hypothetical-pre-briefing",
        invocationCaps=sources[0],
        cantripCaps=sources[1],
        provenance=sources[-1],
        builds=builds,
    )
