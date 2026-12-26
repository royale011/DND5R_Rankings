"""A single opening can have several tests, never several votes in the same comparison."""

from collections import Counter, defaultdict

from . import signal_audit as audit
from . import wing_report
from .field_profiles import require


def bearing(r):
    q = r.get("later") or r["escape"] or r["route"] or {}
    return bool(((q.get("picture") or {}).get("report") or {}).get("bearing"))


def point(n, m, index, j, r, selected):
    f = r["first"]
    fixed = f["initial"]["roster"][2] == "Bard"
    team = "fixed" if fixed else "mixed"
    pre = len(j) == 4
    if not pre:
        require(team == j[3], "incorrect teammate")
    alarm = f["log"]["alarm"] or {}
    return {
        "study": n,
        "grid": m,
        "index": index,
        "selected": int(selected),
        "team": team,
        "seat": j[0],
        "plan": j[1],
        "seed": r["seed"],
        "condition": j[2] if pre else j[4],
        "arm": "" if pre else j[2],
        "support": f["initial"]["requested"] or "",
        "stage": f["stop"],
        "lock": int(alarm.get("area") == "lock" and alarm.get("method") == "observed"),
        "first": int(f["stop"] == "returned"),
        "flight": int(bool(r["route"])),
        "alert": int(bool(r["escape"])),
        "bearing": int(bearing(r)),
    }


def home(a):
    return int(a["site"] == "cove" and not a["dead"] and (a["hp"] > 0 or a["stable"]))


def course(base, r):
    v = r["visit"]
    fixed = base["team"] == "fixed"
    # A missing carrier in the mixed party is an unresolved route.
    post, stats = wing_report.count("transfer", r)
    return {
        **base,
        "post": post if v else "",
        "entry": stats["contact"] if fixed else "",
        "installed": stats["installed"] if fixed else "",
        "endSafe": stats["safe"] if stats["contact"] else "",
        "endDead": stats["dead"] if stats["contact"] else "",
    }


def intervention(base, r):
    z = r["rescue"]
    require(z and z["status"] not in ("bounded", "dusk"), "incomplete relief")
    scout, helper = z["people"]
    a = z["aid"]
    mail = z["mail"]
    cue = mail["cue"] or {}
    who = {q["listener"]: q["content"] for q in cue.get("readings", ())}
    target = helper["id"]
    understood = who.get(target) == "meet"
    foes = [v for k, v in who.items() if k not in audit.STATIONS]
    outside = [v for k, v in who.items() if k.startswith("cave-")]
    actions = a["bark"]
    verbs = Counter(x["op"] for x in actions)
    boundary = {"lip": 110, "covered-lip": 110, "corner": 100}.get(base["arm"], 60)
    known = False
    retreat = False
    for event in actions:
        op = event["op"]
        if op == "sight":
            known = True
        if op == "limit":
            require(
                not known and event["from"] == boundary and not retreat,
                "invalid cut-off",
            )
            retreat = True
        if op == "step" and event["who"] == target and not known:
            require(
                event["to"] >= boundary
                and (not retreat or event["to"] > event["from"]),
                "pursuit without a sighting",
            )
    visit = r["visit"]
    renew = bool(visit and visit.get("first", visit)["prior"]["next"].get("renewal"))
    seen = next((x for x in actions if x["op"] == "sight"), {})
    fall = next((x for x in actions if x["op"] == "down"), {})
    join = next(
        (x["at"] for x in actions if x["op"] == "turn" and x["who"] == target), None
    )
    due = (
        min(mail["order"]["limit"], cue["at"] + 6)
        if understood
        else mail["order"]["limit"]
    )
    require(
        (join is not None) == bool(a["joined"]) and (join is None or join >= due),
        "ill-timed entry",
    )
    return {
        **base,
        "helper": helper["role"],
        "status": z["status"],
        "call": int(bool(cue)),
        "received": int(understood),
        "enemyHeard": int(any(x != "nothing" for x in foes)),
        "understood": int("meet" in foes),
        "B2noise": int("noise" in outside),
        "B2key": int("meet" in outside),
        "issued": cue.get("at", ""),
        "due": due,
        "depart": join if join is not None else "",
        "joined": int(a["joined"]),
        "fall": fall.get("i", ""),
        "located": int(bool(seen)),
        "seenAt": seen.get("at", ""),
        "from": seen.get("from", ""),
        "found": seen.get("found", ""),
        "jump": verbs["jump"],
        "extracted": int(
            any(x["op"] == "jump" and len(x["passengers"]) == 2 for x in actions)
        ),
        "heal": verbs["heal"],
        "medicine": verbs["medicine"],
        "carry": verbs["carry"],
        "cloak": verbs["veil"],
        "boundary": boundary,
        "turned": int(retreat),
        "renewed": int(renew),
        "slots": len(z["costs"]),
        "natural20": int(
            any(
                x["op"] == "save" and x["id"] == audit.S and x["face"] == 20
                for x in actions
            )
        ),
        "scoutSafe": home(scout),
        "helperSafe": home(helper),
        "scoutDead": int(scout["dead"]),
        "helperDead": int(helper["dead"]),
        "both": home(scout) * home(helper),
        "later": int(bool(r["later"])),
        "at": z["at"],
    }


