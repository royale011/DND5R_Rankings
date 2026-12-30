"""A paid second attempt replaces one stop. Twenty d20 faces never become twenty starts."""

import gzip
import json
import sys
from collections import Counter, defaultdict
from pathlib import Path

from linked13 import ROLES
from power_grants import check
from strength.adventure import engine_receipts as audit
from strength.adventure import engine_retry as engine
from strength.adventure import exit_masks
from strength.adventure.chain_catalog import require
from strength.adventure.validation import digest, encode
from support_check import MASS, read, table
from support_report import ordered, profile_trace
from support_trial import sha

import retry13
import shaft13
from shaft_check import certify, outcome, tally


def body(p):
    return [
        0,
        exit_masks.bits(i for i, k in enumerate(p[3]) if k[0]),
        exit_masks.bits(i for i, k in enumerate(p[3]) if k[3]),
        exit_masks.bits(i for i, k in enumerate(p[3]) if k[2]),
        0,
        exit_masks.bits(p[2]),
    ]


def interrupted(slot, s):
    crew = body(s)
    return tally(crew, slot, 0) + Counter(
        starts=1,
        entered=1,
        beforeDead=int(crew[3] == 15),
        beforeUnresolved=int(crew[3] != 15),
    )


def evaluate(key, slot, v, pending):
    n, i, w, grid, task = key
    start = v["initial"]
    require(
        v["spot"] == pending["summary"]
        and slot == v["slot"]
        and body(start) == pending["mask"]
        and pending["summary"]["engine"]
        and not pending["summary"]["acquired"],
        "wrong pickup",
    )
    metrics = Counter(retryConsidered=1)
    current = start
    if "recovered" in v:
        require(
            audit.hand(start, v["contact"])["pendingAid"] and v["contact"][3] == -1,
            "unneeded aid",
        )
        rescue = v["recovered"]
        audit.recovery(grid, start, rescue, "step")
        check(n, slot, v["paid"], profile=i, share=w)
        metrics["after-" + rescue[5]] = 1
        if rescue[5] in ("dead", "expiry"):
            require("cases" not in v, "unearned restart")
            return [(20, metrics + interrupted(slot, rescue[-1]))]
        current = [rescue[-1][0] + 1, *rescue[-1][1:]]
    attempts = v["cases"]
    require(
        len(attempts) in (1, 20) and len(attempts) == (20 if "offset" in v else 1),
        "die coverage",
    )
    first = [q["attempts"][0] for q in attempts]
    actual = next((q for q in first if q[4] == v["observedRoll"]), None)
    require(
        actual and len(first) == 1 + 19 * (actual[3] >= 0), "missing actual attempt"
    )
    audit.receipt(current, actual, first if len(first) > 1 else [])
    found = []
    for d, row in enumerate(attempts, 1):
        require(row["opening"] == current, "borrowed recovery")
        chain = row["attempts"]
        fee = audit.continued(current, chain[0], chain[1:])
        if len(first) == 20:
            require(chain[0][4] == d + v["offset"] and fee["third"] == 1, "wrong d20")
        if chain[0][3] >= 0:
            caster = chain[0][3]
            old = current[3][caster]
            paid_slots = list(old[7])
            contact = chain[0][9][3][caster]
            for spell, rank in contact[6][len(old[6]) :]:
                require(
                    rank >= 1 and rank <= len(paid_slots) and paid_slots[rank - 1] > 0,
                    "unavailable slot",
                )
                paid_slots[rank - 1] -= 1
            require(paid_slots == contact[7], "wrong slot")
        check(n, slot, row["bills"], profile=i, share=w)
        last = chain[-1]
        paid = Counter(
            retrySpell=fee["paid"],
            deliberateTouch=fee["attempted"],
            retrySafe=fee["suppressed"],
            retryHarm=fee["harm"],
            retryExtra=len(chain) - 1,
            noVolunteer=int(last[1] == "bloodied"),
            missed=int(last[1] == "failed"),
        )
        final = last[-1]
        exit = row["exit"]
        if final:
            require(
                last[1] == "removed"
                and last[8] == last[9][0]
                and final[-2] == slot
                and final[-1] == exit["mask"]
                and final[: len(engine.FIELDS)]
                == [exit["summary"][k] for k in engine.FIELDS],
                "different removal",
            )
            result = outcome(key, slot, exit)
            paid.update(
                retryObtained=1,
                retryDoor=result["before"],
                retryRescue=result["newReceipt"],
            )
        else:
            require(
                not exit and last[1] in ("failed", "bloodied"), "unexpected movement"
            )
            result = interrupted(slot, last[9])
        found.append((20 // len(attempts), result + metrics + paid))
    return found


def load(path, j, sig):
    q = json.loads(gzip.decompress((path / f"{j}.gz").read_bytes()))
    require(q[0] == j and digest(q) == sig, "readback")
    return q


def check_all(parent, prior, current, out):
    earlier = table(parent)
    base = read(prior / "accepted.json")
    summary = read(current / "complete.json")
    require(
        summary["prior"] == digest(base["evidence"])
        and summary["episode"] == sha(Path(retry13.__file__))
        and summary["rules"] == json.loads(encode(engine.stamp()))
        and base["seal"] == sha(Path(shaft13.__file__))
        and len(base["evidence"]) == 572
        and not base["smoke"]
        and not summary["eligible"],
        "changed program",
    )
    remaining = dict(summary["records"])
    require(len(remaining) == len(summary["records"]), "duplicate replay")
    states = defaultdict(Counter)
    replaced = 0
    paths = 0
    examples = {}
    raw = Counter()
    for idx, (j, signature) in enumerate(base["evidence"]):
        cohort = profile_trace(parent, j)
        slot = earlier[0]["opening"][j][1]
        _, source, rows = load(prior, j, signature)
        require(
            idx == j and source == earlier[2][j] and len(rows) == 34,
            "acting party lost",
        )
        if j in remaining:
            _, stamp, child = load(current, j, remaining.pop(j))
            require(
                stamp == source
                and len(child) == len(rows)
                and all(a[:3] == b[:3] for a, b in zip(rows, child, strict=True)),
                "departure mismatch",
            )
            extensions = [x[-1] for x in child]
        else:
            extensions = [None] * len(rows)
        keys = set()
        for (key, start, id_, q), v in zip(rows, extensions, strict=True):
            n, i, w, g, task = key
            require(tuple(key) not in keys and task == "colossus", "duplicate identity")
            keys.add(tuple(key))
            history = cohort[(n, g, task), i][0]
            require(id_ == digest(history), "stale evidence")
            before = certify(key, slot, history, q)
            require(
                bool(v) == bool(before["entered"] and not before["obtained"]),
                "wrong intervention",
            )
            if v:
                try:
                    progress = evaluate(key, slot, v, q)
                except Exception:
                    print(j, key, flush=True)
                    raise
                replaced += 1
                paths += len(v.get("cases", []))
            else:
                progress = [(20, before)]
            require(sum(mass for mass, c in progress) == 20, "duplicate d20")
            for mass, c in progress:
                c["first"] = before["delivered"]
                c["preTaken"] = before["obtained"]
                c["preSafe"] = before["safe"]
                require(
                    c["delivered"] >= c["first"]
                    and c["safe"] + c["dead"] + c["unknown"] == 4,
                    "phase error",
                )
                for batch in (str(j // 286 + 1), "all"):
                    group = states[g, n, batch]
                    for field, x in c.items():
                        group[field] += x * w * mass
                for field, x in c.items():
                    raw[field] += x * mass
            if v:
                distinct = sum(x["delivered"] * p for p, x in progress)
                tag = (
                    "fraction"
                    if 0 < distinct < 20
                    else "wait"
                    if v.get("recovered") and distinct
                    else "extra"
                    if distinct
                    else "held"
                )
                if (
                    tag not in examples
                    or n == ROLES[2]
                    and examples[tag]["key"][0] != n
                ):
                    examples[tag] = dict(
                        index=j,
                        key=key,
                        slot=slot,
                        credit20=distinct,
                        origin=start,
                        receipt=digest(v),
                        before=v["initial"],
                        rise=v.get("recovered"),
                        chosen=v.get("observedRoll"),
                        summary=[
                            [
                                c["retrySpell"],
                                c["retrySafe"],
                                c["retryExtra"],
                                c["retryObtained"],
                                c["delivered"],
                                c["newReceipt"],
                                c["dead"],
                                c["upperLive"],
                            ]
                            for _, c in progress
                        ],
                    )
    require(not remaining and len(states) == 18, "missing position")
    for (_, _, stage), s in states.items():
        require(
            s["starts"] == (572 if stage == "all" else 286) * MASS * 20
            and s["delivered"] == s["first"] + s["retryDoor"] + s["retryRescue"]
            and s["obtained"] == s["preTaken"] + s["retryObtained"]
            and s["starts"]
            == s["delivered"]
            + s["upperLive"]
            + s["upperDead"]
            + s["beforeUnresolved"]
            + s["beforeDead"]
            + s["lowerDead"]
            + s["lowerUnresolved"]
            and s["upper"] == s["upperLive"] + s["upperDead"]
            and s["lower"] == s["newReceipt"] + s["lowerDead"] + s["lowerUnresolved"]
            and s["safe"]
            == s["heroSafe"] + s["allySafe"]
            == s["crossed"] + s["outsideOnly"],
            "partition",
        )
    limits = []
    for mode in ("square", "alternating"):
        for batch in ("1", "2", "all"):
            c = states[mode, ROLES[-1], batch]
            for control in ROLES[:-1]:
                b = states[mode, control, batch]
                require(c["starts"] == b["starts"], "denominator")
                delta = c["delivered"] - b["delivered"]
                lower = delta - b["upperLive"]
                upper = delta + c["upperLive"]
                limits.append(
                    [
                        mode,
                        batch,
                        control,
                        c["starts"],
                        delta,
                        [lower, upper],
                        [
                            lower - b["beforeUnresolved"] - b["lowerUnresolved"],
                            upper + c["beforeUnresolved"] + c["lowerUnresolved"],
                        ],
                    ]
                )
    doc = dict(
        eligible=False,
        scale=MASS * 20,
        old=summary["prior"],
        new=digest(summary["records"]),
        selected=replaced,
        extraBranches=paths,
        raw20=raw,
        rows=ordered(states),
        examples=examples,
        sensitivity=limits,
    )
    with out.open("xb") as f:
        f.write(encode(doc))
    print(replaced, paths, raw)
    for (g, n, b), v in states.items():
        if b == "all":
            print(
                g,
                n,
                *[
                    round(v[k] / v["starts"] * 100 / d, 4)
                    for k, d in [
                        ("first", 1),
                        ("delivered", 1),
                        ("safe", 4),
                        ("crossed", 4),
                        ("dead", 4),
                        ("unknown", 4),
                        ("upperLive", 1),
                        ("beforeUnresolved", 1),
                    ]
                ],
            )


if __name__ == "__main__":
    check_all(*(Path(k) for k in sys.argv[1:]))
