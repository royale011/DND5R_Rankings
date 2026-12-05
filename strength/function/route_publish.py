"""Validate old and new route confirmations and rebuild their dependent score terms."""

from __future__ import annotations
from collections import Counter, defaultdict
from contextlib import ExitStack, closing
import argparse, gzip, hashlib, json, sqlite3, zlib
from pathlib import Path
from . import route_trials as trials, route_peers, route_controls, route_named
from .core import REF, ROOT, packed, sha
from .store import FunctionStore, unpack, connection
from .scene_remeasure import digest
from .route_revision import VERSION, RECEIPT
from .route_trials import BASE, PARENT
from .scene_publish import META, detached, finalize, qualifications
from .steel import KEY as SMITH
from strength.storage import PUBLIC, atomic_bytes, write_json
from strength.revisions import load, scores

SOURCE = 9261206
RAW = PUBLIC / "corrections" / VERSION / "confirmed.json.gz"
MF = PUBLIC / "releases" / PARENT / "release.json"
SHARDS = tuple(f"function-l{i:02}.sqlite3" for i in range(1, 21))
COMMON = ("社交与交涉", "连续签收", "战役级解题")
PREDICATES = {
    1: COMMON,
    2: (*COMMON, "侦察与情报", "环境探索与操作"),
    3: (*COMMON, "魔法反制与解除"),
    4: (*COMMON, "控场与战场分隔", "魔法反制与解除", "第二个独立岗位"),
}


def read(path):
    return json.loads(gzip.decompress(path.read_bytes()))


def blob(data):
    return gzip.compress(packed(data).encode(), compresslevel=6, mtime=0)


def collect(folder, aux, raw=RAW):
    plan = load(folder / "plan.json")
    records = [read(folder / (digest(t)[:24] + ".gz")) for t in plan["tasks"]]
    bundle = dict(
        plan=plan,
        records=records,
        **{k: read(aux / (k + ".gz")) for k in ("control-old", "control-new", "named", "peers")},
    )
    checked(bundle)
    atomic_bytes(raw, blob(bundle))
    print("confirmed", len(records), sha(raw), flush=True)


def checked(bundle):
    plan = bundle["plan"]
    if (
        plan["parent"] != PARENT
        or plan["manifest"] != sha(MF)
        or plan["tasks"] != list(map(list, trials.tasks()))
    ):
        raise ValueError("Different baseline or incomplete task set")
    for name in ("route_runtime.mjs", "route_revision.py", "route_trials.py", "named_loadout.py"):
        if plan["files"][name] != sha(Path(__file__).with_name(name)):
            raise ValueError(name)
    for task, r in zip(plan["tasks"], bundle["records"], strict=True):
        if r["task"] != task or r["errors"]:
            raise ValueError(task)
        if not r["rows"]:
            if not (task[4] and task[-1] == "day" and r.get("skip") == "no qualifying class level"):
                raise ValueError(task)
            continue
        if r["n"] != (512 if task[1] else 2048) or abs(sum(r["shares"].values()) - 1) > 1e-9:
            raise ValueError(task)
        seen = set()
        for job, prior, before, after, *_ in r["rows"]:
            if job["kind"] != task[-1] or job["train"] == job["seed"] or packed(job) in seen:
                raise ValueError(task)
            seen.add(packed(job))
            if max(abs(x - y) for x, y in zip(prior, before, strict=True)) > 1e-8:
                raise ValueError((task, job))
            if len(after) < len(prior) or not all(0 <= x <= 1 + 1e-9 for x in after[: len(prior)]):
                raise ValueError((task, job))
    with FunctionStore(BASE) as f:
        expected = [
            [k, co, l, i, j]
            for k, co, l, cols in route_controls.tasks(f)
            for i, j in cols
            if i != 10 or l <= 4
        ]
    for flag, name in enumerate(("control-old", "control-new")):
        c = bundle[name]
        if (c["edition"], c["method"], c["after"]) != (PARENT, sha(route_controls.__file__), bool(flag)) or [
            x[:5] for x in c["rows"]
        ] != expected:
            raise ValueError(name)
    for old, new in zip(bundle["control-old"]["rows"], bundle["control-new"]["rows"], strict=True):
        if old[:6] != new[:6] or abs(old[5] - old[6]) > 1e-8 or not 0 <= new[6] <= 1 + 1e-9:
            raise ValueError(old)
    named = bundle["named"]
    if (named["parent"], named["program"]) != (PARENT, sha(route_named.__file__)) or [
        q[:3] for q in named["rows"]
    ] != [
        [k, "default", l]
        for k, lo in [(route_named.RANGED, 6), (route_named.MONK, 11)]
        for l in range(lo, 21)
    ]:
        raise ValueError("named careers")
    with closing(connection(BASE / "function-regional-peers.sqlite3")) as db:
        for t, (q, values, _, _) in zip(route_peers.assignments(db), bundle["peers"], strict=True):
            if list(t) != q or max(abs(x - y) for x, y in zip(t[-2:], values[:2], strict=True)) > 1e-8:
                raise ValueError(t)


