"""Rebuild the seal and relay evidence from the original controlled and field observations."""

from collections import Counter
from contextlib import closing
import argparse, gzip, json, sqlite3, zlib
from pathlib import Path

from .core import CORE, REF, FIXED, packed, sha
from .gates import civil_independent
from .store import FunctionStore, connection, unpack
from .scene_publish import detached
from ..storage import PUBLIC, write_json, atomic_bytes
from ..revisions import load
from ..scoring import Scores, ENVIRONMENTS

PARENT = "v2.41.4-strength-1cd4d8982c1a292c"
FINGERPRINT = "d0907c185f3fb0deb7903f12093df43cba65844f09d6ded0b83500627acd281d"
EVIDENCE = "function-civil-witnesses.json"
LABELS = {"抄签与口令": (7, 0, 2), "连续签收": (10, 2, 6)}
VERSION = "civil-witnesses-20261205"
ARCHIVE = PUBLIC / "corrections" / VERSION
INPUTS = ARCHIVE / "observations.json.gz"


def compact(c):
    return [c["civil"], c["panel"][7], c["panel"][10]]


def extract(base):
    """Keep the comparison seats, not just the old verdicts, for independent reproduction."""
    peer_data = {}
    rows = []
    with FunctionStore(base) as f:
        for lv in range(1, 21):
            peer_data[str(lv)] = {
                k: compact(f._data(0, k, lv, "standard", 2)[2]) for k in (*CORE, REF, FIXED)
            }
        for t, db in f.shards.items():
            for row in db.execute(
                """select g.cohort,g.actor,g.lv,g.env,g.predicate,g.bridge,g.passed,c.civil,c.panel
                from gate g join controlled c using(cohort,actor,lv)
                where c.mode=0 and g.predicate in (?,?) order by g.lv,g.cohort,g.actor,g.env,g.predicate""",
                tuple(LABELS),
            ):
                co, actor, lv, en, label, bridge, passed, civ, panel = row
                k = f._auditor_names[actor]
                a = unpack(panel)
                rows.append(
                    [
                        k,
                        co,
                        lv,
                        en,
                        label,
                        bridge,
                        passed,
                        None,
                        f.names[k]["class_name"],
                        [unpack(civ), a[7], a[10]],
                    ]
                )
        for k, lv, label, data in f.current.execute(
            "select * from gate_level where predicate in (?,?) order by who,lv,predicate", tuple(LABELS)
        ):
            d = json.loads(data)
            co = f._cohort(k, lv)
            rows.append(
                [
                    k,
                    "current",
                    lv,
                    0,
                    label,
                    d["bridge"],
                    d["passed"],
                    d["independent"],
                    f.names[k]["class_name"],
                    compact(f._data(co, k, lv, "standard", 2)[2]),
                ]
            )
    with (
        closing(connection(base / "function-build-gates.sqlite3")) as g,
        closing(connection(base / "function-builds.sqlite3")) as books,
    ):
        cards = {
            (k, v, l): compact(json.loads(gzip.decompress(body)))
            for k, v, l, body in books.execute("select identity,variant,level,controlled from build")
        }
        for k, v, t, env, cap, blob in g.execute(
            "select * from gate_tier where environment='standard' order by identity,variant,tier"
        ):
            for lv, labels in json.loads(zlib.decompress(blob))["evidence"]:
                for q in labels:
                    label = q["predicate"]
                    if label in LABELS:
                        rows.append(
                            [
                                k,
                                v,
                                lv,
                                0,
                                label,
                                q["bridge"],
                                q["passed"],
                                q["independent"],
                                "named manuscript",
                                cards[k, v, lv],
                            ]
                        )
    return dict(parent=PARENT, manifest=FINGERPRINT, peers=peer_data, records=rows)


def evaluate(item, peers):
    k, co, lv, en, label, bridge, passed, independent, cls, c = item
    axis, start, end = LABELS[label]

    def gap(which, j):
        runner = sorted((peers[z][which][j] for z in CORE if z != cls), reverse=True)[1]
        return 100 * (c[which][j] - max(runner, peers[REF][which][j], peers[FIXED][which][j]))

    narrow = [gap(0, j) if c[0][j] >= 0.65 else 0.0 for j in range(start, end)]
    family = [gap(1 if axis == 7 else 2, j) for j in range(4)]
    ok = civil_independent(narrow, family)
    return dict(
        civil=narrow, controlled=family, field=bridge, independent=ok, passed=ok and bridge + 1e-9 >= 5
    )


