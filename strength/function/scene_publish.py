"""Install paired scene confirmations on a detached, verified parent release."""

from collections import Counter
from contextlib import closing, ExitStack
from pathlib import Path
import argparse, gzip, hashlib, json, os, shutil, sqlite3
from .core import REF, FIXED, packed, sha, ROOT
from .scene_remeasure import PARENT, BASE, tasks, digest
from .scene_revision import VERSION, RECEIPT
from .store import FunctionStore
from .gates import functional
from .damage_gates import award
from strength.storage import PUBLIC, write_json
from strength.revisions import load

SOURCE = 9261205
RAW = PUBLIC / "corrections" / "scene-20261205" / "confirmed.json.gz"
PREDICATES = {3: ("控场与战场分隔", "魔法反制与解除"), 4: ("第二个独立岗位",)}
META = (
    "function.sqlite3",
    "function-current.sqlite3",
    "function-builds.sqlite3",
    "function-damage-gates.sqlite3",
    "function-13-base-gates.sqlite3",
    "function-regional-peers.sqlite3",
)
SHARDS = tuple(f"function-l{i:02}.sqlite3" for i in range(11, 21))
MF = PUBLIC / "releases" / PARENT / "release.json"


def checked(raw):
    plan, records = json.loads(gzip.decompress(raw.read_bytes()))
    if (
        plan["manifest"] != sha(MF)
        or plan["parent"] != PARENT
        or plan["program"] != sha(Path(__file__).with_name("scene_remeasure.py"))
        or plan["module"] != sha(Path(__file__).with_name("scene_revision.py"))
    ):
        raise ValueError("The measured program does not match these sources")
    wanted = set(tasks())
    for rec in records:
        lv, co, who, e, v = rec["task"]
        wanted.remove(tuple(rec["task"]))
        if rec["n"] != (512 if co else 2048) or rec["version"] != VERSION:
            raise ValueError(rec["task"])
        for job, prior, before, after, _, _, costs in rec["rows"]:
            if job["seed"] == job["train"] or not all(0 <= x <= 1 for x in after[: len(prior)]):
                raise ValueError(job)
            resolved = sum(costs.get(x, 0) for x in ("onTarget", "similar", "offTarget"))
            paid = sum(v for k, v in costs.items() if k.startswith("Teleport/"))
            if abs(resolved - paid) > 1e-9:
                raise ValueError("Unresolved Teleport roll")
            error = max(abs(x - y) for x, y in zip(prior, before, strict=True))
            if error > 1e-8:
                raise ValueError(("unexplained pre-replay difference", rec["task"], job))
    if wanted:
        raise ValueError(("missing replay", len(wanted)))
    return records


def update_named(db, record):
    lv, _, name, _, variant = record["task"]
    key = name, variant, lv
    payload = db.execute(
        "select scene from build where identity=? and variant=? and level=?", key
    ).fetchone()[0]
    data = json.loads(gzip.decompress(payload))
    index = {tuple(row[:-1]): row[-1]["candidate"] for row in data["absolute"]}
    for j, (job, prior, before, after, _, policy, cost) in enumerate(record["rows"]):
        if job["kind"] == "field":
            k = ("field", job["task"], job["branch"], 0, j % 2)
        else:
            k = ("day", 18, int(job["team"] == "bard"), j % 2)
        entry = index[k]
        if entry["mean"][: len(prior)] != prior:
            raise ValueError((key, k))
        entry["mean"][: len(after)] = after
        entry.update(policy=policy, costs=cost)
    data["revision"] = {"before": data["input_sha"], "program": record["program"], "inputs": record["input"]}
    data["input_sha"] = digest(data["revision"])
    blob = gzip.compress(packed(data).encode(), mtime=0)
    db.execute(
        "update build set scene=?,scene_receipt=? where identity=? and variant=? and level=?",
        (blob, hashlib.sha256(blob).hexdigest(), *key),
    )
    return key, data["input_sha"]


def detached(stage, files):
    for name in files:
        q = stage / name
        tmp = q.with_suffix(q.suffix + ".scene-copy")
        if not q.is_file() or tmp.exists():
            raise ValueError(q)
        shutil.copyfile(q, tmp)
        os.replace(tmp, q)


