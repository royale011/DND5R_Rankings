"""Publish verified 3A records, keeping duties, local variants and clock controls separate."""

import json
import sys
from collections import defaultdict
from pathlib import Path

from strength.storage import ROOT

from . import (
    formation_report,
    road_audit,
    road_clear,
    road_clinic,
    road_detail,
    road_drivers,
    road_edition,
    road_focus,
    road_limits,
    road_matched,
    road_medic,
    road_outing,
    road_probe,
    road_records,
    road_rejoin,
    road_relief,
    road_rim,
    road_scout,
    road_search,
    road_sources,
    road_surface,
    road_team,
    road_trials,
)
from .captive_report import data
from .chain_catalog import require
from .chapter_trials import save
from .live_pilot import sha
from .validation import digest, encode

HERE = Path(__file__).parent
PUBLIC = ROOT / "docs/work-notes/steading-20261223"
TABLES = (
    "receipts.csv.gz",
    "cases.csv",
    "positions.csv",
    "routes.csv",
    "inspection.csv",
    "voices.csv",
    "dice.csv",
)


def definitions():
    return {
        "roads": ("run", road_trials.subjects()),
        "clinic": ("clinic", road_clinic.subjects()),
        "surface": ("surface", road_surface.subjects()),
        "relief": ("relief", road_relief.subjects()),
        "search": ("search", road_relief.subjects()),
        "limited": ("limits", road_limits.subjects()),
        "rim": ("limits", road_rim.subjects()),
        "scout": ("scout", road_scout.subjects()),
        "team": ("team", road_team.subjects()),
        "clear": ("team", road_team.subjects()),
        "touch": ("team", road_probe.subjects("touch")),
        "detail": ("detail", road_detail.subjects()),
        "field": ("field", road_outing.subjects("field")),
        "matched": ("field", road_focus.subjects()),
        "focus": ("field", road_focus.subjects()),
        "magus": ("magus", road_outing.subjects("magus")),
        "probe": ("field", road_probe.subjects("probe")),
    }


def programs(root):
    p = road_edition.program(root, road_edition.source(root))
    meet = road_rejoin.build(root, p)
    go = road_search.build(root, meet)
    bounded = road_limits.build(root, go)
    joint = road_team.build(root, go)
    aside = road_clear.build(root, joint)
    together = road_detail.build(root, aside)
    watch = road_outing.build(root, together)
    built = {
        "roads": p,
        "clinic": road_medic.build(root, p),
        "surface": road_surface.build(root, p),
        "relief": meet,
        "search": go,
        "limited": bounded,
        "rim": road_rim.build(root, bounded),
        "scout": road_scout.build(root, go),
        "team": joint,
        "clear": aside,
        "touch": road_probe.build(root, aside),
        "detail": together,
        "field": watch,
        "matched": road_matched.build(root, road_focus.build(root, watch)),
        "focus": road_focus.build(root, watch),
        "magus": road_outing.wizard(root, watch),
        "probe": road_probe.build(root, watch),
    }
    return {k: v.name for k, v in built.items()}


def join(ledger, folder, record):
    spec = record["spec"]
    q = spec["q"]
    key = digest(q)
    other = ledger[folder]
    if folder == "roads" and spec["case"] in ("map", "silent", "language"):
        key += ":" + spec["case"]
    for prop in ("terrain", "latch", "guidance", "heal"):
        if prop in spec:
            key += ":" + spec[prop]
    require(key not in other, "duplicate")
    other[key] = record


def fork(ledger, folder, q, option=""):
    return ledger[folder][digest(q) + (":" + option if option else "")]


