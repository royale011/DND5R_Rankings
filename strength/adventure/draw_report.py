"""Audit complete paired replays. Compare the same job, not the next call to a generator."""

import argparse
import json
from collections import Counter, defaultdict
from hashlib import sha256
from itertools import product
from pathlib import Path

from . import aftermath_evidence as old
from . import aftermath_scores as scores
from . import draw_controls as controls
from . import draw_trials as plan
from . import draw_watch as watch
from . import grid_policy as grid
from .decision_trials import table
from .field_profiles import require
from .live_pilot import HERE, ROOT, sha, write
from .validation import digest, encode, verify_bundle

PUBLIC = ROOT / "docs/work-notes/adventure-policy-evidence/draws-20261215"
LABELS = ("day", "mode", "plan", "secondSeat", "sample")
NAMED = {
    "action",
    "death",
    "save",
    "player",
    "reaction",
    "dragon",
    "chain",
    "word",
    "touch",
    "medicine",
    "burst",
    "recovery",
    "burn",
    "building",
    "hurt",
}
COMMON = ("original", "fresh")


def source(work, day):
    root = work / day
    meta = plan.contract(day, False)
    require(
        (root / "plan.json").read_bytes() == encode(meta)
        and all((root / k).read_bytes() == b for k, b in plan.scripts().items()),
        "wrong study",
    )
    versions = json.loads((root / "programs.json").read_bytes())
    for *_, key in versions:
        verify_bundle(work / "bases" / plan.edition.parent.BASES[day][0] / key, key)
    refs = {tuple(k): v for *k, v in versions}
    seal = json.loads((root / "complete.json").read_bytes())
    require(seal["plan"] == digest(meta), "changed registration")
    rows = []
    for (q, arm), pin in zip(
        product(plan.inputs(day), plan.ARMS), seal["runs"], strict=True
    ):
        row = plan.old.load(root / (digest({**q, "arm": arm}) + ".json.gz"))
        require(
            plan.read(q, arm, row, refs[plan.address(q)]) == pin, "changed observation"
        )
        rows.append(row)
    hist = old.condense(day, rows)
    return versions, hist, rows


def pack(day, versions, hist, rows):
    # Deduplicate immutable values. A reader recreates independent occurrences.
    objects = {}

    def ref(x):
        return objects.setdefault(encode(x), len(objects))

    paths = []
    for row in rows:
        r = row["observation"]
        record = {}
        for k, v in sorted(r.items()):
            if k == "words":
                record[k] = [[ref(key), ref(faces)] for key, faces in v]
            elif k in old.STREAMS:
                record[k] = [ref(x) for x in v]
            else:
                record[k] = ref(v)
        paths.append(encode([row["input"], row["edition"], record]))
    result = {
        day + "-index.jsonl": b"\n".join(paths) + b"\n",
        day + "-inputs.json": encode([versions, hist, plan.contract(day, False)]),
    }
    data = list(objects)
    for i in range(0, len(data), 60000):
        result[f"{day}-objects-{i//60000:02}.jsonl"] = (
            b"\n".join(data[i : i + 60000]) + b"\n"
        )
    return result


def restore(folder, day):
    versions, hist, label = json.loads((folder / (day + "-inputs.json")).read_bytes())
    require(label == plan.contract(day, False), "changed protocol")
    data = []
    for i, p in enumerate(sorted(folder.glob(day + "-objects-*.jsonl"))):
        require(p.name == f"{day}-objects-{i:02}.jsonl", "unbound block")
        data.extend(p.read_bytes().splitlines())

    def read(i):
        require(type(i) is int and 0 <= i < len(data), "bad reference")
        return json.loads(data[i])

    rows = []
    for line in (folder / (day + "-index.jsonl")).read_bytes().splitlines():
        q, version, record = json.loads(line)
        obs = {}
        for k, v in record.items():
            if k == "words":
                obs[k] = [[read(a), read(b)] for a, b in v]
            elif k in old.STREAMS:
                obs[k] = list(map(read, v))
            else:
                obs[k] = read(v)
        rows.append(
            {"input": q, "edition": version, "observation": obs, "rankEligible": False}
        )
    return versions, hist, rows