def audit(doc):
    if doc["manifest"] != FINGERPRINT or doc["parent"] != PARENT:
        raise ValueError("Wrong input edition")
    seen = set()
    diff = []
    named = []
    old_shortcut = Counter()
    counts = Counter()
    for row in doc["records"]:
        k, co, lv, en, label, bridge, passed, independent, cls, c = row
        key = tuple(row[:5])
        if key in seen:
            raise ValueError(("Duplicate test", key))
        seen.add(key)
        now = evaluate(row, doc["peers"][str(lv)])
        group = "level" if isinstance(co, int) else "current" if co == "current" else "named"
        counts[group] += 1
        if sorted(now["civil"])[-2] >= 25 and bridge >= 5 and not now["passed"]:
            old_shortcut[group] += 1
        if now["passed"] != bool(passed) or independent is not None and now["independent"] != independent:
            if group == "named" and now["passed"] == passed:
                named.append([*key, now])
            elif group == "level" and passed and not now["passed"]:
                diff.append([*key, now])
            else:
                raise ValueError(("Unexpected vote change", key, now))
    if counts != {"level": 25080, "current": 1000, "named": 640} or len(diff) != 19 or len(named) != 7:
        raise ValueError(("Unexplained changes", counts, len(diff), len(named)))
    return dict(
        checked=counts, level_changes=diff, named_changes=named, without_controlled_check=old_shortcut
    )


