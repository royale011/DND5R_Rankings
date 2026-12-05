"""Correct one adopted loadout in the single-person field trial, preserving the 602 reference."""

from __future__ import annotations

import argparse
import hashlib
import math
import shutil
import sqlite3
import zlib
from contextlib import closing
from pathlib import Path

from ..reproduction.observations import FIELDS, key, put, read, verify_bundle
from ..storage import PUBLIC, ROOT, checksum, write_json
from .core import packed
from .store import FunctionStore

PARENT = "v2.41.4-strength-602518e4ec911ddb"
MANIFEST = "0d7dd23a1ebe27342d7dfe22ec04bb4325fcd3d2c2be302f37a50dd9fcf7db11"
NAME = "Pugilist/Hand of Dread/Pugilist2024"
SOURCE = 9261208
VERSION = "dread-mobility-602"
EVIDENCE = PUBLIC / "corrections" / VERSION
RAW = EVIDENCE / "trials.json.gz"
RECEIPT = EVIDENCE / "dread-update.json"
BOOK = ROOT / "5etools-homebrew/class/Benjamin Huffman; The Pugilist - 2024.json"
LEVELS = tuple(range(6, 17))
FIELD = (10, 0, 0)
ENDPOINTS = [(NAME, t, e) for t in (2, 3) for e in ("standard", "setting")]


def fingerprint(data):
    return hashlib.sha256(packed(data).encode()).hexdigest()


def simulate(work):
    """Run both branches at the last pre-feature level and every eligible level."""
    from ..holdout import ConfirmationContext, coords, execute, one_packet, requested

    trials = []
    with ConfirmationContext(work, publisher=True) as ctx:
        for level in range(5, 21):
            jobs = [q for q in coords(level) if q[:2] == ("field", 10)]
            case = requested(ctx, NAME, level, "standard", {})
            label, spec = one_packet(ctx, case, jobs)
            response = execute(ctx, (label, spec))
            trials.append(
                dict(
                    level=level,
                    engine=label,
                    program=ctx.programs[label],
                    request=fingerprint(spec),
                    results=response,
                )
            )
    return dict(
        parent=PARENT,
        parent_manifest=MANIFEST,
        identity=NAME,
        version=VERSION,
        book_sha256=hashlib.sha256(BOOK.read_bytes().replace(b"\r\n", b"\n")).hexdigest(),
        trials=trials,
    )


def check(doc):
    if (doc["parent"], doc["parent_manifest"], doc["identity"], doc["version"]) != (
        PARENT,
        MANIFEST,
        NAME,
        VERSION,
    ):
        raise ValueError("Unmatched mobility evidence")
    if doc["book_sha256"] != "fb542982799f7551670cb85ad64cfc56fa793e71b212ce0bc6ff862f5edfb98f":
        raise ValueError("Source book changed")
    delta = {}
    for lv, trial in zip(range(5, 21), doc["trials"], strict=True):
        if lv != trial["level"] or trial["engine"] != "residual":
            raise ValueError(("Wrong trial", lv))
        for i, row in zip(range(4), trial["results"], strict=True):
            if (row["samples"], row["seed"], row["training_seed"], row["screen"]) != (
                512,
                (1512201, 8804107)[i % 2],
                492713,
                48,
            ):
                raise ValueError(("Unexpected confirmation settings", lv, i))
            seats = row["seats"]
            if set(seats) != {"candidate", "reference", "bard"}:
                raise ValueError("Incomplete control seats")
            for v in seats.values():
                if len(v["mean"]) != 1 or not 0 <= v["mean"][0] <= 1 or v["policy"] != 0:
                    raise ValueError(("Bad field record", lv, i))
            own = seats["candidate"]
            if i >= 2:
                continue
            if lv in LEVELS:
                if own["costs"] != {"Misty Step/free/2": 256} or own["mean"] != [0.5]:
                    raise ValueError(("Wrong free grant usage", lv))
                if any(seats[k]["mean"] != [0] for k in ("reference", "bard")):
                    raise ValueError(("Unexpected substitute", lv))
                delta.setdefault(lv, []).append(own["mean"][0])
            elif own["mean"] != [0] or own["costs"]:
                raise ValueError(("Grant before level six or insufficient reach", lv))
    return delta