def verify_words(q, arm, words):
    discard = 0
    keys = {}
    for parts, values in words:
        key = tuple(parts)
        require(
            key not in keys
            and len(key) >= 5
            and key[0] in ("entry", "encounter", "turn", "round", "round-end")
            and type(key[1]) is int
            and key[1] >= 0
            and 0 <= key[3] < 5
            and key[4] in NAMED | {"other", "discard"}
            and values
            and all(type(u) is int and 0 <= u < 2**32 for u in values),
            "malformed draw",
        )
        if key[4] == "discard":
            require(
                key[0] == "turn" and key[3] == 0 and len(values) == 1, "bad control"
            )
            discard += 1
        if arm in ("separate", "placebo") and key[0] != "entry":
            basis = encode(parts).decode()
            for i, n in enumerate(values):
                raw = encode(["adventure/draw-v1", q["day"], q["seed"], basis, i])
                require(
                    n == int.from_bytes(sha256(raw).digest()[:4], "little"),
                    "wrong job draw",
                )
        keys[key] = values
    require(discard == int(arm in ("shift", "placebo")), "wrong control count")
    return {k: v for k, v in keys.items() if k[4] != "discard"}


def geometry(day, versions, hist, rows):
    refs = {tuple(k): v for *k, v in versions}
    require(
        len(versions) == len(refs)
        and set(refs) == {plan.address(q) for q in plan.inputs(day)},
        "wrong programme set",
    )
    pairs = {m: {} for m in grid.MODES}
    for (q, arm), row in zip(product(plan.inputs(day), plan.ARMS), rows, strict=True):
        plan.read(q, arm, row, refs[plan.address(q)])
        k = q["plan"], q["control"], q["seed"], arm
        require(k not in pairs[q["mode"]], "duplicate pair")
        pairs[q["mode"]][k] = {**row["observation"], "request": q}
    sets = {m: {**v, ("coverage",): (hist[m], v)} for m, v in pairs.items()}
    return grid.choose(sets, old.inspect)


def facts(day, q, r):
    code, stats, life = scores.observation(q, r)
    flags = (
        ("north", "south", "preserved", "reported")
        if day == "2A"
        else ("dragonAliveFree", "fieldClear", "delivered")
    )
    return {
        "result": tuple(int(stats[k]) for k in flags),
        "safe": stats["partySafe"],
        "dead": stats["dead"],
        "open": stats["unresolved"],
        "code": code,
        "paused": bool(r["gap"] or r.get("paused")),
        "health": life["survival"],
    }


def job_delta(a, b):
    shared = {k for k in a.keys() & b.keys() if k[4] in NAMED}
    return len(shared), sum(a[k][0] != b[k][0] for k in shared)


def compare(day, rows, decision, tables):
    # Reuse whole predecessor outcomes only to verify the old arm.
    originals = {
        digest(r["input"]): r["observation"] for r in old.decode_rows(old.PUBLIC, day)
    }
    index = iter(rows)
    paired = {}
    confirmed = 0
    for q in plan.inputs(day):
        group = {a: next(index)["observation"] for a in plan.ARMS}
        w = {a: verify_words(q, a, x["words"]) for a, x in group.items()}

        def except_words(x):
            return {k: v for k, v in x.items() if k != "words"}

        require(
            w["separate"] == w["placebo"]
            and except_words(group["separate"]) == except_words(group["placebo"]),
            "unused draw reached a real event",
        )
        if q["mode"] in decision["quarantined"]:
            continue
        incoming = tuple(item["begin"] for item in group.values())
        require(all(item == incoming[0] for item in incoming), "changed roster")
        before = group["shared"]
        reference = originals.get(digest({k: v for k, v in q.items() if k != "block"}))
        if reference:
            fields = set(reference) - {"geometry", "prior"}
            require(all(reference[k] == before[k] for k in fields), "original changed")
            confirmed += 1
        condition = COMMON[int(q["block"] >= 2)]
        tag = (
            day,
            q["mode"],
            q["plan"],
            "Ref" if q["control"] else "Cleric",
            condition,
        )
        x = {k: facts(day, q, r) for k, r in group.items()}
        for arm in plan.ARMS:
            r = group[arm]
            m = x[arm]
            tables["cases"].append(
                [
                    *tag,
                    q["seed"],
                    arm,
                    m["code"],
                    int(m["safe"]),
                    m["dead"],
                    m["open"],
                    int(m["paused"]),
                    "|".join(map(str, m["result"])),
                    *m["health"],
                    r["now"],
                    r["tape"],
                ]
            )
        for a, b in [("shared", "shift"), ("separate", "placebo")]:
            u, v = x[a], x[b]
            comparable = not (u["paused"] or v["paused"])
            total, diff = job_delta(w[a], w[b])
            tables["checks"][*tag, a].update(
                runs=1,
                changedTape=int(group[a]["tape"] != group[b]["tape"]),
                changedCrew=int(group[a]["end"] != group[b]["end"]),
                changedDeaths=int(u["dead"] != v["dead"]),
                bothFinal=int(comparable),
                changedGoals=int(comparable and u["result"] != v["result"]),
                changedSafe=int(comparable and u["safe"] != v["safe"]),
                namedPairs=total,
                shifted=diff,
            )
        k = (q["mode"], q["plan"], q["seed"])
        if not q["control"]:
            paired[k] = (w, x)
        else:
            prev, z = paired.pop(k)
            for a, b in [("shared", "shift"), ("separate", "placebo")]:
                total, diff = job_delta(prev[a], w[a])
                require(not diff or a == "shared", "mismatched actor experiment")

                def net(arm, z=z, x=x):
                    return tuple(
                        i - j
                        for i, j in zip(z[arm]["result"], x[arm]["result"], strict=True)
                    )

                finished = not any(
                    item[arm]["paused"] for arm in (a, b) for item in (z, x)
                )
                tables["roles"][day, q["mode"], q["plan"], condition, a].update(
                    pairs=1,
                    named=total,
                    shifted=diff,
                    changedAny=int(diff > 0),
                    fullyObserved=int(finished),
                    changedGoalNet=int(finished and net(a) != net(b)),
                    changedDeathNet=int(
                        z[a]["dead"] - x[a]["dead"] != z[b]["dead"] - x[b]["dead"]
                    ),
                )
    require(not paired and confirmed, "missing reference checks")
    return confirmed