def install(stage, raw):
    records = checked(raw)
    detached(stage, (*META, *SHARDS))
    activity = Counter()
    drift = Counter()
    costs = Counter()
    named = {}
    with ExitStack() as stack:

        def edit(path):
            db = stack.enter_context(closing(sqlite3.connect(stage / path)))
            stack.enter_context(db)
            return db

        meta = edit("function.sqlite3")
        current = edit("function-current.sqlite3")
        builds = edit("function-builds.sqlite3")
        meta.execute(
            "insert into evidence values(?,?,?,?,?)",
            (SOURCE, VERSION, raw.resolve().relative_to(ROOT).as_posix(), sha(raw), "sealed"),
        )
        actors = {x[1]: x[0] for x in meta.execute("select id,name from actor")}
        shards = {lv: edit(f"function-l{lv:02}.sqlite3") for lv in range(11, 21)}
        for rec in records:
            lv, co, k, en, variant = rec["task"]
            if rec["errors"]:
                drift[k.split("/")[0]] += 1
            if variant:
                key, sig = update_named(builds, rec)
                named[key] = sig
                continue
            db = shards[lv]
            who = actors[k]
            for j, (job, prior, before, after, previous_policy, policy, cost) in enumerate(rec["rows"]):
                if isinstance(policy, dict):
                    if len(set(policy.values())) != 1:
                        raise ValueError(("separate paid policies require separate storage", rec["task"]))
                    policy = next(iter(policy.values()))
                costs.update(cost)
                di = job["task"]
                rep = j % 2
                if di == 18:
                    team = int(job["team"] == "bard")
                    params = (co, who, lv, en, di, team, rep)
                    old = db.execute(
                        "select success,margin from day where cohort=? and actor=? and lv=? and env=? and di=? and team=? and rep=? and mode=0",
                        params,
                    ).fetchone()
                    if k in (REF, FIXED):
                        if abs(after[0] - prior[0]) > 1e-10:
                            raise ValueError(("unexpected reference change", rec["task"]))
                        continue
                    ref = old[0] - old[1] / 100
                    now = (
                        current.execute(
                            "update day_result set metrics=?,policy=? where who=? and lv=? and di=? and team=? and rep=?",
                            (packed(after), policy, k, lv, di, team, rep),
                        )
                        if not en and co == 0
                        else None
                    )
                    if not now or now.rowcount == 0:
                        if abs(old[0] - prior[0]) > 1e-9:
                            raise ValueError(("wrong baseline", rec["task"]))
                        q = db.execute(
                            "update day set success=?,combat=?,civil=?,primary_rate=?,secondary_rate=?,both_rate=?,rests=?,spent=?,policy=?,margin=?,source=? where cohort=? and actor=? and lv=? and env=? and di=? and team=? and rep=? and mode=0",
                            (*after, policy, 100 * (after[0] - ref), SOURCE, *params),
                        )
                        if q.rowcount != 1:
                            raise ValueError(rec["task"])
                else:
                    branch = job["branch"]
                    col = "ab"[rep]
                    coord = (co, who, lv, en, di, branch)
                    overlay = current.execute(
                        "select 1 from field_result where who=? and lv=? and job=? and branch=? and locked=0",
                        (k, lv, di, branch),
                    ).fetchone()
                    if (
                        overlay
                        and not en
                        and co in (0, 1)
                        and (co == 0)
                        == bool(meta.execute("select official from actor where id=?", (who,)).fetchone()[0])
                    ):
                        q = current.execute(
                            f"update field_result set {col}=?,policy=? where who=? and lv=? and job=? and branch=? and locked=0",
                            (after[0], policy, k, lv, di, branch),
                        )
                    else:
                        q = db.execute(
                            f"update field set {col}=?,policy=?,source=? where cohort=? and actor=? and lv=? and env=? and job=? and branch=? and locked=0 and mode=0",
                            (after[0], policy, SOURCE, *coord),
                        )
                    if q.rowcount != 1:
                        raise ValueError((rec["task"], job))
                activity[str(di)] += 1
        region = edit("function-regional-peers.sqlite3")
        for lv, env, blob in list(
            region.execute("select level,env,original from roster where level between 11 and 16")
        ):
            area = meta.execute("select id from env where name=?", (env,)).fetchone()[0]
            data = json.loads(gzip.decompress(blob))
            for row in data["field"]:
                k, i, j, h, both = row
                if (i, j, h) not in ((7, 0, 0), (8, 1, 0), (10, 1, 0)):
                    continue
                value = (
                    shards[lv]
                    .execute(
                        "select a,b from field where cohort=1 and actor=? and lv=? and env=? and job=? and branch=? and locked=0 and mode=0",
                        (actors[k], lv, area, i, j),
                    )
                    .fetchone()
                )
                if value:
                    row[-1] = list(value)
            body = gzip.compress(packed(data).encode(), mtime=0)
            region.execute(
                "update roster set original=?,original_sha=? where level=? and env=?",
                (body, hashlib.sha256(body).hexdigest(), lv, env),
            )
    note = load(BASE / "function-builds-verification.json")
    for x in note["evidence"]:
        if tuple(x[:3]) in named:
            x[4] = named[tuple(x[:3])]
    note.update(sha256=sha(stage / "function-builds.sqlite3"), scene_revision=sha(raw))
    write_json(stage / "function-builds-verification.json", note)
    report = {
        "version": VERSION,
        "tasks": len(records),
        "named": len(named),
        "calculated": dict(activity),
        "nonidentical_prior": dict(drift),
        "costs": dict(costs),
        "source": sha(raw),
        "parent": PARENT,
        "parent_manifest": sha(MF),
    }
    write_json(stage / RECEIPT, report)
    return report


