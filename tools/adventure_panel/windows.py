"""All openings in each of the four diagnostic windows, before and after the corrections."""

import json
import lzma
import sys
from collections import Counter
from fractions import Fraction as F
from pathlib import Path

import paired as p
import project as proj
from locked import DAYS, REF, SUBJECTS
from maneuver import MODES

from strength.adventure.chain_catalog import require
from strength.adventure.validation import encode
from strength.contracts import TEAMS
from strength.storage import checksum

READS = {
    "1E": ("entry", "withdrawal", "fewerThanFourActive", "deadMember"),
    "2E": ("first", "firstWithoutKey", "secondWithoutOtherKey", "routeWithOnlyOneNode"),
    "3A": ("first", "second", "orders", "withoutDocument"),
    "4C": ("routes", "deal", "wideDespiteUnguarded", "extraPassengers"),
}


def collect(roots):
    raw = {}
    for arm, root in roots.items():
        for output in sorted((root / "proof").glob("*.json")):
            v = json.loads(output.read_bytes())
            require([q["kind"] for q in v] == ["before", "after"], "wrong pair")
            for q in v:
                require(
                    q["source"] == checksum(root / "packets" / (output.stem + ".gz")),
                    "source changed",
                )
                key = q["key"], q["day"], arm, q["kind"]
                require(
                    key not in raw
                    and len(q["rows"]) == 4
                    and (q["level"], q["day"]) in p.CASES,
                    "shifted role",
                )
                require(
                    [(t, s) for t, s, h, c in q["rows"]]
                    == [(t, s) for t in TEAMS for s in p.SEEDS],
                    "absent team",
                )
                require(
                    all(
                        sum(h.values()) == p.N
                        and all(len(w) == 4 and set(w) <= {"0", "1"} for w in h)
                        for t, s, h, c in q["rows"]
                    ),
                    "absent witness",
                )
                raw[key] = q
    return raw


def indicators(raw, who, weights, day, kind, t):
    return [
        sum(
            m * F(count, 2 * p.N)
            for arm, m in weights[who].items()
            for team, seed, h, c in raw[who, day, arm, kind]["rows"]
            if team == t
            for flags, count in h.items()
            if flags[j] == "1"
        )
        for j in range(4)
    ]


def contrasts(raw, people, weights):
    rows = []
    for identity in people:
        for day, labels in READS.items():
            for kind in ("before", "after"):
                for team in TEAMS:
                    own = indicators(raw, identity, weights, day, kind, team)
                    ref = indicators(raw, REF, weights, day, kind, team)
                    for label, a, b in zip(labels, own, ref, strict=True):
                        rows.append(
                            {
                                "身份": identity,
                                "日程": day,
                                "版本": kind,
                                "队伍": team,
                                "观察项": label,
                                "参评队百分比": proj.dec(a * 100),
                                "替补队百分比": proj.dec(b * 100),
                                "差额": proj.dec(100 * (a - b)),
                                "rankEligible": False,
                            }
                        )
    return rows


def fees(roots, weights):
    entries = []
    cells = {}
    for arm, root in roots.items():
        for path in sorted((root / "fee").glob("*.json")):
            r = json.loads(path.read_bytes())
            key = r["identity"]
            mode = path.stem.split("-")[-1]
            require(
                r["source"]
                == checksum(root / "packets" / (path.stem.rsplit("-", 1)[0] + ".gz")),
                "fee source",
            )
            value = F(r["expected"]["pass"])
            require(
                0 <= value <= 1 and abs(F(r["weight"]) - 1) < F(1, 10**12),
                "unverified draws",
            )
            entries.append(dict(**r, mode=mode, arm=arm))
            cells[key, mode, arm] = value
    return entries, {
        (who, kind): sum(w * cells[who, kind, a] for a, w in mass.items())
        for who, mass in weights.items()
        for kind in ("before", "after")
    }