def validate(ledger):
    originals = road_trials.originals()
    for old in originals:
        q = old["q"]
        previous = fork(ledger, "roads", q)
        road_trials.compare(previous, old)
        improved = fork(ledger, "limited", q, "surface")
        require(
            improved["report"]["forces"] == previous["report"]["forces"],
            "changed dispatch after review",
        )
        if q.get("map") == "posts":
            for role in ("detail", "field", "magus", "probe", "focus", "matched"):
                pair = fork(ledger, role, q, "surface:use")
                require(
                    pair["report"]["forces"] == improved["report"]["forces"]
                    and pair["prefix"] == improved["prefix"]
                    and pair["moves"] == improved["moves"],
                    "interception leakage",
                )
            check_probe(
                fork(ledger, "field", q, "surface:use"),
                fork(ledger, "probe", q, "surface:use"),
            )
        if old["summary"]["receipt"]:
            continue
        blocked = fork(ledger, "surface", q, "legacy")
        require(
            blocked["report"] == previous["report"]
            and blocked["mark"] == previous["mark"],
            "historical outcome",
        )
        stood = fork(ledger, "surface", q, "surface")
        require(
            stood["treatment"]["same"] == blocked["treatment"]["same"],
            "premature geometry difference",
        )
        for k in ["search", "relief", "team", "clear", "scout", "touch"]:
            for v in ledger[k].values():
                if v["spec"]["q"] == q:
                    require(v["mark"] == previous["mark"], "changed before meeting")
        for key in ("use", "none"):
            a = fork(ledger, "team", q, "quiet:" + key)
            b = fork(ledger, "clear", q, "quiet:" + key)
            require(
                a["report"]["changes"][:1] == b["report"]["changes"][:1],
                "vacating the camp changed acquisition",
            )
        check_probe(
            fork(ledger, "clear", q, "quiet:use"), fork(ledger, "touch", q, "quiet:use")
        )


def check_probe(a, b):
    src = a["examination"]["track"]
    if a["report"]["receipt"] or a["report"]["gaps"]:
        require(a["report"] == b["report"], "probe affected an unrelated result")
    else:
        end = next(i for i, e in enumerate(src) if e["action"] == "end-search")
        events = b["examination"]["track"]
        require(
            events[:end] == src[:end]
            and src[end + 1] == events[end]
            and events[end + 1].get("interaction") == "probe apparent barrel",
            "changed attempt before contact",
        )


def group(rows):
    groups = defaultdict(list)
    for r in rows:
        groups[
            r["phase"],
            r["route"],
            r["plan"],
            r["knowledge"],
            r["terrain"],
            r["healing"],
            r["latch"],
            r["guidance"],
        ].append(r)
    result = []
    for key, values in sorted(groups.items()):
        result.append(
            dict(
                zip(
                    (
                        "phase",
                        "route",
                        "plan",
                        "knowledge",
                        "terrain",
                        "healing",
                        "latch",
                        "guidance",
                    ),
                    key,
                    strict=True,
                )
            )
            | dict(
                n=len(values),
                both=sum(v["halted"] == 2 for v in values),
                dead=sum(v["wizardDead"] for v in values),
                paper=sum(v["obtained"] for v in values),
                read=sum(v["delivered"] for v in values),
                bothAndRead=sum(v["joint"] for v in values),
                empty=sum(v["condition"] == "returned" for v in values),
                gap=sum(bool(v["reason"]) for v in values),
                probed=sum(v["probes"] for v in values),
            )
        )
    return result


def check_deployment(ledger):
    # If only the second enemy order changes, the entire first encounter
    # must replay identically under the same information and task division.
    observations = defaultdict(dict)
    for v in ledger["roads"].values():
        s = v["spec"]
        q = s["q"]
        obs = observations[q["seed"], s["case"], s["plan"]]
        obs[q["window"]] = (v["message"], v["moves"], v["prefix"])
    for v in observations.values():
        require(v["split"] == v["default"], "advance knowledge")
    return [
        dict(
            seed=seed,
            case=case,
            plan=plan,
            first=digest(v["split"][2]),
            orders=digest(v["split"][1]),
            sent=len(v["split"][1]),
        )
        for (seed, case, plan), v in sorted(observations.items())
    ]