def update_builds(db, groups, extra, note):
    by_key = {tuple(q[:3]): q for q in note["evidence"]}
    for key, records in groups.items():
        data = json.loads(
            gzip.decompress(
                db.execute(
                    "select scene from build where identity=? and variant=? and level=?", key
                ).fetchone()[0]
            )
        )
        idx = {tuple(row[:-1]): row[-1]["candidate"] for row in data["absolute"]}
        for r in records:
            for j, (job, prior, _, after, _, policy, cost, choice) in enumerate(r["rows"]):
                t = job["task"]
                coord = (
                    ("field", t, job["branch"], 0, j % 2)
                    if job["kind"] == "field"
                    else ("day", t, int(job["team"] == "bard"), j % 2)
                )
                item = idx[coord]
                if item["mean"][: len(prior)] != prior:
                    raise ValueError((key, coord))
                item["mean"][: len(after)] = after
                item.update(policy=policy, costs=cost, routePolicy=choice)
        data["revision"] = {
            "before": data["input_sha"],
            "routes": [[q["input"], q["program"]] for q in records],
        }
        data["input_sha"] = digest(data["revision"])
        body = blob(data)
        db.execute(
            "update build set scene=?,scene_receipt=? where identity=? and variant=? and level=?",
            (body, hashlib.sha256(body).hexdigest(), *key),
        )
        by_key[key][4] = data["input_sha"]
    for k, v, l, info, after, diff in extra:
        key = k, v, l
        body = blob(after)
        db.execute(
            "update build set controlled=?,controlled_receipt=? where identity=? and variant=? and level=?",
            (body, hashlib.sha256(body).hexdigest(), *key),
        )
        db.execute(
            "update loadout set description=?,receipt=? where identity=? and variant=? and level=?",
            (blob(info), digest(info), *key),
        )
        by_key[key][5] = after["inputs"]


def update_peers(db, shards, actors, envs, paid):
    weighted = {tuple(t[:6]): values[2:] for t, values, *_ in paid}
    changed = 0
    for lv, env, original, source in db.execute("select level,env,original,source from roster").fetchall():
        area = envs[env]
        rows = json.loads(gzip.decompress(original))
        index = {(kind, *row[:-1]): row for kind in ("day", "field") for row in rows[kind]}
        for typ, k, i, b, h, share, x, y, px, py, rx, ry in json.loads(gzip.decompress(source)):
            if not route_peers.selected(lv, typ, k, i, b):
                continue
            key = (1, actors[k], lv, area, i, b)
            if typ == "field":
                pair = (
                    shards[lv]
                    .execute(
                        "select a,b from field where cohort=? and actor=? and lv=? and env=? and job=? and branch=? and locked=0 and mode=0",
                        key,
                    )
                    .fetchone()
                )
                row = index[typ, k, i, b, h]
            else:
                pair = [
                    r[0]
                    for r in shards[lv].execute(
                        "select success from day where cohort=? and actor=? and lv=? and env=? and di=? and team=? and mode=0 order by rep",
                        key,
                    )
                ]
                row = index[typ, k, i, b]
            high = weighted.pop((lv, env, typ, k, i, b)) if share else pair
            both = [(1 - share) * a + share * z for a, z in zip(pair, high, strict=True)]
            new = both if typ == "field" else 50 * ((both[0] - rx) + (both[1] - ry))
            if row[-1] != new:
                row[-1] = new
                changed += 1
        body = blob(rows)
        db.execute(
            "update roster set original=?,original_sha=? where level=? and env=?",
            (body, hashlib.sha256(body).hexdigest(), lv, env),
        )
    if weighted:
        raise ValueError("Unconsumed regional observations")
    return changed


