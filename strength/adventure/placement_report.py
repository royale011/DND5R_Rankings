"""Common openings, fixed equipment and separate conditional continuations. No best-of-roll."""

import argparse
import json
from collections import Counter
from pathlib import Path

from . import grid_policy as grid
from . import placement_archive as archive
from . import placement_audit as audit
from . import placement_distance as danger
from . import placement_exit as bank
from . import placement_follow as follow
from . import placement_pace as spacing
from . import placement_relay as relay
from . import placement_revival as life
from . import placement_trials as trial
from . import placement_witness as observer
from . import recognition_report as old
from . import recognition_sources as controls
from . import threshold_report as prior
from .field_profiles import require
from .live_pilot import HERE, ROOT, sha, write
from .receipt_report import csv
from .validation import digest, encode

PUBLIC = trial.PUBLIC
BASE = (
    "first",
    "arrived",
    "checked",
    "took",
    "exitedRoom",
    "atCove",
    "installed",
    "down",
    "shapeUses",
)
EXTRA = ("paid", "early", "miss", "jump", "blockedHits", "outside", "fell")
SITES = ("center", "edge")
STEP = ("in", "out")
ARMS = ("dash", "hide")
COLUMNS = (
    *BASE,
    *EXTRA,
    "timed",
    "noticed",
    "watched",
    "sightGain",
    "sightLoss",
    "timedDown",
    "watchedDown",
    "guide",
    "guard",
    "netGuide",
    "netGuard",
    "gain",
    "loss",
)


def unpack(k):
    return {**old.describe(k[:5]), "site": k[5]}


def known():
    data = {}
    for table in ("episodes", "walkers"):
        for x in controls.receipt.read_prior(prior.PUBLIC, table):
            if x["order"] != "through":
                continue
            k = (
                prior.key(x)
                if table == "episodes"
                else (x["grid"], "mixed", "Ref", x["carrier"], int(x["seed"]))
            )
            require(k not in data, "duplicate opening")
            data[k] = x
    require(len(data) == 1536, "lost baseline")
    return data


def gate():
    data = {}
    for label in ("edge", "foot"):
        for k, _, r in prior.archive.restore(
            controls.signed(prior.PUBLIC, label), label
        ):
            if k[-1] == "edge":
                require(k[:-1] not in data, "duplicate route")
                data[k[:-1]] = audit.cause(r, label == "edge")
    return data


def fixed():
    here = tuple(old.audit.HERE)
    require(
        tuple(old.audit.PILE) == audit.STONE
        and audit.corners(here, audit.STONE)
        and audit.corners(here, audit.EDGE),
        "changed Bard angle",
    )
    before = controls.baseline()
    tally = Counter()
    for k, (_, entered, r) in before.items():
        if entered:
            v = r["visit"]
            old.audit.entry(k[0], k[2], v.get("first", v)["prior"], "compare")
            tally[k[0]] += 1
    require(sum(tally.values()) == 519, "changed fixed team")
    return tally


def site_lines():
    for x, y, z in (
        (170, 85, 5),
        (170, 85, 0),
        (165, 90, 5),
        (165, 90, 0),
        (165, 95, 5),
        (165, 95, 0),
        (160, 90, 0),
    ):
        start = (x, y, z)
        for row in prior.audit.samples():
            a, b = row["tenthsEast"], row["tenthsSouth"]
            f = audit.Fraction
            pos = (150 + f(a, 10), 110 + f(b, 10), 0)
            yield {
                "x": x,
                "y": y,
                "z": z,
                "dx10": a,
                "dy10": b,
                "rays": len(audit.corners(start, pos)),
            }


