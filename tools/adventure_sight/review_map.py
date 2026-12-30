"""Rebuild tables for guarded movement, cross-encounter fallback and the two profiled runners."""

import hashlib
import json
import lzma
import sys
from collections import Counter
from pathlib import Path

import batch
import bench
import challenge
import crown
import evidence
import flight
import handoff
import invalidate
import last_slot
import publish
import reconcile
import tune

from strength.adventure.chain_catalog import require
from strength.adventure.validation import digest, encode
from strength.storage import ROOT, checksum

HERE = Path(__file__).resolve().parent
DEST = ROOT / "docs/work-notes/sight-20261228"
BEFORE = ROOT / "docs/work-notes/costs-20261228"
PASSES = (
    "cold-{d}-standard",
    "pooled-{d}",
    "opt-{d}",
    "proof-{d}",
    "profile-{d}",
    "faster-{d}",
    "meter-{d}",
)


def compress(data):
    return lzma.compress(encode(data), preset=2)


def scripts():
    return {
        p.name: checksum(p)
        for p in sorted(HERE.iterdir())
        if p.suffix in {".py", ".inc", ".mjs", ".in"}
    }


def gather(j, f):
    catalog = bench.load(f / "catalog.json")
    returns = {}
    times = {}
    for d in bench.DAY:
        folders = [j / t.format(d=d) for t in PASSES]
        times[d] = [bench.load(p / "time.json") for p in folders]
        rows = []
        for ids, h in bench.tasks(d):
            for i in ids:
                b = challenge.raw_equal([batch.file(p, i, h) for p in folders])
                v, geo = evidence.record(json.loads(b), i, h, d, catalog)
                rows.append([*v, geo, hashlib.sha256(b).hexdigest()])
        returns[d] = rows
        print(d, len(rows), flush=True)
    return {
        "arms": returns,
        "runs": times,
        "sources": {
            k: checksum(j / k / "setup.json")
            for k in ("b3", "common", "core1", "h4", "meter")
        },
        "requested": reconcile.unpack(j / "conditional/requests.xz"),
        "spare": bench.load(j / "fixed-turns.json"),
        "crown": {
            m: reconcile.unpack(j / ("c4-" + m) / "packet.xz")
            for m in ("direct", "reuse", "check")
        },
        "rankEligible": False,
    }


def arm(data):
    require(
        not data["rankEligible"]
        and data["sources"]["common"] == tune.PUBLIC
        and data["sources"]["h4"] == invalidate.VERIFIED,
        "bench drift",
    )
    old = reconcile.unpack(BEFORE / "fixed.xz")
    rows = []
    for d in bench.DAY:
        require(data["arms"][d] == old["results"][d], "different per-actor history")
        for i, (stamp, name) in enumerate(zip(data["runs"][d], PASSES, strict=True)):
            require(
                stamp["packs"]
                == data["sources"][
                    ("b3", "common", "core1", "core1", "common", "core1", "meter")[i]
                ]
                and stamp["reverse"] == (i in (1, 3))
                and stamp["kind"] == "mixed"
                and len(stamp["jobs"]) == 16,
                "different program, dispatch or workers",
            )
            r = evidence.duration(stamp, name.format(d=d), flight.select(d, "mixed"), d)
            rows.append({**r, "stats": json.dumps(stamp["stats"], sort_keys=True)})
        stats = data["runs"][d][1]["stats"]
        shadow = data["runs"][d][3]["stats"]
        require(
            stats and all(shadow[k] == a for k, a in stats.items()),
            "re-checked a different set",
        )
        if d == "3A":
            require(shadow["occlusionTest"] > 0, "missing live witness")
    verdict = evidence.board([(r[0], r[1], r[9]) for r in data["arms"]["2A"]])
    return rows, verdict