def aggregate(rows, keys, metrics):
    bags = defaultdict(list)
    for row in rows:
        bags[tuple(row[k] for k in keys)].append(row)
    output = []
    for key, items in sorted(bags.items()):
        out = dict(
            zip(keys, key, strict=True),
            n=len(items),
            openings=len({r["seed"] for r in items}),
        )
        for k in metrics:
            has = [row[k] for row in items if row[k] != ""]
            require(len(has) in (0, len(items)), "partially observed measure")
            out[k] = sum(has) if has else ""
        output.append(out)
    return output


def responses(rows):
    fields = ["grid", "team", "condition", "seat", "plan", "seed"]
    matched = {}
    for row in rows:
        k = tuple(row[f] for f in fields)
        require((k, row["arm"]) not in matched, "duplicate response")
        matched[k, row["arm"]] = row
    for row in rows:
        k = tuple(row[f] for f in fields)
        stay = matched[k, "no-sortie"]
        missed = matched[k, "missed"]
        for ref, label in (
            (stay, "Stay"),
            (missed, "Miss"),
            (matched[k, "code"], "Code"),
        ):
            for f in ("scoutSafe", "helperSafe", "both", "installed"):
                row[f + "Vs" + label] = row[f] - ref[f] if ref[f] != "" else ""
            row["peopleVs" + label] = (
                row["scoutSafeVs" + label] + row["helperSafeVs" + label]
            )
        row["gain"] = int(row["scoutSafeVsStay"] > 0)
        row["loss"] = int(row["scoutSafeVsStay"] < 0)
    return aggregate(
        rows,
        ["grid", "team", "condition", "arm"],
        [
            "call",
            "received",
            "enemyHeard",
            "understood",
            "B2noise",
            "B2key",
            "joined",
            "located",
            "jump",
            "extracted",
            "heal",
            "medicine",
            "carry",
            "cloak",
            "turned",
            "renewed",
            "slots",
            "natural20",
            "scoutSafe",
            "helperSafe",
            "both",
            "scoutDead",
            "helperDead",
            "later",
            "bearing",
            "entry",
            "installed",
            "gain",
            "loss",
            "peopleVsStay",
            "peopleVsMiss",
            "peopleVsCode",
            "installedVsCode",
            "installedVsStay",
            "installedVsMiss",
        ],
    )


def paired(rows, crews):
    pool = {
        (r["grid"], r["condition"], r["team"], r["seed"]): r
        for r in crews
        if r["seat"] == "Ref"
    }
    for row in rows:
        m, gate, team = row["grid"], row["study"] == "gate", row["team"]
        peer = pool[m, "sight" if gate else "direct", team, row["seed"]]
        row["refFirst"] = peer["first"]
        row["gain"] = int(row["first"] > peer["first"])
        row["loss"] = int(row["first"] < peer["first"])
        row["net"] = row["gain"] - row["loss"]
    table = aggregate(
        rows,
        ["grid", "study", "team", "seat", "plan"],
        [
            "first",
            "refFirst",
            "gain",
            "loss",
            "net",
            "flight",
            "alert",
            "bearing",
            "entry",
            "installed",
        ],
    )
    require(
        len(table) == 24 and all(x["n"] == x["openings"] == 64 for x in table),
        "unpaired policy",
    )
    return table