def measurement(tag, k, j, r):
    plan, paid, miss, seen = audit.grade(tag, k, j, r)
    v = prior.old.summarize(r)
    q = r["route"]
    return {
        **{c: v[c] for c in (*BASE, "end")},
        "checked": int(seen is not None),
        "choice": plan["choice"],
        "paid": paid,
        "early": int(plan["choice"] == "try"),
        "miss": miss,
        "jump": sum(e["op"] == "leap" for e in r["carrierTest"]["room"]["events"]),
        "blockedHits": 0,
        "outside": int(v["end"] == "outside-cover"),
        "fell": int(v["end"] == "down"),
        "when": r["carrierTest"]["at"],
        "point": q.get("i", ""),
        "left": plan["facts"]["remaining"],
    }


def describe_exit(k, r):
    z = r["carrierTest"]
    u = r["rescue"]
    patient = u["people"][0] if u else {}
    return {
        **unpack(k),
        "attempt": k[6],
        "open": int(r["route"]["rushed"]),
        "alarm": int(bool(r["escape"])),
        "status": u["status"] if u else "clear",
        "direct": int(z["installed"]),
        "down": int(not r["final"][0]["hp"]),
        "dead": int(patient.get("dead", False)),
        "time": z["at"],
    }


def summary(tag, r, actor):
    z = r["carrierTest"]
    return {
        tag: int(z["installed"]),
        tag + "By": actor,
        tag + "Split": int(z.get("escort", False)),
        tag + "Time": z["at"],
    }


def final_rows(known, gate, cases, decision):
    rows = []
    walkers = []
    references = {}
    for k, base in sorted(known.items()):
        if k[0] in decision["quarantined"]:
            continue
        for arm in SITES + (STEP if k[2] == audit.moon.staff.MOON else ()):
            if k in gate:
                data = cases[(*k, arm)]
            else:
                require(
                    not int(base["arrived"]) and not int(base["installed"]),
                    "missing arrival",
                )
                data = {
                    **{n: int(base.get(n, 0)) for n in BASE},
                    **dict.fromkeys(EXTRA, 0),
                    "choice": "earlier",
                    "end": base["end"],
                    "when": "",
                    "point": "",
                    "left": "",
                }
            item = {**unpack((*k, arm)), **data}
            if k[2] == "Ref":
                references[k[0], k[3], k[4], arm] = data["installed"]
                walkers.append(item)
            else:
                rows.append(item)
    for item in rows:
        m, seed, arm = item["grid"], item["seed"], item["site"]
        site = "center" if arm in STEP else arm
        k = prior.key(item)
        base = cases.get((*k, "center"), item)
        a, b = (references[m, s, seed, site] for s in ("rogue", "cleric"))
        v = item["installed"]
        item.update(
            guide=a,
            guard=b,
            netGuide=v - a,
            netGuard=v - b,
            gain=int(v > base["installed"]),
            loss=int(v < base["installed"]),
        )
    return rows, walkers


