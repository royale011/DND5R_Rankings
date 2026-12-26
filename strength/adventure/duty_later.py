"""Audit new trips and keep the unobserved time before a search separate."""

from fractions import Fraction as F
from itertools import product

from . import duty_faces as faces
from . import duty_ledger as ledger
from . import duty_return as revisit
from . import grid_policy as grid
from .chain_catalog import require
from .cordon_grants import roll
from .ritual_trials import load
from .validation import digest, verify_bundle

audit = ledger.audit
proof = ledger.proof
v = ledger.v
f = ledger.f


def verify_trip(x, y):
    front = y["first"]
    require(
        all(front[k] == x[k] for k in ("meeting", "legs", "exit", "contact", "look"))
        and y["cargo"] == x["cargo"]
        and y["look"]["crew"] == list(audit.PEOPLE)
        and y["look"]["at"] >= x["meeting"]["at"] + 6000
        and y["rankEligible"] is False,
        "different start",
    )
    fresh = [e for e in y["legs"] if e["at"] > x["meeting"]["at"]][:2]
    require(
        [(r["to"], r["seconds"]) for r in fresh] == [("trail-break", 3600), ("threshold", 2400)]
        and all(
            set(audit.PEOPLE) <= set(r["roster"])
            and not any(i.startswith("road-goblin") for i in r["roster"])
            for r in fresh
        ),
        "borrowed guide or teleported party",
    )
    seen = y["recall"]
    require(
        seen["assembled"] == seen["at"] + 120
        and any(
            t["type"] == "attack" and t["id"] == "watch-chief" and t["at"] == seen["witness"]
            for t in v.op(x)["log"]
        ),
        "no reason",
    )
    end = v.op(x)["end"]
    require(
        [(t["id"], t["from"], t["hp"]) for t in seen["roster"]]
        == [(t["id"], t["point"], t["hp"]) for t in end["enemies"]],
        "replaced guard",
    )
    who = next((r["id"] for r in seen["roster"] if r["hp"] and r["id"] != "watch-chief"), None)
    plan = y["q"]["report"]
    expected = None if plan == "stay" else who or ("watch-chief" if plan == "urgent" else None)
    require(expected == seen["by"], "unstaffed message")
    if expected:
        require(
            [(e["at"] - seen["assembled"], e["from"], e["to"]) for e in seen["actions"]]
            == [
                (60, "threshold", "h7"),
                (72, "h7", "h8"),
                (78, "h8", "h8"),
                (90, "h8", "h7"),
                (150, "h7", "threshold"),
            ]
            and seen["told"] == seen["assembled"] + 78
            and seen["reason"]["observer"] == expected
            and seen["told"] < y["meeting"]["at"]
            and y["chiefState"]["warned"],
            "unpaid message",
        )
    else:
        require(not seen["actions"] and not seen.get("told"), "imaginary report")
    q = y["q"]
    for r in seen["roster"]:
        initial = [t for t in v.op(y)["log"] if t.get("id") == r["id"] and t["type"] == "attack"]
        require(not initial or r["hp"] > 0, "resurrected guard")
        if r["id"] == "watch-chief":
            require(sum(e["weapon"] == "Javelin" for e in initial) <= r["ammo"], "new javelin")
    for person in y["contact"]["party"]:
        require(
            person["faces"][0] == roll(q["seed"], 20, "post-return", "initiative", person["id"], 0),
            "reused initiative",
        )
    w = v.wave(y)
    if w["join"]:
        actual = roll(q["seed"], 4, "post-return", "H3", "investigators")
        require(w["asked"] == q.get("face", actual) and w.get("rolled", actual) == actual, "same dice")
        proof.space.audit_arrival(y)
    if y["west"]:
        proof.space.west_audit(y, y)
    if y["delivered"]:
        require(
            y["guide"]["at"] == "village"
            and "guide" in y["legs"][-1]["roster"]
            and y["legs"][-1]["at"] <= audit.END,
            "no return",
        )


def trip_geometry(mode, area, y):
    if y is None:
        return
    proof.route(mode, area, y)
    for r in y["recall"]["roster"]:
        if r["hp"]:
            p = r["path"]
            grid.consistent(
                p["end"] == r["to"] and p["start"] == r["from"] and proof.steps(mode, p) <= 600,
                "post assignment",
            )


def extra(ledger0, name, folder, codes):
    ledger0.meta["programs"][name] = codes
    for token in codes.values():
        verify_bundle(folder / "programs" / token, token)


