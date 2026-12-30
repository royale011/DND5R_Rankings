"""Reconcile the old receipts, changed choices and opportunity costs. No route is chosen by its score."""

import lzma
import sys
from collections import Counter, defaultdict
from hashlib import sha256
from pathlib import Path

from audit_flight import audit as flight_audit
from compare import paid, physical
from run_wall import D, read
from source import GRIDS, inputs
from wall_evidence import details, grant

from strength.adventure.chain_catalog import require
from strength.adventure.validation import digest, encode

PHASES = ("support", "rope", "flight")
PAIRS = (
    "delivered",
    "safe",
    "dead",
    "open",
    "crossed",
    "slots",
    "flash",
    "bard",
    "elseFlash",
    "elseDie",
)


def outcomes(meta, row, case, s, mode, reference, previous):
    seed = case[0]
    info = details(s, row, seed, mode)
    kind, aid, targets = row["test"]
    raw = row["receipt"]
    if reference is not None:
        key = "lift" if targets else "ground"
        if aid == "none":
            require(
                all(row[k] == previous[key][k] for k in ("receipt", "terminal", "log")),
                "flight baseline",
            )
        audited = flight_audit(seed, reference, key, row)
        for field in (
            "providerSafe",
            "runnerSafe",
            "bothWithDelivery",
            "end.save",
            "end.incapacitated",
            "falls",
            "runnerFlew",
        ):
            info[field] += audited[field]
    else:
        if (kind, aid) == ("ordinary", "none"):
            require(physical(raw) == physical(previous), "other assignment")
        require(not targets, "not a flight")
        paid(meta, s["assigned"], raw, case[1].index(0))
    summary, masks, appointment, spells, stop, (before, ledger, after) = raw
    out, hp, stable, dead, door, _ = masks
    safe = (out & (hp | stable)).bit_count()
    for i, member in enumerate(row["terminal"]):
        require(
            member[0] == i
            and bool(hp & (1 << i)) == bool(member[1])
            and bool(stable & (1 << i)) == member[3]
            and bool(dead & (1 << i)) == member[2],
            "inconsistent status",
        )
    info.update(
        n=1,
        delivered=summary[4],
        safe=safe,
        dead=dead.bit_count(),
        open=4 - safe - dead.bit_count(),
        crossed=door.bit_count(),
        throughSlots=sum(sum(t[0]) for i, t in enumerate(after) if door & (1 << i)),
        slots=summary[16],
        newSlots=len(ledger),
        pending=int(not summary[4] and dead != 15),
    )
    for k in (
        "flash",
        "bard",
        "checks",
        "turnarounds",
        "stacked",
        "bothReady",
        "fastOnRope",
        "onRope",
        "cleared",
        "reservedNoUse",
        "elseFlash",
        "elseDie",
        "reactionGone",
        "holderChecks",
        "failures",
        "flashReady",
        "dieReady",
    ):
        info["any." + k] = int(bool(info[k]))
    return info


def compare(a, b):
    r = Counter(n=1)
    for k in PAIRS:
        diff = b[k] - a[k]
        if diff:
            r[k + ("More" if diff > 0 else "Less")] += 1
    return r