def render(fetch):
    trial.inputs.cache_clear()
    data = {}
    counts = Counter()
    sights = {}
    changed = {}
    watch = []
    windows = {}

    def mark(tag, k, r):
        key = (*k, tag)
        if observer.exposed(r):
            require(key not in sights, "duplicate observation")
            sights[key] = (
                follow.sighting(r),
                int(r["carrierTest"]["installed"]),
                int(not r["final"][0]["hp"]),
            )

    def get(tag):
        part = fetch(tag)
        require(not part.keys() & data.keys(), "duplicate archive")
        data.update(part)
        for k, j, r in archive.restore(part, tag):
            counts[tag] += 1
            if tag in observer.PARENTS:
                mark(tag, k, r)
            yield k, j, r

    baseline = known()
    points = gate()
    visible = {}
    positions = {}
    pursuers = {}

    def remember(k, r):
        positions[k] = danger.facts(r)
        option = danger.threat.opportunity(k[0], r)
        if option:
            pursuers[k] = option

    signatures = {}
    alarms = {}
    stops = {}
    fall = []
    revive = {}
    cases = {}
    errors = {
        m: {s: [] for s in trial.previous.survey.source.seeds()} for m in grid.MODES
    }

    def check(k, fn, *args):
        try:
            return fn(*args)
        except grid.RangeConflict as ex:
            errors[k[0]][k[4]].append(str(ex))

    for tag in ("air", "moon", "foot"):
        for k, j, r in get(tag):
            q = r["route"]
            key = k[:-1]
            require(
                k not in cases and audit.cause(r, tag != "foot") == points[key],
                "pre-decision mismatch",
            )
            sig = audit.signature(tag, r)
            require(signatures.setdefault(key, sig) == sig, "position influenced plan")
            cases[k] = check(k, measurement, tag, k, j, r)
            if tag == "foot":
                continue
            if k[-1] == "in":
                visible[key] = check(k, danger.observe, k[0], r)
                remember(k, r)
            if r["escape"]:
                alarms[k] = digest(q)
            elif q["outcome"] == "outside-cover":
                require(
                    q["i"] == 45
                    and r["carrierTest"]["before"][1][1:] == ["dens/45", "wizard"]
                    and q["hp"] > 0,
                    "no outbound option",
                )
                stops[k] = follow.through(r, "wing-hide", -1)
            elif q["outcome"] == "down":
                for kind in ("quiet", "spores"):
                    f = check(k, life.fate.review, k[0], r, kind == "spores")
                    if f:
                        fall.append({**unpack(k), "pressure": kind, **f})
                        if f["condition"] == "awake":
                            revive[(*k, kind)] = digest(q)
    require(
        signatures.keys()
        == points.keys()
        == {k for k, x in baseline.items() if int(x["arrived"])},
        "missing or unearned approach",
    )
    require(
        encode(sorted(stops)) == bank.STARTS.read_bytes()
        and encode(sorted(alarms)) == bank.CONTACTS.read_bytes()
        and encode(sorted(revive)) == life.STARTS.read_bytes(),
        "unmatched continuations",
    )
    for k, j, r in get("alarm"):
        require(digest(r["route"]) == alarms.pop(k), "changed before alarm")
        tag = "moon" if k[-1] in STEP else "air"
        row = check(k, measurement, tag, k, j, r)
        saved = check(k, follow.volley, k[0], j, r)
        if k[-1] == "in":
            positions[k] = danger.facts(r)
        if row is not None:
            cases[k] = {**row, "blockedHits": saved}
    wakes = []
    for k, j, r in get("revive"):
        code = check(k, follow.rise, k, r)
        require(code == revive.pop(k) or errors[k[0]][k[4]], "changed before recovery")
        check(k, follow.transfer, k[0], r)
        saved = check(k, follow.volley, k[0], j, r)
        q = r["route"]
        u = q["second"]
        wakes.append(
            {
                **unpack(k),
                "pressure": k[-1],
                "wake": u["clockAtWake"],
                "trade": int(bool(u["trade"])),
                "drop": u["previous"]["i"],
                "wildLeft": r["final"][0]["wild"],
                "again": int("again" in u),
                "end": q["outcome"],
                "blockedHits": saved,
                "installed": int(r["carrierTest"]["installed"]),
                "time": r["carrierTest"]["at"],
            }
        )
    for k, j, r in get("window"):
        require(
            k[:-1] not in windows and stops[k[:-1]] == follow.hide(r, "window"),
            "missed common retry",
        )
        audit.motion.custody(r)
        result = check(k, follow.appointment, k, r)
        if result:
            windows[k[:-1]] = {
                **unpack(k),
                **result,
                "installed": int(r["carrierTest"]["installed"]),
                "down": int(not r["final"][0]["hp"]),
                "blockedHits": check(k, follow.volley, k[0], j, r),
            }
    exits = {}
    drop = {}
    for k, j, r in get("exit"):
        require(
            k not in exits and stops[k[:-1]] == follow.hide(r, k[-1]),
            "different bank history",
        )
        audit.motion.custody(r)
        exits[k] = {
            **describe_exit(k, r),
            "blockedHits": check(k, follow.volley, k[0], j, r),
            "marginIfSafe": "",
        }
        if relay.branch(r):
            drop[k] = follow.flight(r)
    require(
        set(exits) == {(*k, t) for k in stops for t in ARMS}
        and encode(sorted(drop)) == relay.STARTS.read_bytes(),
        "missed contact",
    )
    paired = {}
    for tag in ("relay", "ready"):
        seen = set()
        for k, j, r in get(tag):
            key = k[:-1]
            require(
                key not in seen and follow.flight(r) == drop[key],
                "different rescue start",
            )
            seen.add(key)
            check(k, follow.volley, k[0], j, r)
            holder = check(k, follow.transfer, k[0], r)
            z = r["rescue"]
            trace = digest([z["people"], z["status"], z["at"], z["fire"]])
            require(
                paired.setdefault(key, trace) == trace,
                "different rescue outcome: report separately",
            )
            exits[key].update(summary(tag, r, holder))
            if tag == "ready" and r["carrierTest"]["escort"]:
                exits[key]["marginIfSafe"] = (
                    r["first"]["night"] - r["carrierTest"]["depart"] - 4 * 3600
                )
        require(seen == drop.keys(), "lost handoff")
        for key, row in exits.items():
            if key not in drop:
                row.update(
                    {
                        tag: row["direct"],
                        tag + "By": "",
                        tag + "Split": 0,
                        tag + "Time": row["time"],
                    }
                )

    require(
        encode(sorted(sights)) == observer.STARTS.read_bytes(),
        "wrong B6 sighting population",
    )
    for k, j, r in get("witness"):
        sig, priorGoal, priorDown = sights.pop(k)
        require(sig == follow.sighting(r), "changed before seeing cargo")
        if k[-1] in ("air", "moon"):
            before = cases[k[:-1]]
            if before:
                priorGoal, priorDown = before["installed"], before["down"]
        reason = check(k, follow.witness, k, r)
        saved = check(k, follow.volley, k[0], j, r)
        actor = check(k, follow.transfer, k[0], r)
        (window,) = [w for w in r["route"]["lookout"]["windows"] if w["dir"] == 1]
        eye = next((e for e in window["turns"] if e["id"] == window["observer"]), {})
        goal = int(r["carrierTest"]["installed"])
        down = int(not r["final"][0]["hp"])
        changed[k] = (goal, down)
        watch.append(
            {
                **unpack(k),
                "source": k[-1],
                "choice": k[6] if len(k) > 7 else "",
                "dc": window["dc"],
                "at": window["at"],
                "action": eye.get("at", ""),
                "feet": eye.get("feet") or "",
                "cause": reason,
                "blockedHits": saved,
                "status": (r["rescue"] or {}).get("status", "clear"),
                "recovered": actor,
                "escort": int(r["carrierTest"]["escort"]),
                "prior": priorGoal,
                "priorDown": priorDown,
                "installed": goal,
                "down": down,
                "time": r["carrierTest"]["at"],
            }
        )
    require(not sights, "partial observation set")

    for k, j, r in get("pace"):
        require(
            k not in positions
            and k[:-1] in visible
            and audit.cause(r, True) == points[k[:-1]],
            "different return",
        )
        check(k, danger.verify, k, j, r, visible[k[:-1]])
        check(k, follow.volley, k[0], j, r)
        remember(k, r)
    require(
        len(positions) == len(visible) * 2
        and danger.threat.choices(pursuers) == spacing.STARTS.read_bytes(),
        "wrong close approaches",
    )
    hot = {}
    for k, j, r in get("close"):
        require(
            k in pursuers
            and k not in hot
            and audit.cause(r, True) == points[k[:-1]]
            and danger.threat.opportunity(k[0], r) == pursuers[k],
            "different enemy opportunity",
        )
        hot[k] = check(k, danger.verify, k, j, r, visible[k[:-1]], True)
        check(k, follow.volley, k[0], j, r)
    require(hot.keys() == pursuers.keys(), "incomplete contact")

    def inspect(m, k, faults):
        grid.consistent(not faults, str(faults))

    decision = grid.choose(errors, inspect)
    require(
        not alarms
        and not revive
        and counts
        == {
            "air": 1300,
            "moon": 650,
            "foot": 280,
            "alarm": 14,
            "revive": 119,
            "exit": 322,
            "relay": 162,
            "ready": 162,
            "window": 161,
            "witness": 176,
            "pace": 325,
            "close": len(pursuers),
        },
        "lost cohort",
    )
    rows, walkers = final_rows(baseline, points, cases, decision)
    # Precommitted policies differ only on a trigger. No independent restart,
    # no death-save outcome spliced into a different hold or movement trace.
    for row in rows:
        k = (*prior.key(row), row["site"])
        next_leg = windows[k] if row["outside"] else row
        key = (
            (*k, "window", "window")
            if row["outside"]
            else (*k, "moon" if k[-1] in STEP else "air")
        )
        base = next_leg["installed"], next_leg["down"]
        result = changed.get(key, base)
        row.update(
            timed=base[0],
            timedDown=base[1],
            noticed=int(key in changed),
            watched=result[0],
            watchedDown=result[1],
            sightGain=int(result[0] > base[0]),
            sightLoss=int(result[0] < base[0]),
        )
    require(
        set(windows) == {k for k in stops if k[0] not in decision["quarantined"]},
        "missing clock",
    )
    movement = []
    for k, entry in sorted(positions.items()):
        if k[0] in decision["quarantined"]:
            continue
        plan = visible[k[:-1]][0] or {}
        option = pursuers.get(k)
        movement.append(
            {
                **unpack(k),
                "stop": plan.get("i", ""),
                "plannedEnd": plan.get("end", ""),
                "remaining": plan.get("left", ""),
                "closeFeet": option[2]["feet"] if option else "",
                **entry,
                **{
                    "pursuit" + label[0].upper() + label[1:]: v
                    for label, v in hot.get(k, entry).items()
                },
            }
        )
    groups = [
        {**meta, **old.total(values, COLUMNS)}
        for meta, values in old.clustered(rows, ("site",))
    ]
    for name, values in (
        ("episodes", rows),
        ("walkers", walkers),
        ("groups", groups),
        ("positions", list(site_lines())),
        ("movement", movement),
        ("falls", fall),
        ("wake", wakes),
        ("clock", list(windows.values())),
        ("sightings", watch),
        ("exits", [exits[k] for k in sorted(exits)]),
    ):
        data[name + ".csv"] = csv(
            [r for r in values if r.get("grid") not in decision["quarantined"]]
        )
    data["summary.json"] = encode(
        {
            "rankEligible": False,
            "grid": decision,
            "runs": counts,
            "fixed": fixed(),
            "source": old.chapter(),
            "resurgence": life.grant(),
            "step": audit.moon.verify_grant(),
            "ancestors": {
                d.name: sha((d / "summary.json").read_bytes())
                for d in (prior.PUBLIC, old.PUBLIC)
            },
            "code": {
                p.name: sha(p.read_bytes())
                for p in sorted(HERE.glob("placement_*"))
                if p.is_file()
            },
            "files": {n: sha(v) for n, v in data.items()},
        }
    )
    trial.inputs.cache_clear()
    return data


def verify(root=PUBLIC):
    data = render(lambda tag: controls.signed(root, tag))
    require(
        set(data) == {f.name for f in root.iterdir()}
        and all((root / n).read_bytes() == b for n, b in data.items()),
        "changed location evidence",
    )
    return json.loads(data["summary.json"])


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--generate", nargs=2, type=Path)
    a = parser.parse_args()
    if a.generate:
        src, dst = a.generate
        require(
            not dst.exists() and not dst.resolve().is_relative_to(ROOT),
            "new external result required",
        )
        blobs = render(lambda tag: archive.pack(src / tag, tag))
        for name, body in blobs.items():
            write(dst / name, body)
        print(json.loads(blobs["summary.json"])["runs"])
    else:
        print(verify()["runs"])