def qualifications(stage, *, base=BASE, predicates=PREDICATES, start=11, source=SOURCE, version=VERSION):
    """Re-evaluate the predicates that read the changed actions, including runner-up seats."""
    from .core import tier
    from strength.scope import public_keys
    from strength.scoring import Scores

    active = public_keys(base)
    ids = {
        k: s for k, s in Scores(base).by_key.items() if s.identity_key in active and s.level_limit >= start
    }
    counts = Counter()
    changes = []
    proof = []
    diffs = []

    def decide(a, b, p):
        if not p:
            return a["passed"]
        direct = (1 - p) * a["direct"] + p * b["direct"]
        bridge = (1 - p) * a["bridge"] + p * b["bridge"]
        return bool(
            a["prereq"]
            and b["prereq"]
            and (
                direct + 1e-9 >= a["threshold"]
                or a["passed"]
                and b["passed"]
                and bridge + 1e-9 >= a["secondary_threshold"]
            )
        )

    def level(f, key, lv):
        local, share = f._region(key, lv)
        std = {q["predicate"]: q for q in functional(f, key, lv, mode=2)}
        geo = {q["predicate"]: q for q in functional(f, key, lv, local, mode=2)} if share else std
        return std, geo, share

    with FunctionStore(base) as before, FunctionStore(stage) as after:
        for lv in range(start, 21):
            t = tier(lv)
            lab = predicates[t]
            for k, s in ids.items():
                if lv > s.level_limit:
                    continue
                left, right = level(before, k, lv), level(after, k, lv)
                for pred in lab:
                    b = right[0][pred]
                    proof.append((k, lv, pred, left[0][pred], b))
                    for env in ("standard", "setting"):

                        def ok(row):
                            p = row[2] if env == "setting" else 0.0
                            c, d = row[0][pred], row[1][pred]
                            if pred == "第二个独立岗位":
                                return c["passed"] and (not p or d["passed"])
                            return decide(c, d, p)

                        old, new = ok(left), ok(right)
                        counts[k, t, env, pred, "old"] += int(old)
                        counts[k, t, env, pred, "new"] += int(new)
                        if old != new:
                            diffs.append((k, lv, env, pred, old, new))
            print("qualifications", lv, len(proof), len(diffs), flush=True)
    mismatches = []
    with ExitStack() as clients:

        def edit(name):
            return clients.enter_context(clients.enter_context(closing(sqlite3.connect(stage / name))))

        full = edit("function-damage-gates.sqlite3")
        core = edit("function-13-base-gates.sqlite3")
        cur = edit("function-current.sqlite3")
        shards = {lv: edit(f"function-l{lv:02}.sqlite3") for lv in range(start, 21)}
        with FunctionStore(base) as f:
            for k, lv, pred, prior, b in proof:
                # Preserve the signed level witness when none of its inputs
                # moved. Old cohorts can disagree on the independent check.
                if all(
                    prior[field] == b[field]
                    for field in ("direct", "bridge", "prereq", "passed", "independent")
                ):
                    continue
                cur.execute(
                    "update gate_level set record=? where who=? and lv=? and predicate=?",
                    (packed(b), k, lv, pred),
                )
                co = f._cohort(k, lv)
                actor = f.names[k]["id"]
                shards[lv].execute(
                    "update gate set direct=?,bridge=?,prereq=?,passed=?,source=? where cohort=? and actor=? and lv=? and env=0 and predicate=?",
                    (
                        b["direct"],
                        b["bridge"],
                        int(b["prereq"]),
                        int(b["passed"]),
                        source,
                        co,
                        actor,
                        lv,
                        pred,
                    ),
                )
        for k, t, env, cap, record in full.execute(
            "select * from gate_tier where tier>=?", (tier(start),)
        ).fetchall():
            if k not in ids:
                continue
            data = json.loads(record)
            votes = data["after_votes"].copy()
            parent = data.get("after_inherited_parent")
            actual = parent or k
            zone = "standard" if parent else env
            changed = False
            for pred in predicates[t]:
                n0 = counts[actual, t, zone, pred, "old"]
                n1 = counts[actual, t, zone, pred, "new"]
                if n0 != votes.get(pred, 0):
                    mismatches.append([k, t, env, pred, n0, n1, votes.get(pred, 0)])
                if n0 == n1:
                    continue
                if votes.get(pred, 0) != n0:
                    raise ValueError(("different changed qualification", mismatches[-1]))
                if n1:
                    votes[pred] = n1
                else:
                    votes.pop(pred, None)
                changed = True
            if not changed:
                continue
            nlv = sum(tier(l) == t for l in range(1, ids[k].level_limit + 1))
            winners = {key for key, n in votes.items() if n > nlv / 2}
            newcap = award(winners)
            data.update(after_votes=votes, after=sorted(winners), scene_revision=version)
            for dest in (full, core):
                dest.execute(
                    "update gate_tier set cap_start_score=?,record=? where who=? and tier=? and environment=?",
                    (newcap, packed(data), k, t, env),
                )
            prior = cur.execute(
                "select record from gate_tier where who=? and tier=? and environment=?", (k, t, env)
            ).fetchone()
            if prior:
                rec = json.loads(prior[0])
                rec["after"].update(witnesses=sorted(winners), votes=votes, cap_start_score=newcap)
                cur.execute(
                    "update gate_tier set cap_start_score=?,record=? where who=? and tier=? and environment=?",
                    (newcap, packed(rec), k, t, env),
                )
            changes.append([k, t, env, cap, newcap])
    return {
        "checked_predicates": len(proof),
        "changed_level_votes": diffs,
        "vote_updates": changes,
        "unaffected_prior_vote_differences": mismatches,
    }