def install(stage, raw=RAW):
    bundle = read(raw)
    checked(bundle)
    if (stage / "release.json").exists() or stage.is_relative_to(PUBLIC.resolve()):
        raise ValueError("Detached working area required")
    for name, entry in load(MF)["files"].items():
        if not (stage / name).is_file() or name in (*META, *SHARDS) and sha(stage / name) != entry["sha256"]:
            raise ValueError(("Expected signed parent", name))
    detached(stage, (*META, *SHARDS))
    counts = Counter()
    changes = Counter()
    groups = defaultdict(list)
    note = load(BASE / "function-builds-verification.json")
    with FunctionStore(BASE) as parent, ExitStack() as stack:

        def edit(path):
            return stack.enter_context(stack.enter_context(closing(sqlite3.connect(stage / path))))

        meta = edit("function.sqlite3")
        current = edit("function-current.sqlite3")
        builds = edit("function-builds.sqlite3")
        meta.execute(
            "insert into evidence values(?,?,?,?,?)",
            (SOURCE, VERSION, raw.relative_to(ROOT).as_posix(), sha(raw), "sealed"),
        )
        prompts = [
            ("field", 9, 0, "协助盟友命中，目标可接近，盟友在协助生效后攻击"),
            ("field", 10, 0, "计时前可原地准备一轮，计时回合抵达且保留主动作"),
            ("field", 11, 0, "三名伤员同在前方 10 尺，三轮内按实际缺口分配治疗"),
            ("field", 11, 1, "从中央出发，伤员在 −45、0、+45 尺，三轮连续计位并逐次扣费"),
            (
                "controlled",
                7,
                3,
                "30 尺内自愿且掌握语言的对象接受双向心灵交流，长休简报告知语种名称。译文申报另验。",
            ),
        ]
        for kind, i, b, text in prompts:
            changed = meta.execute(
                "update proposition set prompt=? where kind=? and idx=? and branch=?", (text, kind, i, b)
            )
            if changed.rowcount != 4:
                raise ValueError(("unknown prompt", kind, i, b))
        actors = {r[1]: r[0] for r in meta.execute("select id,name from actor")}
        shards = {lv: edit(f"function-l{lv:02}.sqlite3") for lv in range(1, 21)}
        for r in bundle["records"]:
            if not r["rows"]:
                continue
            lv, co, k, en, v, kind = r["task"]
            if v:
                groups[k, v, lv].append(r)
            else:
                db = shards[lv]
                overlay = not en and parent.shared_current_budget(k, lv) and co == (0 if k == SMITH else 1)
            for j, (job, prior, _, after, _, policy, cost, choice) in enumerate(r["rows"]):
                i = job["task"]
                rep = j % 2
                key = f"day.{i}" if kind == "day" else f"field.{i}.{job['branch']}"
                counts[key] += 1
                if abs(prior[0] - after[0]) > 1e-9:
                    changes[key] += 1
                if v:
                    continue
                if isinstance(policy, dict):
                    # Distinct per-arm choices are retained in the signed replay.
                    policy = next(iter(policy.values())) if len(set(policy.values())) == 1 else None
                if kind == "day":
                    if k == REF:
                        if abs(prior[0] - after[0]) > 1e-9:
                            raise ValueError(("ordinary day changed", r["task"]))
                        continue
                    team = int(job["team"] == "bard")
                    if overlay:
                        cur = current.execute(
                            "update day_result set metrics=?,policy=? where who=? and lv=? and di=? and team=? and rep=?",
                            (packed(after), policy, k, lv, i, team, rep),
                        )
                    else:
                        params = (co, actors[k], lv, en, i, team, rep)
                        where = "where cohort=? and actor=? and lv=? and env=? and di=? and team=? and rep=? and mode=0"
                        old, margin = db.execute("select success,margin from day " + where, params).fetchone()
                        if abs(old - prior[0]) > 1e-9:
                            raise ValueError((r["task"], job))
                        cur = db.execute(
                            "update day set success=?,combat=?,civil=?,primary_rate=?,secondary_rate=?,both_rate=?,rests=?,spent=?,policy=?,margin=?,source=? "
                            + where,
                            (*after[:8], policy, margin + 100 * (after[0] - old), SOURCE, *params),
                        )
                else:
                    b = job["branch"]
                    col = "ab"[rep]
                    if overlay:
                        cur = current.execute(
                            f"update field_result set {col}=?,policy=? where who=? and lv=? and job=? and branch=? and locked=0",
                            (after[0], policy, k, lv, i, b),
                        )
                    else:
                        cur = db.execute(
                            f"update field set {col}=?,policy=?,source=? where cohort=? and actor=? and lv=? and env=? and job=? and branch=? and locked=0 and mode=0",
                            (after[0], policy, SOURCE, co, actors[k], lv, en, i, b),
                        )
                if cur.rowcount != 1:
                    raise ValueError((r["task"], job))
        for k, co, lv, i, j, prior, new in bundle["control-new"]["rows"]:
            if abs(prior - new) < 1e-9:
                continue
            col = "panel" if i >= 0 else "civil"
            key = (co, actors[k], lv)
            if parent.shared_current_budget(k, lv) and co == (0 if k == SMITH else 1):
                raise ValueError(("controlled overlay", key))
            where = "where cohort=? and actor=? and lv=? and mode=0"
            data = unpack(shards[lv].execute(f"select {col} from controlled " + where, key).fetchone()[0])
            line = data[i] if i >= 0 else data
            if line[j] != prior:
                raise ValueError((k, co, lv, i, j))
            line[j] = new
            shards[lv].execute(
                f"update controlled set {col}=?,source=? " + where,
                (zlib.compress(packed(data).encode()), SOURCE, *key),
            )
            changes[f"{col}.{i}.{j}"] += 1
        update_builds(builds, groups, bundle["named"]["rows"], note)
        regional = update_peers(
            edit("function-regional-peers.sqlite3"), shards, actors, parent.envs, bundle["peers"]
        )
    note.update(sha256=sha(stage / "function-builds.sqlite3"), route_revision=sha(raw))
    write_json(stage / "function-builds-verification.json", note)
    report = dict(
        version=VERSION,
        source=sha(raw),
        parent=PARENT,
        parent_manifest=sha(MF),
        tasks=len(bundle["records"]),
        paired_rows=sum(counts.values()),
        maximum_prior_error=max(
            abs(a - b)
            for record in bundle["records"]
            for row in record["rows"]
            for a, b in zip(row[1], row[2], strict=True)
        ),
        confirmation_trials_per_arm=sum(
            len(record["rows"]) * record.get("n", 0) for record in bundle["records"]
        ),
        named=len(groups),
        calculated=dict(counts),
        changed=dict(changes),
        regional_updates=regional,
        controlled=len(bundle["control-new"]["rows"]),
        paid_regional=len(bundle["peers"]),
        named_controls=len(bundle["named"]["rows"]),
    )
    write_json(stage / RECEIPT, report)
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("stage", type=Path)
    parser.add_argument("--samples", type=Path)
    parser.add_argument("--aux", type=Path)
    args = parser.parse_args()
    stage = args.stage.resolve()
    if args.samples:
        collect(args.samples, args.aux)
    print(install(stage), flush=True)
    proof = qualifications(stage, base=BASE, predicates=PREDICATES, start=1, source=SOURCE, version=VERSION)
    finalize(
        stage,
        proof,
        RAW,
        base=BASE,
        mf=MF,
        receipt_file=RECEIPT,
        version=VERSION,
        shards=SHARDS,
        all_tiers=True,
    )
    print("scoring both environments", flush=True)
    note = scores(stage, PUBLIC, PARENT, stage / "scene-update.json")
    print(note["all_compared_environments"], len(note["changed_environment_scores"]), flush=True)


if __name__ == "__main__":
    main()