def decisions(ledger):
    rows = []
    for k in [
        "limited",
        "clear",
        "touch",
        "team",
        "magus",
        "field",
        "focus",
        "matched",
        "probe",
        "detail",
        "scout",
    ]:
        for r in ledger[k].values():
            s = r["spec"]
            exp = r.get("examination")
            if not exp:
                events = [a | {"id": "rogue"} for a in r["legs"]["tests"]]
            else:
                events = exp["track"]
            for e in events:
                row = dict(
                    group=k,
                    id=digest([k, s]),
                    seed=s["q"]["seed"],
                    at=e["at"],
                    who=e.get("id", ""),
                    action=e["action"],
                )
                if e["action"] == "drop d33-shim-spike":
                    # Use the same addressed first roll of this exact turn.
                    roll = road_audit.face(row["seed"], "rogue", row["at"])
                    jammed = any(
                        z["action"] == "D33 shim gives way"
                        for z in r["legs"]["meeting"]
                    )
                    require(
                        (roll - 1 >= 15) != jammed
                        and r["legs"]["spike"] == [None, True, 0.5, 1],
                        "wrong wedge",
                    )
                    e = e | dict(
                        total=roll - 1, passed=roll - 1 >= 15, dc=15, face=roll
                    )
                rows.append(
                    row
                    | dict(
                        total=e.get("total"),
                        face=e.get("face"),
                        dc=e.get("dc"),
                        success=e.get("passed"),
                        die=e.get("guidance"),
                        decision=e.get("interaction", e.get("why", "")),
                    )
                )
    return rows


def study_dice(ledger):
    """Same first Study d20 as without Guidance; consume the same d4 as the paid control."""

    def check(item):
        return next(
            e
            for e in item["examination"]["track"]
            if e["action"] == "Study barrel image" and e["id"] == "warlock"
        )

    rows = []
    for record in ledger["matched"].values():
        q = record["spec"]["q"]
        base = fork(ledger, "field", q, "surface:use")
        timed = fork(ledger, "focus", q, "surface:use")
        a, b, d = map(check, (base, timed, record))
        swapped = d.get("pairedAt") is not None
        require(
            (a["at"], a["face"]) == (d.get("pairedAt", d["at"]), d["face"])
            and (b["at"], b["face"], b["guidance"])
            == (d["at"], d.get("discarded", d["face"]), d["guidance"])
            and b["at"] == a["at"] + 6 * swapped
            and all(
                v["report"]["forces"] == record["report"]["forces"]
                for v in (base, timed)
            ),
            "uncoupled Study",
        )
        if not swapped:
            require(
                timed["report"] == record["report"]
                and all(
                    base["report"][k] == v
                    for k, v in timed["report"].items()
                    if k != "history"
                )
                and a == b == d,
                "unchanged spell changed deployment",
            )
        rows.append(
            dict(
                seed=q["seed"],
                route=q["window"],
                swap=int(swapped),
                originalAt=a["at"],
                guidedAt=d["at"],
                originalRoll=a["face"],
                timeRoll=b["face"],
                usedRoll=d["face"],
                d4=d["guidance"],
                originalTotal=a["total"],
                timeTotal=b["total"],
                matchedTotal=d["total"],
                delivered=int(bool(base["report"]["receipt"])),
                timeDelivered=int(bool(timed["report"]["receipt"])),
                matchedDelivered=int(bool(record["report"]["receipt"])),
            )
        )
    return rows


def study(get, versions):
    ledger = defaultdict(dict)
    rows = []
    screen = []
    previous = {digest(t["q"]): t for t in road_trials.originals()}
    for folder, (kind, subjects) in definitions().items():
        runner = digest(road_drivers.driver(kind))
        for spec in subjects:
            key = digest(spec)
            r = get(folder, key)
            require(
                r["spec"] == spec
                and r["rankEligible"] is False
                and r["program"] == versions[folder]
                and r["runner"] == runner,
                "stale replay: " + folder,
            )
            if folder == "roads":
                road_trials.compare(r, previous[digest(spec["q"])])
            join(ledger, folder, r)
            rows.append(road_records.row(folder, r))
            if (
                folder in ("surface", "rim")
                and not previous[digest(spec["q"])]["summary"]["receipt"]
            ):
                screen.append(road_records.geometry(r))
    require(len({r["id"] for r in rows}) == len(rows), "duplicate replay")
    validate(ledger)
    return (
        rows,
        screen,
        group(rows),
        decisions(ledger),
        check_deployment(ledger),
        study_dice(ledger),
    )


