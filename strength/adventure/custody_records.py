"""Validate simulation ancestry and export only public diagnostic records."""

from collections import defaultdict
from itertools import accumulate

from . import custody_lane as lane
from . import custody_notice as corner
from . import custody_pool as pool
from . import custody_reach as reach
from . import custody_run as core
from . import custody_summary as stats
from . import custody_verify as proof
from . import duty_report as prev
from . import fork_audit as fa
from . import grid_policy as grid
from . import responder_verify as v
from .chain_catalog import require
from .ritual_trials import load
from .validation import digest, verify_bundle

c = core.c
f = core.f


def by_source(x):
    return (
        x["q"]["seed"],
        x["q"].get("d4", 0),
        x["q"].get("lanePlan"),
        x["q"].get("custody"),
        x["q"].get("cuePolicy"),
        x["q"].get("ground"),
        x["q"].get("repeat"),
        x["q"].get("restart"),
        x["q"].get("duty"),
        x["q"].get("chamberSeed"),
    )


def validate(rows):
    paired = {m: {} for m in grid.MODES}
    for x in rows:
        q = x["q"]
        key = q["level"], q["posture"], q["route"], q["driver"], *by_source(x)
        # Independently repeated assignments (e.g. deliver and the same
        # decision made by a full team) must reproduce the same episode.
        before = paired[q["grid"]].setdefault(key, x)
        require(x == before, "different replay of a common opening")
        if x["contact"]:
            proof.clock(x)
        fa.basic(x)
    keys = set.union(*(set(s) for s in paired.values()))
    return grid.choose(
        {
            m: {key: s.get(key) for key in sorted(keys, key=repr)}
            for m, s in paired.items()
        },
        proof.geometry,
    )


def first(row):
    t = v.op(row)
    w = t["interruptions"][0]
    return {
        k: w[k]
        for k in ("by", "seq", "round", "at", "roster", "body", "threats", "prefix")
    } | {"log": t["log"][: w["prefix"]]}


def linked(a, b):
    require(
        a["rankEligible"] is False
        and b["rankEligible"] is False
        and a["road"] == b["road"]
        and a["look"] == b["look"]
        and a["contact"]["party"] == b["contact"]["party"]
        and first(a) == first(b),
        "prior history changed",
    )
    require(a["q"] == dict(b["q"], custody="quiet"), "mixed experiment")
    require(v.wave(a)["asked"] == v.wave(b)["asked"], "unmatched investigator die")