def finalize(
    stage,
    proof,
    raw=RAW,
    *,
    physical=None,
    base=BASE,
    mf=MF,
    receipt_file=RECEIPT,
    version=VERSION,
    shards=SHARDS,
    all_tiers=False,
):
    from strength.scope import public_keys
    from strength.scoring import Scores
    from strength import build_careers
    from . import named_gates

    report = load(stage / receipt_file)
    report["qualification"] = proof
    if report["source"] != sha(raw):
        raise ValueError("scene confirmations changed")
    write_json(stage / receipt_file, report)
    current_hash = sha(stage / "function-current.sqlite3")
    rec = load(base / "function-current-verification.json")
    key = "route_revision" if all_tiers else "scene_revision"
    rec.update(sha256=current_hash)
    rec[key] = report
    rec["evidence_hashes"][raw.relative_to(ROOT).as_posix()] = sha(raw)
    write_json(stage / "function-current-verification.json", rec)
    verify_sha = sha(stage / "function-current-verification.json")
    for name in (
        "function-13-base-gates.json",
        "function-damage-gates.json",
        "function-damage-gates-migration.json",
    ):
        note = load(base / name)
        note.update(
            function_current_sha256=current_hash,
            function_verification_sha256=verify_sha,
            **{key: sha(stage / receipt_file)},
        )
        if "gate_db_sha256" in note:
            note["gate_db_sha256"] = sha(stage / name.replace(".json", ".sqlite3"))
        write_json(stage / name, note)
    scc = load(base / "function-counterfactual.json")
    scc["current_budget_overlay"]["root_function_sha256"] = current_hash
    scc[key] = {
        "version": version,
        "measured": "standard rules with actual setting weights",
        "off": "previous controlled edition, replay required for revised scenes",
    }
    write_json(stage / "function-counterfactual.json", scc)
    print("rebuilding named qualifications", flush=True)
    physical = physical or stage
    for name in ("damage-build-results.sqlite3", "damage-build-cards.sqlite3"):
        if sha(physical / name) != load(mf)["files"][name]["sha256"]:
            raise ValueError(("Named damage input belongs to another edition", name))
    named_gates.build(stage, physical)
    print("projecting named portfolios", flush=True)
    build_careers.build(stage, build_dir=physical)
    manifest = load(base / "function-manifest.json")
    manifest["current_verification"] = verify_sha
    manifest["evidence_files"][receipt_file] = sha(stage / receipt_file)
    for group in ["files", "evidence_files"]:
        for name in list(manifest[group]):
            manifest[group][name] = sha(stage / name)
    write_json(stage / "function-manifest.json", manifest)
    if all_tiers:
        from strength.aspect_tables import functional_view

        functional_view(stage)
        manifest["files"]["function-class-facets.sqlite3"] = sha(stage / "function-class-facets.sqlite3")
        write_json(stage / "function-manifest.json", manifest)
        facets = load(stage / "function-class-facets.json")
        facets["sources"]["function_manifest_sha256"] = sha(stage / "function-manifest.json")
        write_json(stage / "function-class-facets.json", facets)
    else:
        facets = load(base / "function-class-facets.json")
        facets["sources"].update(
            function_manifest_sha256=sha(stage / "function-manifest.json"),
            current_function_sha256=current_hash,
        )
        facets["unchanged_controlled_panels_for_scene_revision"] = sha(stage / receipt_file)
        write_json(stage / "function-class-facets.json", facets)
    bank = Scores(base)
    active = public_keys(base)
    targets = []
    for k, s in bank.by_key.items():
        if all_tiers and s.identity_key in active:
            from .core import tier

            targets.extend(
                (k, t, env) for t in range(1, tier(s.level_limit) + 1) for env in ("standard", "setting")
            )
            continue
        if s.identity_key not in active or s.level_limit < 11:
            continue
        for t in (3, 4):
            if (
                t == 4
                and s.class_name != "Artificer"
                and not any(z[0] == k and z[1] == t for z in proof["vote_updates"])
            ):
                continue
            targets.extend((k, t, env) for env in ("standard", "setting"))
    revised = {}
    parent = load(mf)["files"]
    for name in (
        *META,
        *shards,
        receipt_file,
        "function-build-gates.sqlite3",
        "function-class-facets.json",
        "function-class-facets.sqlite3",
        "function-manifest.json",
        "build-score-ready.json",
        "build-score-basis.sqlite3",
        "build-roster.sqlite3",
        *manifest["evidence_files"],
    ):
        file = stage / name
        prev = parent.get(name, {}).get("sha256")
        measured = sha(file)
        if prev != measured:
            revised[name] = {"before": prev, "after": measured, "bytes": file.stat().st_size}
    receipt = {
        **report,
        "complete": True,
        "replacements": revised,
        "affected_score_coordinates": sorted(targets),
    }
    write_json(stage / "scene-update.json", receipt)
    return receipt


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("stage", type=Path)
    parser.add_argument("--raw", type=Path, default=RAW)
    args = parser.parse_args()
    stage = args.stage.resolve()
    if (stage / "release.json").exists() or stage.is_relative_to(PUBLIC.resolve()):
        raise ValueError("Unpublished staging directory required")
    for name, r in load(MF)["files"].items():
        if not (stage / name).is_file() or (name in (*META, *SHARDS) and sha(stage / name) != r["sha256"]):
            raise ValueError(("Expected exact parent", name))
    install(stage, args.raw.resolve())
    proof = qualifications(stage)
    receipt = finalize(stage, proof, args.raw.resolve())
    print("scene receipt", len(receipt["affected_score_coordinates"]))


if __name__ == "__main__":
    main()