def patched(raw, out, *, evidence=RAW):
    """Advance the tracked raw fixture in a separate directory. Fresh jobs already have the grant."""
    meta = verify_bundle(raw)
    if (
        meta["edition"] != PARENT
        or raw.resolve() == out.resolve()
        or checksum(raw / "observations.json")
        != "2e80da8b9416f22657bae8751345459921d0ad0ee9ec47130ea9157902ea8078"
    ):
        raise ValueError("Expected isolated, uncorrected original observations")
    if checksum(evidence) != read(RECEIPT)["trials_sha256"]:
        raise ValueError("Unbound field evidence")
    changes = check(read(evidence))
    out.mkdir(parents=True, exist_ok=True)
    for file, digest in list(meta["files"].items()):
        target = out / file
        if file in {f"function-{lv:02}.gz" for lv in changes}:
            lv = int(file[9:11])
            data = read(raw / file)
            field = data[key(1, NAME, "standard")][1]
            idx = FIELDS.index(FIELD)
            if field[idx] != [0, 0]:
                raise ValueError(("Unexpected parent measurement", lv))
            field[idx] = changes[lv]
            if target.exists():
                if read(target) != data:
                    raise ValueError(("Unexpected checkpoint before overwrite", file))
            else:
                put(target, data)
            meta["files"][file] = checksum(target)
        elif not target.exists():
            shutil.copyfile(raw / file, target)
        elif checksum(target) != digest:
            raise ValueError(("Unrelated workspace data", file))
    meta.update(edition=VERSION, origin="physical-v1 + " + VERSION, correction_sha256=checksum(evidence))
    write_json(out / "observations.json", meta)
    verify_bundle(out)
    return out