def readback(package, source, phase, out, observations, flightref):
    manifest = read(source / "signed.json")
    require(
        phase == manifest["phase"]
        and not manifest["eligible"]
        and manifest["shared"]
        == sha256((Path(__file__).parent.parent / "flash.py").read_bytes()).hexdigest()
        and all(
            sha256(Path(__file__).with_name(k).read_bytes()).hexdigest() == sig
            for k, sig in manifest["program"].items()
        ),
        "script mismatch",
    )
    rows = {}
    for j, i, h in manifest["records"]:
        v = read(source / f"{j}.gz")
        require(v[:2] == [j, i] and j not in rows and digest(v) == h, "corrupt run")
        rows[j] = v
    match = Counter()
    tables = defaultdict(Counter)
    changes = defaultdict(Counter)
    sampled = []
    example = []
    for j, case, archive in inputs(package):
        if j not in rows:
            continue
        v = rows.pop(j)
        _, i, n, group, original = v[:5]
        require(case == original, "foreign run")
        for m, grid in enumerate(GRIDS):
            s, L = v[5 + m]
            left = next(item for item in archive if item[:2] == [i, grid])
            require(
                left[2] == n
                and left[5] == s["basis"]
                and s["actor"] == case[1].index(0),
                "changed starting point",
            )
            grant(s)
            if group == "flight":
                ref, prior = flightref[j, grid]
                require(
                    ref["previous"] == s["basis"] and ref["runner"] == s["assigned"][0],
                    "other runner",
                )
                cohort = "newPair" if (j, i) not in observations else "oldPair"
            else:
                ref = None
                prior = left[-1]["fast"]
                cohort = group
                require(
                    s["assigned"][:2] == [left[-2]["quick"]] * 2
                    and (group == "first") == ((j, i) in observations),
                    "different lead",
                )
            bodies = {}
            for label, row in L.items():
                kind, aid, targets = row["test"]
                prefix = kind if not ref else ("lift" if targets else "ground")
                require(label == prefix + "-" + aid, "swapped arm")
                z = outcomes(left[-2], row, case, s, grid, ref, prior)
                base = L[prefix + "-none"]
                if aid != "none" and not any(
                    z[k] for k in ("flash", "bard", "reroll", "mind")
                ):
                    require(
                        row["receipt"] == base["receipt"]
                        and row["terminal"] == base["terminal"],
                        "unsupported change",
                    )
                    match["unspent"] += 1
                initial = next((a for a in row["extra"] if a[3] == "initial"), None)
                if initial:
                    ref0 = L["ordinary-none" if not ref else prefix + "-none"]
                    init0 = next(a for a in ref0["extra"] if a[3] == "initial")
                    require(
                        initial[:5] + initial[6:] == init0[:5] + init0[6:]
                        and next(e for e in row["log"] if e[2] == "start")
                        == next(e for e in ref0["log"] if e[2] == "start"),
                        "changed initiative or health",
                    )
                bodies[label] = z
                match["traces"] += 1
            sampled.append([j, i, grid, cohort, s["reason"], bodies])
            if j in (125, 238, 349, 362, 370, 432):
                example.append([j, i, grid, s, L])
            for wave in ("all", str(1 + j // 286)):
                for k, b in bodies.items():
                    tables[cohort, grid, wave, k].update(b)
                    controls = (
                        ["ordinary-none"] if not ref else [k.split("-")[0] + "-none"]
                    )
                    if ref and k.startswith("lift-"):
                        controls.append(k.replace("lift-", "ground-"))
                    if phase == "rope" and k.endswith("-flashFirst"):
                        controls.append(k.split("-")[0] + "-none")
                    if phase == "rope" and k.startswith("field-"):
                        controls.append(k.replace("field-", "carrier-"))
                    if (
                        k.endswith("-teamBard")
                        or k.endswith("-teamOnce")
                        or k.endswith("-teamExtra")
                    ):
                        controls.append(k.split("-")[0] + "-team")
                    for name in set(controls) - {k}:
                        changes[cohort, grid, wave, name, k].update(
                            compare(bodies[name], b)
                        )
    require(
        not rows and len(sampled) == (162 if phase == "flight" else 290),
        "not the same cases",
    )
    packed = encode(sampled)
    with (out / (phase + "-pairs.json.xz")).open("xb") as f:
        f.write(lzma.compress(packed, preset=3))
    result = dict(
        eligible=False,
        source=digest(manifest),
        checked=match,
        proof=digest(sampled),
        summary=[[*k, v] for k, v in sorted(tables.items())],
        diff=[[*k, v] for k, v in sorted(changes.items())],
    )
    (out / (phase + ".json.xz")).write_bytes(lzma.compress(encode(result), preset=3))
    print(phase, match, digest(result), flush=True)
    return example


def run(package, support, rope, flight, out):
    out.mkdir()
    observations = set(
        tuple(x) for x in read(D / "discovery-20261230/coverage.json")["sampled"]
    )
    original = read(D / "flight-20261230/events.json.gz")
    require(
        digest(original) == read(D / "flight-20261230/outcomes.json")["data"],
        "old comparison",
    )
    flightref = {
        (j, g): (b, L)
        for phase, j, i, n, c, *both in original
        for g, (b, L) in zip(GRIDS, both, strict=True)
    }
    for phase, src in zip(PHASES, (support, rope, flight), strict=True):
        examples = readback(package, src, phase, out, observations, flightref)
        # Compact representative receipts; the full panel remains reproducible from the original sources.
        sample = [r for r in examples if r[0] in (125, 238, 349, 362, 370, 432)]
        (out / (phase + "-visits.json.xz")).write_bytes(
            lzma.compress(encode(sample), preset=3)
        )


if __name__ == "__main__":
    run(*(Path(p) for p in sys.argv[1:]))