def visits(z):
    root = z.root
    out = []
    extra(z, "second", root / "second", revisit.binding(root, root / "second"))
    extra(z, "more", root / "more", faces.binding(root, root / "more"))
    for tag, s, l, code, prior in revisit.tasks(root):
        data = load(root / "second", tag)
        for mode in ("second", "more"):
            rows = load(root / mode, tag)
            qs = (
                [dict(x["q"], report=p) for p in revisit.POLICIES for x in prior]
                if mode == "second"
                else faces.queries(data)
            )
            require([x["q"] for x in rows] == qs, "incomplete second approach")
            key = mode + "/" + tag
            z.meta["batches"][key] = [len(rows), digest(rows)]
            mapped = {m: {} for m in grid.MODES}
            for y in rows:
                q = y["q"]
                x = next(
                    u
                    for u in prior
                    if dict(u["q"], report=q["report"]) == {k: v for k, v in q.items() if k != "face"}
                )
                verify_trip(x, y)
                k = (q["posture"], q["seed"], q["edge"], q["report"], q.get("face", 0))
                require(k not in mapped[q["grid"]], "overlap")
                mapped[q["grid"]][k] = y
                note = y["recall"]
                st = audit.status(y)
                out.append(
                    {
                        "seed": q["seed"],
                        "side": s,
                        "level": l,
                        "case": q["posture"],
                        "grid": q["grid"],
                        "edge": q["edge"],
                        "plan": q["report"],
                        "face": v.wave(y)["asked"] or 0,
                        "original": int(mode == "second"),
                        "witness": note["witness"],
                        "guards": sum(r["hp"] > 0 for r in note["roster"]),
                        "who": note["by"],
                        "departure": note["assembled"],
                        "report": note.get("told"),
                        "back": x["meeting"]["at"],
                        "entry": y["look"]["at"],
                        "den": int(bool(y["h6"])),
                        "chief": int(bool(y["chief"])),
                        "alert": int(y["chiefState"]["warned"]),
                        "reason": audit.outcome(y),
                        "cargo": y["cargo"],
                        "hostage": int(y["delivered"]),
                        "life": st,
                        "village": st.count("V"),
                        "deaths": st.count("D"),
                        "all": int(st == "VVVV"),
                        "basis": digest(x),
                        "trace": digest(y),
                    }
                )
            if rows:
                union = sorted(set.union(*(set(d) for d in mapped.values())))
                z.meta["geometry"][key] = grid.choose(
                    {m: {k: tbl.get(k) for k in union} for m, tbl in mapped.items()},
                    lambda m, i, a: trip_geometry(m, z.area, a),
                )
    return out


def visit_totals(records):
    result = []
    for edge, mode, p in product(revisit.back.EDGES, (*grid.MODES, "both"), revisit.POLICIES):
        rows = [r for r in records if r["plan"] == p and r["edge"] == edge and mode in ("both", r["grid"])]

        def total(fn, rows=rows):
            return sum(F(fn(r), 4 if r["face"] else 1) for r in rows)

        groups = {r["basis"] for r in rows}
        require(
            total(lambda r: 1) == len(groups)
            and all({r["face"] for r in rows if r["basis"] == key} in ({0}, {1, 2, 3, 4}) for key in groups),
            "paired visits",
        )
        result.append(
            dict(
                edge=edge,
                grid=mode,
                plan=p,
                n=len(groups),
                alone=total(lambda r: r["guards"] == 1),
                sent=total(lambda r: bool(r["who"])),
                successSeeds=len({r["seed"] for r in rows if r["hostage"]}),
                **{
                    k: total(lambda r, k=k: r[k])
                    for k in ("den", "chief", "hostage", "village", "deaths", "all")
                },
            )
        )
    return result


def missing(z):
    out = []
    for g in f.groups():
        if g[0] != "split":
            continue
        for mode in ("aid", "faces"):
            label = ledger.visit.old.c.name(g) + "-" + mode
            evidence = load(z.home / "return", label)
            require(
                z.previous["batches"]["return-" + label] == [len(evidence), digest(evidence)],
                "unmatched driver",
            )
            for x in evidence:
                q = x["q"]
                o = v.op(x)
                end = o["end"]
                w = v.wave(x)
                hostiles = [t["point"] for t in end["enemies"] if t["hp"]] + [
                    pt for id, place, hp, pt in w["end"] if place == "threshold" and hp > 0
                ]
                wolves = [r["point"] for r in o["pack"]["end"] if r["hp"] and r["free"]]
                stable = [r for r in end["players"] if r["stable"] and not r["dead"]]

                def near(p, t, limit, q=q):
                    pt = tuple(p["point"])
                    pos = tuple(t)
                    return proof.distance(q["grid"], pt, pos) <= limit and proof.space.visible(pt, pos, True)

                exposed = sum(any(near(p, t, 60) for t in hostiles) for p in stable)
                reached = sum(any(near(p, t, 5) for t in wolves) for p in stable)
                hit = None
                if o["stop"] == "down":
                    hits = [
                        e
                        for e in o["log"]
                        if e["type"] in ("attack", "bite")
                        and e.get("before", 0) > 0
                        and e.get("after") == 0
                        and e.get("target") in audit.PEOPLE
                    ]
                    hit = hits[-1]
                    stamps = o["pack"]["turns"] + w["clock"]
                    require(
                        sum(
                            r == hit["round"] and i == hit["id"] and ts == hit["at"] for r, _, i, ts in stamps
                        )
                        == 1
                        and o["stopAt"] >= hit["at"]
                        and not any(z["hp"] for z in end["players"]),
                        "unmatched knockdown",
                    )
                at = x["rendezvous"]["reached"]
                require(at == 86400 and x["rendezvous"]["member"] == q["driver"], "appointment")
                out.append(
                    {
                        "case": g[1],
                        "side": g[2],
                        "level": g[3],
                        "grid": q["grid"],
                        "seed": q["seed"],
                        "face": w["asked"] or 0,
                        "stop": x["exit"]["stop"] or "limit",
                        "cut": x["cut"],
                        "at": at,
                        "earliest": at + 6000,
                        "driver": q["driver"],
                        "guards": len(hostiles),
                        "wolves": len(wolves),
                        "stable": len(stable),
                        "lastDrop": hit["at"] if hit else None,
                        "lastAttack": hit["type"] if hit else None,
                        "observed": o["stopAt"] - hit["at"] if hit else None,
                        "sight": exposed,
                        "adjacent": reached,
                        "latestWake": x["cut"] + 14400 if stable else None,
                        "gap": at + 6000 - x["cut"] - 14400 if stable else None,
                        "trace": digest(x),
                    }
                )
    return out