def counterexamples(raw):
    rows = []
    same = {}
    for side in ("mage", "scout"):
        for leader in (0, 1):
            v = raw[side + str(leader)]
            expected = [
                (i, h)
                for pair, h in handoff.units(side)
                if h[1] == leader
                for i in pair
            ]
            require(
                [(item[0], tuple(item[1])) for item in v] == expected, "missing branch"
            )
            for i, head, target, choice, u, t, actual in v:
                start, goal = tuple(head), tuple(target)
                probe = {
                    "side": side,
                    "anchor": start,
                    "opening": i,
                    "reads": u[3]["read"],
                    "final": True,
                }
                require(
                    invalidate.decision(
                        invalidate.VERIFIED, side, start, goal, probe, opening=i
                    )
                    == choice
                    and u[0] == t[0]
                    and u[-1] == t[-1]
                    and t[2] == actual,
                    "different admission or returned actor",
                )
                if choice == "restore":
                    require(u[1] == t[1] and u[3:] == t[3:], "unsafe continuation")
                else:
                    require(
                        choice == "new-read" and u[3]["read"][0][0] > 9509,
                        "late read not declared",
                    )
                for z in (u, t):
                    p = z[3]["spent"]
                    if not p:
                        require(not z[4], "unexpected expenditure")
                    else:
                        at, actor, rank, b, c, n, enemies = p
                        require(
                            at > 9509
                            and len(z[4]) == 1
                            and z[4][0][:4] == [at, actor, "Fireball", rank]
                            and b - 1 == c >= 0
                            and 3 <= rank <= 6
                            and 5 + rank <= n <= 6 * (5 + rank)
                            and len(enemies) >= 2
                            and all(
                                amount == (n // 2 if passed else n)
                                for who, amount, passed in enemies
                            ),
                            "unpaid or inconsistent volley",
                        )
                a, b = (u, t) if leader == 0 else (t, u)
                key = (side, i, head[0])
                require(
                    same.setdefault(key, [a, b, choice]) == [a, b, choice],
                    "changed when first hand reversed",
                )
                if not leader:
                    rows.append(
                        {
                            "lead": side,
                            "index": i,
                            "seed": a[-1],
                            "wizard": head[0],
                            "path": choice,
                            "changed": a[1] != b[1],
                            "at": a[3]["read"][0][0] if a[3]["read"] else "",
                            "first": a[5][3],
                            "firstUpper": a[5][4],
                            "second": b[5][3],
                            "secondUpper": b[5][4],
                            "firstHp": a[6][0],
                            "secondHp": b[6][0],
                            "rankEligible": False,
                        }
                    )
    require(
        len(rows) == 64
        and len(same) == 64
        and sum(r["changed"] for r in rows) == 2
        and sum(r["path"] == "new-read" for r in rows) == 8,
        "unreviewed gate",
    )
    return rows


def verify_crown(data):
    old = data["direct"]["checked"]
    require(
        len(old) == 2048 and len({digest(q[0]) for q in old}) == 2048, "incomplete 4A"
    )
    items = []
    for kind in ("direct", "reuse", "check"):
        r = data[kind]
        require(
            r["method"] == kind and r["checked"] == old and r["cohort"] == 128,
            "different legacy replay",
        )
        crown.verify(r)
        items.append(
            {
                "arm": kind,
                "n": len(old),
                "elapsed": round(r["seconds"], 5),
                "workers": round(sum(r["jobs"]), 5),
                "hits": r["stats"].get("queueHit", 0),
                "misses": r["stats"].get("queueMiss", 0),
                "rankEligible": False,
            }
        )
    require(data["reuse"]["stats"] == data["check"]["stats"], "queue disagreement")
    return items


def graphs(frames):
    plain = []
    for k, trial in enumerate(frames):
        for d in bench.DAY:
            x = trial[d]
            names = x["functions"]
            require(
                len(set(names)) == len(names) > 50
                and all("/" not in n and "<script" not in n.lower() for n in names),
                "profile labels",
            )
            top = Counter()
            for n, *p in x["paths"]:
                require(
                    type(n) is int
                    and n > 0
                    and p
                    and all(0 <= q < len(names) for q in p),
                    "invalid stack",
                )
                top[names[p[-1]]] += n
            require(top.total() == x["total"] > 10000, "lost samples")
            for name, n in sorted(top.items(), key=lambda q: (-q[1], q[0]))[:30]:
                plain.append(
                    {
                        "day": d,
                        "version": ["pooled", "faster"][k],
                        "symbol": name,
                        "self": n,
                        "samples": top.total(),
                        "share": round(100 * n / top.total(), 4),
                        "rankEligible": False,
                    }
                )
    code = (HERE / "flame.html.in").read_text()
    require(len(frames) == 2 and code.count("__STACKS__") == 1, "flame inputs")
    return code.replace(
        "__STACKS__", encode(frames).decode().replace("<", "\\u003c")
    ).encode(), plain


def derive(raw, frames):
    log, grid = arm(raw)
    last_slot.verify(raw["spare"])
    html, own = graphs(frames)
    return {
        "flame.html": html,
        "slot.json": encode(raw["spare"]),
        "samples.csv": publish.rows(own),
        "wall.csv": publish.rows(log),
        "grid.json": encode(grid),
        "conditions.csv": publish.rows(counterexamples(raw["requested"])),
        "chamber.csv": publish.rows(verify_crown(raw["crown"])),
    }


def store(j, f, out):
    raw = gather(j, f)
    frames = [
        reconcile.unpack(j / (name + "-frames.xz")) for name in ("profile", "faster")
    ]
    files = derive(raw, frames)
    files.update({"paths.xz": compress(frames), "returns.xz": compress(raw)})
    require(not out.exists() or not list(out.iterdir()), "new destination only")
    out.mkdir(parents=True, exist_ok=True)
    for name, b in files.items():
        (out / name).write_bytes(b)
    (out / "manifest.json").write_bytes(
        encode(
            {
                "files": {name: checksum(out / name) for name in files},
                "program": scripts(),
                "prior": checksum(BEFORE / "fixed.xz"),
                "rankEligible": False,
            }
        )
    )
    print("stored", out.name)


def verify(folder):
    r = bench.load(folder / "manifest.json")
    require(
        r["program"] == scripts()
        and not r["rankEligible"]
        and r["prior"] == checksum(BEFORE / "fixed.xz"),
        "unverified edition",
    )
    out = derive(
        reconcile.unpack(folder / "returns.xz"), reconcile.unpack(folder / "paths.xz")
    )
    require(
        set(r["files"]) == set(out) | {"paths.xz", "returns.xz"}
        and all((folder / name).read_bytes() == body for name, body in out.items())
        and all(checksum(folder / n) == v for n, v in r["files"].items()),
        "failed reconstruction",
    )
    print("verified", digest(r))


if __name__ == "__main__":
    if len(sys.argv) == 4:
        store(*map(Path, sys.argv[1:]))
    else:
        verify(Path(sys.argv[1]) if len(sys.argv) > 1 else DEST)