def grouped(labels, groups):
    keys = list(next(iter(groups.values())))
    require(all(set(g) == set(keys) for g in groups.values()), "different indicators")
    return table(
        [
            [*labels, *keys],
            *[[*k, *[v[key] for key in keys]] for k, v in sorted(groups.items())],
        ]
    )


def render(activity, census, social, ward):
    data = {
        **controls.census(census),
        **controls.social_results(social),
        "watch.json": encode(ward),
    }
    meta = {"rankEligible": False, "watch": watch.verify(ward), "days": {}}
    tables = {
        "checks": defaultdict(Counter),
        "roles": defaultdict(Counter),
        "cases": [
            [
                *LABELS,
                "seed",
                "arm",
                "end",
                "allSafe",
                "dead",
                "unresolved",
                "paused",
                "goals",
                "survivalLow",
                "survivalHigh",
                "until",
                "audit",
            ]
        ],
    }
    for day in ("4A", "2A"):
        versions, hist, rows = activity(day)
        decision = geometry(day, versions, hist, rows)
        confirmed = compare(day, rows, decision, tables)
        data.update(pack(day, versions, hist, rows))
        meta["days"][day] = {
            "decision": decision,
            "prior": confirmed,
            "runs": len(rows),
            "measurements": {
                mode: [
                    sum(row[-1] for row in hist[mode][key])
                    for key in ("ranges", "steps")
                ]
                for mode in grid.MODES
            },
        }
        del rows
    data["checks.csv"] = grouped([*LABELS, "arm"], tables["checks"])
    data["roles.csv"] = grouped(
        ["day", "mode", "plan", "sample", "arm"], tables["roles"]
    )
    data["cases.csv"] = table(tables["cases"])
    sources = [
        "aftermath_audit.py",
        "aftermath_evidence.py",
        "aftermath_follow.py",
        "aftermath_scores.py",
        "draw_controls.py",
        "draw_edition.py",
        "draw_inventory.py",
        "draw_jobs.mjs",
        "draw_observer.mjs",
        "draw_report.py",
        "draw_scopes.mjs",
        "draw_social.mjs",
        "draw_social.py",
        "draw_trials.py",
        "draw_watch.mjs",
        "draw_watch.py",
        "grid_policy.py",
    ]
    meta["code"] = {n: sha((HERE / n).read_bytes()) for n in sources}
    meta["files"] = {n: sha(b) for n, b in data.items()}
    data["summary.json"] = (json.dumps(meta, indent=2, sort_keys=True) + "\n").encode()
    return data


def verify(folder=PUBLIC):
    result = render(
        lambda day: restore(folder, day),
        *[
            json.loads((folder / (k + ".json")).read_bytes())
            for k in ("inventory", "social", "watch")
        ],
    )
    require(
        {f.name for f in folder.iterdir()} == set(result)
        and all((folder / k).read_bytes() == v for k, v in result.items()),
        "different random controls",
    )
    return json.loads(result["summary.json"])


def generate(root, out):
    require(
        not out.exists() and not out.resolve().is_relative_to(ROOT),
        "fresh external report required",
    )
    result = render(
        lambda day: source(root / "dice", day),
        controls.inspect(root / "inventory"),
        controls.social_raw(root / "social-final"),
        watch.raw(root / "ward"),
    )
    for k, v in result.items():
        write(out / k, v)
    return json.loads(result["summary.json"])


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--generate", type=Path, nargs=2)
    p.add_argument("--verify", type=Path, default=PUBLIC)
    args = p.parse_args()
    report = generate(*args.generate) if args.generate else verify(args.verify)
    print(report["days"])