class Check:
    def __init__(self, home, old, root):
        self.home, self.old, self.root = home, old, root
        self.meta = {"geometry": {}, "programs": {}, "batches": {}}
        self.base = prev.public()

    def verify(self, folder, codes):
        actual = load(self.root / folder, "links")
        require(actual == codes, "unmatched " + folder)
        for code in codes.values():
            verify_bundle(self.root / folder / "programs" / code, code)
        self.meta["programs"][folder] = codes

    def batch(self, folder, name, qs):
        rows = load(self.root / folder, name)
        key = folder + "/" + name
        require(
            qs and key not in self.meta["batches"] and [x["q"] for x in rows] == qs,
            "different batch " + key,
        )
        self.meta["batches"][key] = [len(rows), digest(rows)]
        self.meta["geometry"][key] = validate(rows)
        return rows

    def initial(self):
        self.verify("watch", core.install(self.home / "care", self.root / "watch"))
        self.verify("reach", reach.bind(self.home, self.root / "reach"))
        details = []
        for tag, g, k, rows in core.batches(self.home, []):
            baseline = self.batch(
                "watch", tag + "-quiet", [dict(x["q"], custody="quiet") for x in rows]
            )
            targets = []
            for a, b in zip(rows, baseline, strict=True):
                op = dict(v.op(b))
                if op.pop("interruptions"):
                    targets.append(b)
                require(
                    op == v.op(a)
                    and a["crew"] == b["crew"]
                    and a["delivered"] == b["delivered"]
                    and a["cargo"] == b["cargo"],
                    "different starting controls",
                )
            if not targets:
                continue
            details.extend(stats.results(g, x) for x in targets)
            qs = [
                dict(x["q"], custody=mode)
                for x in targets
                for mode in core.POLICIES[1:]
            ]
            group = self.batch("watch", tag + "-cases", qs)
            for i, x in enumerate(group):
                linked(targets[i // (len(core.POLICIES) - 1)], x)
                details.append(stats.results(g, x))
            if g[0] == "split":
                for i, x in enumerate(self.batch("reach", tag, reach.cases(baseline))):
                    linked(targets[i // len(reach.MODES)], x)
                    details.append(stats.results(g, x))
        return details

    def banks(self):
        self.verify("ledge", lane.bank.bind(self.old, self.root / "ledge"))
        self.verify("line", lane.bind(self.root, self.root / "line"))
        self.verify("last", corner.bind(self.root, self.root / "last"))
        traces = []
        last = []
        before = {}
        for tag, g, k, group in lane.bank.runs(self.home, self.old):
            require(
                [len(group), digest(group)] == self.base["batches"]["sight/" + tag],
                "different sight evidence",
            )
            pulls = self.batch(
                "ledge", tag, [dict(x["q"], custody="quiet") for x in group]
            )
            for x, y in zip(group, pulls, strict=True):
                before[tag, digest(x["q"])] = y
        for name, items in lane.combine(self.home, self.old).items():
            qs = [
                dict(x["q"], custody="quiet", lanePlan=t)
                for tag, g, x in items
                for t in lane.PLANS
            ]
            verified = self.batch("line", name, qs)
            open0 = []
            for i, (tag, g, x) in enumerate(items):
                y = before[tag, digest(x["q"])]
                group = verified[i * 4 : i * 4 + 4]
                for label, z in zip(
                    ("previous", "uncosted", *lane.PLANS), [x, y, *group], strict=True
                ):
                    require(
                        z["look"] == x["look"]
                        and x["contact"]["party"] == z["contact"]["party"],
                        "entry changed",
                    )
                    if label == "both" and not v.op(z)["stop"]:
                        open0.append((g, z))
                    traces.append(stats.results(g, z) | {"test": label})
                for left, right in ((0, 1), (2, 3)):
                    a, b = [v.op(group[k]) for k in (left, right)]
                    n = b["extract"][0]["prefix"] if b["extract"] else len(a["log"])
                    require(
                        a["log"][:n] == b["log"][:n] and (b["extract"] or a == b),
                        "premature transfer",
                    )
            if not open0:
                continue
            qs = [
                dict(x["q"], cuePolicy=mode) for _, x in open0 for mode in corner.MODES
            ]
            for i, x in enumerate(self.batch("last", name, qs)):
                g, z = open0[i // len(corner.MODES)]
                op = v.op(x)
                require(
                    z["look"] == x["look"] and z["road"] == x["road"],
                    "different opening",
                )
                for e in op["motion"]:
                    require(
                        e["lit"]
                        and any(
                            t["at"] == e["at"]
                            and t["patient"] == e["patient"]
                            and t["origin"] == e["origin"]
                            for t in op["extract"]
                        ),
                        "unseen movement",
                    )
                    require(
                        proof.board.distance(x["q"]["grid"], e["from"], e["origin"])
                        == 5
                        and proof.board.visible(
                            tuple(e["from"]), tuple(e["origin"]), True
                        ),
                        "impossible stimulus",
                    )
                    if e.get("checked"):
                        require(
                            e["at"] <= e["checked"]
                            and e["rd"] <= e["tried"] <= e["rd"] + 1
                            and any(
                                t["type"] == "wolf-move"
                                and t["at"] == e["checked"]
                                and t["id"] == e["by"]
                                and t["start"] == e["from"]
                                and (e["end"], e["paid"])
                                in zip(
                                    (s["point"] for s in t["path"]),
                                    accumulate(s["step"] for s in t["path"]),
                                    strict=True,
                                )
                                for t in op["log"]
                            ),
                            "unpaid search",
                        )
                last.append(
                    stats.results(g, x)
                    | {
                        "test": x["q"]["cuePolicy"],
                        "saw": len(op["motion"]),
                        "found": sum(bool(e.get("reacquired")) for e in op["motion"]),
                    }
                )
        return traces, last

    def pool(self, controls=True):
        self.verify("pool", pool.bind(self.root, self.root / "pool"))
        requests = pool.main_requests(self.home)
        seats = defaultdict(list)
        for g in f.groups():
            k = "main" if g[2] == "full" else str(g[3])
            for q in f.requests(*g):
                req = dict(q, lanePlan="both", custody="quiet")
                seats[k, digest(req)].append(g)
        data = []
        details = []
        for key, qs in requests.items():
            base = self.batch("pool", "aid-" + key, qs)
            rest = self.batch(
                "pool", "faces-" + key, [q for x in base for q in pool.complement(x)]
            )
            for label, sub in (("aid-", base), ("faces-", rest)):
                work = pool.requests(sub)
                new = (
                    self.batch("pool", label + key + "-reaction", work)
                    if controls and work
                    else []
                )
                child = iter(new)
                for x in sub:
                    wanted = pool.paired(x)
                    linkedRows = [x]
                    if controls and wanted:
                        for _ in pool.ARMS:
                            other = next(child)
                            linked(x, other)
                            linkedRows.append(other)
                    src = dict(x["q"])
                    src.pop("d4", None)
                    group = seats[key, digest(src)]
                    require(group, "unmatched treatment")
                    for y in linkedRows:
                        for g in group:
                            row = stats.results(g, y)
                            data.append(row)
                            if wanted:
                                details.extend(receipts(row, y))
                require(next(child, None) is None, "unused control")
        return data, details


def receipts(row, x):
    for n, w in enumerate(v.op(x)["interruptions"], 1):
        fields = {
            k: row[k]
            for k in ("arm", "case", "level", "side", "grid", "seed", "face", "mode")
        }
        for wolf in w["threats"]:
            name = wolf["id"]
            orders = [r for r in w["orders"] if r["wolf"] == name]
            strike = next((r for r in w["turns"] if r["by"] == name), {})
            a = strike.get("before", {})
            b = strike.get("after", {})
            yield fields | {
                "window": n,
                "at": w["at"],
                "who": w["by"],
                "seq": w["seq"],
                "wolf": name,
                "near": " ".join(t["id"] for t in wolf["near"]),
                "visible": len([t for t in w["guards"] if name in t["seen"]]),
                "checks": " ".join(
                    t["by"]
                    + "@"
                    + str(t["seq"])
                    + "="
                    + (",".join(map(str, t["faces"])) or "willing")
                    for t in orders
                ),
                "complied": int(name in w["called"]),
                "rise": w.get("rise", {}).get("by"),
                "turn": strike.get("seq"),
                "target": strike.get("target"),
                "ac": strike.get("ac"),
                "beforeDead": a.get("dead"),
                "stable": a.get("stable"),
                "failures": a.get("bad"),
                "hit": strike.get("hit"),
                "damage": strike.get("amount"),
                "afterDead": b.get("dead"),
                "trace": row["trace"],
            }