def correct(stage, base, raw=INPUTS):
    stage = Path(stage).resolve()
    base = Path(base).resolve()
    if stage == base or (stage / "release.json").exists() or stage.is_relative_to(PUBLIC.resolve()):
        raise ValueError("Expected a separate unpublished stage")
    mf = PUBLIC / "releases" / PARENT / "release.json"
    if sha(mf) != FINGERPRINT:
        raise ValueError("Wrong parent")
    files = load(mf)["files"]
    payload = json.loads(gzip.decompress(raw.read_bytes()))
    if payload != extract(base):
        raise ValueError("Published evidence and measured parent differ")
    report = audit(payload)
    report.update(version=VERSION, parent=PARENT, parent_manifest=FINGERPRINT, inputs_sha256=sha(raw))
    dbs = (
        "function.sqlite3",
        "function-l02.sqlite3",
        "function-damage-gates.sqlite3",
        "function-build-gates.sqlite3",
        "score-basis.sqlite3",
        "build-score-basis.sqlite3",
    )
    for n in dbs:
        if sha(stage / n) != files[n]["sha256"] or sha(base / n) != files[n]["sha256"]:
            raise ValueError(n)
    detached(stage, dbs)
    with (
        closing(sqlite3.connect(stage / "function.sqlite3")) as meta,
        meta,
        closing(sqlite3.connect(stage / "function-l02.sqlite3")) as shard,
        shard,
    ):
        source = 9261207
        meta.execute(
            "insert into evidence values(?,?,?,?,?)",
            (source, VERSION, "data/strength/corrections/" + VERSION + "/" + raw.name, sha(raw), "sealed"),
        )
        for k, co, lv, en, label, row in report["level_changes"]:
            actor = meta.execute("select id from actor where name=?", (k,)).fetchone()[0]
            result = shard.execute(
                "update gate set passed=0,source=? where cohort=? and actor=? and lv=? and env=? and predicate=? and passed=1",
                (source, co, actor, lv, en, label),
            )
            if result.rowcount != 1:
                raise ValueError(k)
    changes = []
    bank = Scores(base)
    with (
        closing(sqlite3.connect(stage / dbs[2])) as gates,
        gates,
        closing(sqlite3.connect(stage / dbs[4])) as score,
        score,
    ):
        # No candidate passed either civil gate at any level in this edition.
        # A positive tier vote must come from one of the corrected level rows.
        affected = {k for k, co, lv, en, label, row in report["level_changes"]}
        for k, t, env, cap, raw_record in gates.execute(
            "select * from gate_tier order by who,tier,environment"
        ).fetchall():
            record = json.loads(raw_record)
            if not any(label in record[s + "_votes"] for s in ("before", "after") for label in LABELS):
                continue
            if k not in affected or t != 1:
                raise ValueError((k, t, env))
            for s in ("before", "after"):
                votes = record[s + "_votes"]
                if record[s + "_inherited_parent"] or votes.pop("连续签收") != 1 or "连续签收" in record[s]:
                    raise ValueError(("unexpected inheritance or qualification", k, t, env))
            target = (bank.by_key[k].id, t, ENVIRONMENTS.index(env))
            old = score.execute(
                "select cap_start_score,evidence from gate where subject=? and tier=? and environment=?",
                target,
            ).fetchone()
            if old[0] != cap or json.loads(old[1]) != json.loads(raw_record):
                raise ValueError(target)
            gates.execute(
                "update gate_tier set record=? where who=? and tier=? and environment=?",
                (packed(record), k, t, env),
            )
            score.execute(
                "update gate set evidence=? where subject=? and tier=? and environment=?",
                (packed(record), *target),
            )
            changes.append((k, t, env))
    if len(changes) != 12:
        raise ValueError(changes)
    report["tier_evidence"] = changes
    bank = Scores(base, dbs[5], baseline_name="build-roster.sqlite3")
    routes = {
        (sub.identity_key, "default" if sub.shelf == "same" else sub.shelf): sub.id
        for sub in bank.by_key.values()
    }
    flags = {(k, v, lv, label): row for k, v, lv, _, label, row in report["named_changes"]}
    named = []
    with (
        closing(sqlite3.connect(stage / dbs[3])) as gates,
        gates,
        closing(sqlite3.connect(stage / dbs[5])) as score,
        score,
    ):
        for k, v, t, env, cap, body in gates.execute(
            "select * from gate_tier order by identity,variant,tier,environment"
        ).fetchall():
            record = json.loads(zlib.decompress(body))
            target = (routes[k, v], t, ENVIRONMENTS.index(env))
            n, prior = score.execute(
                "select cap_start_score,evidence from gate where subject=? and tier=? and environment=?",
                target,
            ).fetchone()
            merged = json.loads(prior)
            if cap != n or any(merged[key] != value for key, value in record.items()):
                raise ValueError((k, v, t, env))
            touched = False
            for lv, tests in record["evidence"]:
                for q in tests:
                    item = flags.get((k, v, lv, q["predicate"]))
                    if not item:
                        continue
                    if q["passed"] != item["passed"] or q["independent"] == item["independent"]:
                        raise ValueError((k, lv))
                    q["independent"] = item["independent"]
                    touched = True
            if touched:
                gates.execute(
                    "update gate_tier set record=? where identity=? and variant=? and tier=? and environment=?",
                    (zlib.compress(packed(record).encode(), 6), k, v, t, env),
                )
                merged["evidence"] = record["evidence"]
                score.execute(
                    "update gate set evidence=? where subject=? and tier=? and environment=?",
                    (packed(merged), *target),
                )
                named.append((k, v, t, env))
    if len(named) != 4:
        raise ValueError(named)
    report["named_tiers"] = named
    for name, roster in ((dbs[4], "baseline.sqlite3"), (dbs[5], "build-roster.sqlite3")):
        a, b = (Scores(path, name, baseline_name=roster).evaluate() for path in (base, stage))
        if a != b:
            raise ValueError(("unexpected score or cap change", name))
        with closing(connection(stage / name)) as db:
            db.execute("attach database ? as prior", ((base / name).as_uri() + "?mode=ro",))
            for table in ("level_basis", "tier_basis", "coordinate", "layout", "term_description"):
                for one, two in (("main", "prior"), ("prior", "main")):
                    if db.execute(
                        f"select * from {one}.{table} except select * from {two}.{table} limit 1"
                    ).fetchone():
                        raise ValueError((name, table))
        report[name] = dict(compared_environments=2 * len(a), changed_scores=0, changed_caps=0)
    write_json(stage / EVIDENCE, report)
    for name in dbs[2:4]:
        note = stage / name.replace(".sqlite3", ".json")
        write_json(
            note,
            {
                **load(note),
                "gate_db_sha256": sha(stage / name),
                "civil_witnesses_sha256": sha(stage / EVIDENCE),
            },
        )
    build = load(stage / "build-score-ready.json")
    build["physical_and_functional_inputs"][dbs[3]] = sha(stage / dbs[3])
    build["matrix_sha256"] = sha(stage / dbs[5])
    write_json(stage / "build-score-ready.json", build)
    manifest = load(stage / "function-manifest.json")
    for name in dbs[:4]:
        manifest["files"][name] = sha(stage / name)
    for name in (EVIDENCE, "function-damage-gates.json", "function-build-gates.json"):
        manifest["evidence_files"][name] = sha(stage / name)
    write_json(stage / "function-manifest.json", manifest)
    facets = load(stage / "function-class-facets.json")
    facets["sources"]["function_manifest_sha256"] = sha(stage / "function-manifest.json")
    write_json(stage / "function-class-facets.json", facets)
    names = (
        *dbs,
        EVIDENCE,
        "function-damage-gates.json",
        "function-build-gates.json",
        "function-manifest.json",
        "function-class-facets.json",
        "build-score-ready.json",
    )
    replacements = {
        n: dict(before=files.get(n, {}).get("sha256"), after=sha(stage / n), bytes=(stage / n).stat().st_size)
        for n in names
    }
    receipt = stage / "civil-update.json"
    write_json(
        receipt,
        {**report, "complete": True, "replacements": replacements, "affected_score_coordinates": changes},
    )
    update = load(stage / "score-update.json")
    update["qualification"]["gate_db_sha256"] = sha(stage / dbs[2])
    update.update(
        prior=PARENT,
        prior_matrix_sha256=files[dbs[4]]["sha256"],
        matrix_sha256=sha(stage / dbs[4]),
        domains={
            "function": {
                "domains": ["qualification"],
                "tier_environments": len(changes),
                "updated_level_team_rows": 0,
            }
        },
        changed_domain_receipt_sha256=sha(receipt),
        changed_environment_scores=[],
        whole_career_environment_switches=[],
        gate_changes=0,
    )
    write_json(stage / "score-update.json", update)
    return receipt