def files():
    names = [
        "road_audit.py",
        "road_camp.mjs",
        "road_clear.py",
        "road_clinic.py",
        "road_detail.py",
        "road_drivers.py",
        "road_edition.py",
        "road_examination.js.inc",
        "road_focus.py",
        "road_ground.mjs",
        "road_limits.py",
        "road_matched.py",
        "road_medic.py",
        "road_meet.mjs",
        "road_outing.py",
        "road_pair.mjs",
        "road_probe.py",
        "road_receipt.js.inc",
        "road_records.py",
        "road_rejoin.py",
        "road_relief.py",
        "road_report.py",
        "road_rim.py",
        "road_run.mjs",
        "road_scout.py",
        "road_search.py",
        "road_sight.mjs",
        "road_signal.mjs",
        "road_sources.py",
        "road_surface.py",
        "road_team.py",
        "road_time.mjs",
        "road_track.js.inc",
        "road_treatment.js.inc",
        "road_trials.py",
    ]
    return {k: sha((HERE / k).read_bytes()) for k in names}


def restore(records, versions):
    it = iter(records)

    def get(group, key):
        row = next(it)
        doc = json.loads(row["payload"])
        require(
            [group, key, digest(doc)] == [row["name"], row["key"], row["stamp"]],
            "tampered replay",
        )
        return doc

    tables = study(get, versions)
    require(next(it, None) is None, "extra record")
    return tables


def verify(out=PUBLIC):
    h = json.loads((out / "evidence.json").read_bytes())
    require(
        h["schema"] == "steading-questions-v1"
        and h["scoresWritten"] is h["rankEligible"] is False
        and h["sources"] == road_sources.inputs()
        and h["files"] == files()
        and h["parent"] == sha((formation_report.PUBLIC / "evidence.json").read_bytes())
        and [p for p, n, t in h["tables"]] == list(TABLES),
        "different steading inputs",
    )
    formation_report.verify()
    for p, n, stamp in h["tables"]:
        require(
            n > 0 and stamp == sha((out / p).read_bytes()) and len(data(out / p)) == n,
            "bad " + p,
        )
    for name, t in zip(
        TABLES[1:], restore(data(out / TABLES[0]), h["programs"]), strict=True
    ):
        require(
            data(out / name)
            == [
                {k: str(v) if v is not None else "" for k, v in row.items()}
                for row in t
            ],
            "different replay: " + name,
        )
    return h


def emit(root, out):
    require(
        not root.resolve().is_relative_to(ROOT.resolve())
        and not out.resolve().is_relative_to(ROOT.resolve()),
        "external only",
    )
    versions = programs(root)
    docs = []

    def get(folder, key):
        d = json.loads((root / folder / (key + ".json")).read_bytes())
        docs.append(
            dict(name=folder, key=key, payload=encode(d).decode(), stamp=digest(d))
        )
        return d

    result = (docs, *study(get, versions))
    out.mkdir(parents=True)
    h = dict(
        schema="steading-questions-v1",
        rankEligible=False,
        scoresWritten=False,
        programs=versions,
        files=files(),
        sources=road_sources.inputs(),
        parent=sha((formation_report.PUBLIC / "evidence.json").read_bytes()),
        tables=[
            save(out, k.split(".")[0], t, compress=k.endswith(".gz"))
            for k, t in zip(TABLES, result, strict=True)
        ],
    )
    (out / "evidence.json").write_text(json.dumps(h, indent=2, sort_keys=True) + "\n")
    verify(out)
    print([(k, n) for k, n, x in h["tables"]])


if __name__ == "__main__":
    if len(sys.argv) == 1:
        verify()
    else:
        emit(*map(Path, sys.argv[1:]))