def assess(stage, doc, *, updated):
    from .gates import functional

    votes = []
    with FunctionStore(stage) as store:
        for trial in doc["trials"]:
            lv = trial["level"]
            if (
                store._cohort(NAME, lv) != 1
                or store._region(NAME, lv)[1]
                or store.shared_current_budget(NAME, lv)
            ):
                raise ValueError(("Unexpected weighted role", lv))
            from .core import FIXED, REF

            for role, k in (("candidate", NAME), ("bard", FIXED), ("reference", REF)):
                _, fields, _ = store._data(1, k, lv, "standard", 2)
                for i, result in enumerate(trial["results"]):
                    after = result["seats"][role]["mean"][0]
                    old = fields[10, i // 2, 0]["ab"[i % 2]]
                    expected = (
                        0 if not updated and role == "candidate" and i < 2 and lv in LEVELS else after
                    )
                    if not math.isclose(old, expected, rel_tol=0, abs_tol=1e-12):
                        raise ValueError(("Unplanned outcome", lv, role, i, old, expected))
            votes.append(functional(store, NAME, lv, mode=2))
    return fingerprint(votes)


def loadout(stage):
    """Store corrected choices separately so the originally published cards remain queryable."""
    from ..resources.cold_cards import modules

    fix = modules()[6]
    rows = {}
    with FunctionStore(stage) as store:
        for lv in range(3, 21):
            for window in range(4):
                for stock in range(4):
                    seen = {}
                    for row in store.prepared(NAME, lv, window, stock, cohort=1, edition="published"):
                        [old], [card] = row["profile_keys"], row["profiles"]
                        new = fix(card)
                        if old != fingerprint(card) or old == fingerprint(new):
                            raise ValueError(("Wrong source profile", lv))
                        mode = new["mode"]
                        seen[mode] = row["weight"]
                        if ("Misty Step" in new["free"]) != (lv >= 6 and mode == "拳套进攻"):
                            raise ValueError(("Wrong selection", lv, mode))
                        if ("Disguise Self" in new["mastery"]) != (lv >= 6 and mode == "徒手守位"):
                            raise ValueError(("Wrong alternative", lv, mode))
                        rows[old] = (fingerprint(new), zlib.compress(packed(new).encode(), 6))
                    if seen != {"拳套进攻": 0.5, "徒手守位": 0.5}:
                        raise ValueError(("Unmatched paid alternatives", lv, seen))
    return rows


def verify_replay(stage, doc):
    """Require the materialized cards to reproduce the source-only experiment and every payment."""
    from .replay import envelope, execute, options, packet

    with FunctionStore(stage) as store:
        for trial in doc["trials"]:
            lv = trial["level"]
            label, spec = packet(
                store,
                NAME,
                lv,
                "standard",
                "mixed",
                options(envelope({})),
                task="field.10.0",
                samples=512,
                screen=48,
                trace_samples=0,
                cohort=1,
            )
            spec["jobs"] = [
                dict(
                    kind="field",
                    task=10,
                    branch=b,
                    locked=False,
                    team="mixed",
                    seed=sd,
                    train=492713,
                    policies=[0],
                    seats=["candidate", "reference", "bard"],
                )
                for b in (0, 1)
                for sd in (1512201, 8804107)
            ]
            if execute(store, (label, spec)) != trial["results"]:
                raise ValueError(("Published and source-only trials differ", lv))


def install(stage):
    from .scene_publish import detached

    parent = PUBLIC / "releases" / PARENT / "release.json"
    if (
        checksum(parent) != MANIFEST
        or (stage / "release.json").exists()
        or stage.resolve().is_relative_to(PUBLIC)
    ):
        raise ValueError("Expected a detached staging directory of the original release")
    files = read(parent)["files"]
    dbs = ["function.sqlite3", *(f"function-l{lv:02}.sqlite3" for lv in LEVELS)]
    names = [*dbs, "function-manifest.json", "function-class-facets.json"]
    for n in names:
        if checksum(stage / n) != files[n]["sha256"]:
            raise ValueError(("Not the specified parent", n))
    doc = read(RAW)
    delta = check(doc)
    votes = assess(stage, doc, updated=False)
    cards = loadout(stage)
    detached(stage, dbs)
    with closing(sqlite3.connect(stage / dbs[0])) as meta, meta:
        meta.execute(
            "insert into evidence values(?,?,?,?,?)",
            (SOURCE, VERSION, RAW.relative_to(ROOT).as_posix(), checksum(RAW), "sealed"),
        )
        (actor,) = meta.execute("select id from actor where name=?", (NAME,)).fetchone()
        meta.execute(
            "create table dread_choice(previous text primary key,revised text not null,profile blob not null) without rowid"
        )
        meta.executemany(
            "insert into dread_choice values (?,?,?)", [(k, *v) for k, v in sorted(cards.items())]
        )
    for lv, name in zip(LEVELS, dbs[1:], strict=True):
        with closing(sqlite3.connect(stage / name)) as cx, cx:
            update = cx.execute(
                """update field set a=?,b=?,source=? where actor=? and lv=? and cohort=1 and env=0
                    and job=10 and branch=0 and locked=0 and mode=0 and policy=0 and n=512 and a=0 and b=0 and source=9261206""",
                (*delta[lv], SOURCE, actor, lv),
            )
            if update.rowcount != 1:
                raise ValueError(("Unexpected correction area", lv, update.rowcount))
    if assess(stage, doc, updated=True) != votes:
        raise ValueError("Recompute qualification evidence before signing")
    verify_replay(stage, doc)
    manifest = read(stage / names[-2])
    manifest["files"].update({n: checksum(stage / n) for n in dbs})
    write_json(stage / names[-2], manifest)
    facets = read(stage / names[-1])
    facets["sources"]["function_manifest_sha256"] = checksum(stage / names[-2])
    write_json(stage / names[-1], facets)
    receipt = dict(
        parent=PARENT,
        parent_manifest=MANIFEST,
        complete=True,
        source=SOURCE,
        trials_sha256=checksum(RAW),
        identity=NAME,
        qualification_sha256=votes,
        affected_score_coordinates=ENDPOINTS,
        levels=list(LEVELS),
        field=FIELD,
        changed_profiles=len(cards),
        replacements={
            n: dict(before=files[n]["sha256"], after=checksum(stage / n), bytes=(stage / n).stat().st_size)
            for n in names
        },
    )
    write_json(stage / RECEIPT.name, receipt)
    return receipt


def verify_coordinates(before, after):
    """Compare every term in the public level matrices, including zero-weight and cancelled entries."""
    from ..basis import unpack
    from ..storage import read_only

    with closing(read_only(before / "baseline.sqlite3")) as bank:
        subject = bank.execute("SELECT id FROM subject WHERE key=?", (NAME,)).fetchone()[0]
    pending = {(subject, lv, env, team) for lv in LEVELS for env in (0, 1) for team in (0, 1)}
    with (
        closing(read_only(before / "score-basis.sqlite3")) as old,
        closing(read_only(after / "score-basis.sqlite3")) as new,
    ):
        for table in ("coordinate", "gate"):
            for x, y in zip(
                old.execute(f"SELECT * FROM {table} ORDER BY 1,2,3"),
                new.execute(f"SELECT * FROM {table} ORDER BY 1,2,3"),
                strict=True,
            ):
                if tuple(x) != tuple(y):
                    raise ValueError(("Changed coordinates or qualification", table))
        sql = "SELECT subject,level,environment,team,layout,values_f64le FROM level_basis ORDER BY 1,2,3,4"
        for x, y in zip(old.execute(sql), new.execute(sql), strict=True):
            if x[:5] != y[:5]:
                raise ValueError("Mismatched level matrix keys")
            if x[5] == y[5]:
                continue
            row = x[:4]
            if row not in pending:
                raise ValueError(("Unplanned change", row))
            pending.remove(row)
            [slot] = old.execute(
                "SELECT slot FROM coordinate WHERE layout=? AND term_id=? AND default_weight=?",
                (x[4], "field.10.0.t2" if x[1] <= 10 else "field.10.0.t3", 0.0025),
            ).fetchone()
            diffs = {
                i: b - a for i, (a, b) in enumerate(zip(unpack(x[5]), unpack(y[5]), strict=True)) if a != b
            }
            if diffs != {slot: 50.0}:
                raise ValueError(("Wrong field correction", row, diffs))
    if pending:
        raise ValueError(("Missing field changes", pending))


def verify_public():
    from ..release import hydrate
    from ..scoring import Scores

    parent = PUBLIC / "releases" / PARENT / "release.json"
    saved = read(RECEIPT)
    if (
        checksum(parent) != MANIFEST
        or not saved["complete"]
        or saved["parent_manifest"] != MANIFEST
        or saved["parent"] != PARENT
        or saved["trials_sha256"] != checksum(RAW)
        or saved["levels"] != list(check(read(RAW)))
        or saved["affected_score_coordinates"] != [list(x) for x in ENDPOINTS]
    ):
        raise ValueError("Unbound correction")
    releases = [read(f) for f in (PUBLIC / "releases").glob("*/release.json")]
    [child] = [
        d
        for d in releases
        if d["verification"].get("revision", {}).get("receipts", {}).get(RECEIPT.name) == checksum(RECEIPT)
    ]
    revision = child["verification"]["revision"]
    if revision["parent"] != PARENT or revision["parent_manifest_sha256"] != MANIFEST:
        raise ValueError("Mismatched parent")
    old = read(parent)["files"]
    for name, row in saved["replacements"].items():
        if (old[name]["sha256"], child["files"][name]["sha256"]) != (row["before"], row["after"]):
            raise ValueError(("Changed correction", name))
    changed = {k for k, x in child["files"].items() if old.get(k) != x}
    if old.keys() != child["files"].keys() or changed != set(saved["replacements"]) | {
        "score-basis.sqlite3",
        "score-update.json",
    }:
        raise ValueError("An unrelated file changed")
    folders = [
        hydrate(PUBLIC, ("baseline.sqlite3", "score-basis.sqlite3"), version=ver)
        for ver in (PARENT, child["version"])
    ]
    verify_coordinates(*folders)
    a, b = [Scores(f).evaluate() for f in folders]
    if a.keys() != b.keys() or {k for k in a if a[k] != b[k]} != {(NAME, 2), (NAME, 3)}:
        raise ValueError("Unrelated score changes")
    for t, n in [(2, 5), (3, 6)]:
        for attr in ("primary", "alternate"):
            x, y = [getattr(bank[NAME, t], attr) for bank in (a, b)]
            if (
                x.cap_start != y.cap_start
                or x.environment != y.environment
                or not all(
                    math.isclose(v - u, 0.125 * n / 6, abs_tol=1e-11, rel_tol=0)
                    for u, v in zip(x.party_pp, y.party_pp, strict=True)
                )
            ):
                raise ValueError(("Unexpected seat delta", t, attr))
    return child["version"]


def main():
    p = argparse.ArgumentParser(description=__doc__)
    run = p.add_mutually_exclusive_group(required=True)
    run.add_argument("--measure", type=Path, metavar="WORK")
    run.add_argument("--install", type=Path, metavar="STAGE")
    run.add_argument("--verify-public", action="store_true")
    args = p.parse_args()
    if args.measure:
        doc = simulate(args.measure)
        delta = check(doc)
        if RAW.exists():
            if doc != read(RAW):
                raise ValueError("A different set of measurements has already been signed")
        else:
            put(RAW, doc)
        print("Measured levels 5–20, changed", list(delta))
    elif args.install:
        print(install(args.install)["affected_score_coordinates"])
    else:
        print(verify_public())


if __name__ == "__main__":
    main()