def battle(root):
    data = []
    rows = []
    for mode in MODES:
        agg = {}
        for arm, w in (("base", F(7, 8)), ("paid", F(1, 8))):
            value = json.loads((root / f"{mode}-{arm}" / "witness.json").read_bytes())
            require(
                value["method"] == mode and len(value["rows"]) == 360,
                "incomplete comparison",
            )
            data.append(dict(**value, arm=arm))
            for lv, d, t, s, a, b, changes, costs, proof in value["rows"]:
                changes = Counter(changes)
                require(
                    changes["same"] + changes["won"] + changes["lost"] == p.N,
                    "missing opening",
                )
                k = (lv, d, t, s)
                q = agg.setdefault(k, Counter())
                q["mass"] += w
                q["gain"] += w * F(100 * changes["amount"], p.N * p.GRID)
                for c in ("won", "lost"):
                    q[c] += w * F(100 * changes[c], p.N)
                for c in ("paidManeuver", "freeManeuver", "alreadyEnough"):
                    q[c] += w * F(costs.get(c, 0), p.N)
        for (lv, d, t, s), q in agg.items():
            require(q["mass"] == 1, "lost build")
            rows.append(
                {
                    "优先": mode,
                    "等级": lv,
                    "日程": DAYS[d],
                    "队友": t,
                    "批次": s,
                    "队伍变化": proj.dec(q["gain"]),
                    "变好百分比": proj.dec(q["won"]),
                    "变差百分比": proj.dec(q["lost"]),
                    "支付卓越骰": proj.dec(q["paidManeuver"]),
                    "使用免费骰": proj.dec(q["freeManeuver"]),
                    "原掷已够": proj.dec(q["alreadyEnough"]),
                    "rankEligible": False,
                }
            )
    return rows, data


def frozen(roots, groups):
    raw = []
    expected = {}
    for g in groups:
        s = g["proof"]["source"]
        for r in g["rows"]:
            if r["actions"][0][:2] != r["actions"][2][:2]:
                expected[
                    g["proof"]["arm"] or "base", s, r["day"], r["team"], r["seed"]
                ] = [r["metrics"][k][0] for k in (0, 2)]
    results = []
    for arm, root in roots.items():
        for f in sorted((root / "frozen").glob("*.json")):
            r = json.loads(f.read_bytes())
            require(
                r["source"] == checksum(root / "packets" / (f.stem + ".gz")),
                "invalid policy signature",
            )
            raw.append(dict(arm=arm, **r))
            for d, t, s, first, last, a, b, c in r["results"]:
                k = arm, r["source"], d, t, s
                require(
                    expected.pop(k) == [a, c] and 0 <= b <= 1 + 1e-10, "mistaken plan"
                )
                results.append(
                    {
                        "身份": r["identity"],
                        "配法": arm,
                        "等级": r["level"],
                        "任务": DAYS[d],
                        "队伍": t,
                        "批次": s,
                        "原策略": first,
                        "现策略": last,
                        "原队伍": proj.dec(100 * a),
                        "保留原策略": proj.dec(100 * b),
                        "重新选择": proj.dec(100 * c),
                        "改派变化": proj.dec(100 * (c - b)),
                        "rankEligible": False,
                    }
                )
    require(not expected, "missing changed decisions")
    return results, raw


def summarize(root, out, delivery):
    panel = json.loads(lzma.decompress((out / "results.json.xz").read_bytes()))
    weights = {k: {a: F(v) for a, v in m.items()} for k, m in panel["shares"].items()}
    roots = {k: root / k for k in ("base", "paid")}
    raw = collect(roots)
    witness = contrasts(raw, SUBJECTS, weights)
    episodes, fees_by = fees(roots, weights)
    bonus, proof = battle(root)
    moves, reruns = frozen(roots, panel["entries"])
    control = json.loads((root / "base/inspection.json").read_bytes())
    quote = []
    for who in (*SUBJECTS, REF):
        old, now = [100 * fees_by[who, kind] for kind in ("before", "after")]
        quote.append(
            {
                "身份": who,
                "原先单人还价率": proj.dec(old),
                "执行器修改后": proj.dec(now),
                "rankEligible": False,
            }
        )
    (out / "fee.csv").write_bytes(proj.csv_bytes(quote))
    (out / "evidence.csv").write_bytes(proj.csv_bytes(witness))
    (out / "formation.csv").write_bytes(proj.csv_bytes(moves))
    (out / "maneuver.csv.xz").write_bytes(lzma.compress(proj.csv_bytes(bonus)))
    record = {
        "roles": list(raw.values()),
        "tags": READS,
        "fees": episodes,
        "formation": reruns,
        "extra": proof,
        "diagnosis": control,
        "delivery": json.loads(delivery.read_bytes()),
        "rankEligible": False,
    }
    (out / "conditions.json.xz").write_bytes(lzma.compress(encode(record)))
    print(len(witness), len(moves), len(bonus))


if __name__ == "__main__":
    summarize(*map(Path, sys.argv[1:]))