def verify_public():
    """Replay the published decision from Git inputs, including both scored evidence tables."""
    from ..release import hydrate

    receipt = ARCHIVE / "civil-update.json"
    saved = load(receipt)
    digest = sha(receipt)
    if saved["inputs_sha256"] != sha(INPUTS) or saved["parent_manifest"] != FINGERPRINT:
        raise ValueError("Wrong observations or parent")
    doc = json.loads(gzip.decompress(INPUTS.read_bytes()))
    report = audit(doc)
    if any(saved[k] != value for k, value in report.items()):
        raise ValueError("Reconstructed civil gates differ from the publication")
    root = PUBLIC / "releases"
    if sha(root / PARENT / "release.json") != FINGERPRINT:
        raise ValueError("Incorrect parent manifest")
    children = []
    for path in root.glob("*/release.json"):
        meta = load(path)
        revision = meta.get("verification", {}).get("revision", {})
        if revision.get("parent") == PARENT and revision.get("receipts", {}).get(receipt.name) == digest:
            children.append(meta)
    if len(children) != 1:
        raise ValueError("Need the unique signed civil correction")
    child = children[0]
    for name, row in saved["replacements"].items():
        if child["files"][name]["sha256"] != row["after"]:
            raise ValueError(name)
    files = ("baseline.sqlite3", "score-basis.sqlite3", "build-roster.sqlite3", "build-score-basis.sqlite3")
    left, right = [hydrate(PUBLIC, files, version=v) for v in (PARENT, child["version"])]
    for roster, matrix, named in ((files[0], files[1], False), (files[2], files[3], True)):
        old, new = [Scores(path, matrix, baseline_name=roster) for path in (left, right)]
        if old.evaluate() != new.evaluate():
            raise ValueError(("Changed numerical score", matrix))
        wanted = {tuple(row) for row in saved["named_tiers" if named else "tier_evidence"]}
        sql = "select subject,tier,environment,cap_start_score,evidence from gate order by subject,tier,environment"
        with closing(connection(left / matrix)) as a, closing(connection(right / matrix)) as b:
            for prev, after in zip(a.execute(sql), b.execute(sql), strict=True):
                if prev[:4] != after[:4]:
                    raise ValueError("Changed gate coordinates or cap")
                if prev[4] == after[4]:
                    continue
                subject, t, env = prev[:3]
                s = old.subjects[subject]
                entry = json.loads(prev[4])
                if named:
                    v = "default" if s.shelf == "same" else s.shelf
                    wanted.remove((s.identity_key, v, t, ENVIRONMENTS[env]))
                    for lv, tests in entry["evidence"]:
                        for test in tests:
                            for name, variant, level, _, label, fix in report["named_changes"]:
                                if (s.identity_key, v, lv, test["predicate"]) == (
                                    name,
                                    variant,
                                    level,
                                    label,
                                ):
                                    test["independent"] = fix["independent"]
                else:
                    wanted.remove((s.key, t, ENVIRONMENTS[env]))
                    for side in ("before_votes", "after_votes"):
                        if entry[side].pop("连续签收") != 1:
                            raise ValueError("Unexpected original vote")
                if entry != json.loads(after[4]):
                    raise ValueError(("Unexpected gate edits", s.key, t, env))
        if wanted:
            raise ValueError(("Missing evidence updates", wanted))
    return child["version"]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--base", type=Path, default=PUBLIC / "local" / PARENT)
    parser.add_argument("--stage", type=Path)
    parser.add_argument("--export", action="store_true")
    parser.add_argument(
        "--verify-public", action="store_true", help="compare both releases from a clean checkout"
    )
    args = parser.parse_args()
    if args.export:
        if sha(args.base / "release.json") != FINGERPRINT:
            raise ValueError("Unverified edition")
        data = extract(args.base)
        audit(data)
        atomic_bytes(INPUTS, gzip.compress(packed(data).encode(), mtime=0))
    report = audit(json.loads(gzip.decompress(INPUTS.read_bytes())))
    print(report["checked"], len(report["level_changes"]), len(report["named_changes"]), flush=True)
    if args.stage:
        print(correct(args.stage, args.base))
    if args.verify_public:
        print("Verified", verify_public())


if __name__ == "__main__":
    main()
