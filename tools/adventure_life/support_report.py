"""Each opening counts once. Two policy effects share a denominator, not a cause."""

import gzip
import json
import lzma
import sys
from collections import Counter, defaultdict
from pathlib import Path

import rotate13 as driver
from field_report import read_manifest, verify_batch
from power_grants import check
from strength.adventure.chain_catalog import require
from strength.adventure.landro_return import Stream
from strength.adventure.validation import digest, encode
from strength.storage import ROOT

from linked13 import LIFE, ROLES, roster
from support_check import MASS, observation, open_run, read, table
from support_trial import PILOT


def earlier(cache):
    pins = json.loads(
        lzma.decompress(
            (ROOT / "docs/work-notes/increment-20261229/field.json.xz").read_bytes()
        )
    )["tasks"]
    groups = []
    for key, name in (("pair", "fieldBase"), ("cleric", "fieldC")):
        folder = cache / (name + "-data")
        sig = read_manifest(folder)
        require(
            len(sig) == 572 and not read(folder / "timing.json")["rankEligible"],
            "older run incomplete",
        )
        groups.append((folder, sig, pins[key]["receipt"], []))
    return groups


def history(sources, j, expected):
    data = {}
    for folder, sig, _, hashes in sources:
        case, rows = verify_batch(folder, sig[str(j)], j)
        require(case == expected, "changed lineage")
        hashes.append(digest([case, rows]))
        for a in rows:
            n, i, w, m, g, _, result, ev, steps = a
            if n not in ROLES:
                continue
            check(n, case[1].index(0), steps, profile=i, share=w)
            pair = (n, m, g), i
            require(pair not in data, "duplicate profile")
            data[pair] = (w, observation(result), digest(a[6:]))
    require(len(data) == 68, "incomplete old answers")
    return data


def profile_trace(folder, j):
    raw = json.loads(gzip.decompress((folder / f"{j}.gz").read_bytes()))["batch"]
    return {
        (tuple([q[0], q[3], q[4]]), q[1]): (q, t)
        for q, t in zip(raw[2], raw[3], strict=True)
    }


def ordered(a):
    return [
        [*k, dict(v)] for k, v in sorted(a.items(), key=lambda p: tuple(map(str, p[0])))
    ]


def score(p):
    return {
        k: v
        for k, v in p.items()
        if k
        in (
            "earned12",
            "delivered",
            "protected",
            "killed",
            "militiaOpen",
            "safe",
            "dead",
            "open",
            "arrived",
            "acquired",
            "mouth",
            "den",
            "roadAction",
            "leftBeforeFort",
            "clear",
            "slots",
            "lateReceipt",
            "paid",
            "portal",
            "reach",
        )
    }


def summarize(source, root, cache, old, now, fresh, out, *, smoke=False):
    full = table(now)
    new = table(fresh)
    prior = table(old)
    meta = full[0]
    require(
        full[1] == "linked"
        and new[1] == "care"
        and prior[1] == "same"
        and full[2].keys() == new[2].keys()
        and meta == prior[0] == new[0]
        and not out.exists(),
        "partition",
    )
    env, heroes, partners, paths, cases, rebound = roster(source, root)
    require(digest(rebound) == digest(meta), "unmatched parties")
    lineage = driver.inputs_seal(source)
    from support13 import bind
    from support_trial import sha

    files = read(fresh / "binding.json")["control"]
    require(
        files["extra"] == bind()
        and all(
            sha(Path(__file__).with_name(name)) == files["files"][name]
            for name in ("support13.py", "support_trial.py", "linked13.py")
        ),
        "active driver mismatch",
    )
    cleric_cards = read(root / "bound" / meta["version"] / "packet.json")["selections"]
    for f in [old, now, fresh]:
        require(
            read(f / "binding.json")["control"]["previous"] == lineage,
            "library changed",
        )
    sources = earlier(cache)
    totals = defaultdict(Counter)
    paired = defaultdict(Counter)
    changes = defaultdict(Counter)
    verified = Counter()
    cases_found = {}
    tie = Counter()
    references = []
    spots = PILOT if smoke else list(range(572))
    for j in spots:
        seed, order, trio = meta["world"][j]
        slot = order.index(0)
        original = history(sources, j, meta["world"][j])
        a = open_run(now, full, j)
        b = open_run(fresh, new, j)
        left = profile_trace(now, j)
        right = profile_trace(fresh, j)
        require(
            original.keys() == a.keys() == b.keys() == left.keys() == right.keys(),
            "drift",
        )
        same = True
        for ix, idx in enumerate(order):
            if not idx:
                continue
            n = trio[idx - 1]

            def draw(deck, ix=ix, seed=seed):
                return Stream(seed).hand([(c, w) for c, w, _ in deck], ix)

            if draw(heroes[n]) != draw(partners[n]):
                same = False
        if j in prior[2]:
            open_run(old, prior, j)
            trial = profile_trace(old, j)
            require(
                all(digest(trial[k][0][6:]) == val[2] for k, val in original.items()),
                "changed original",
            )
            verified["sample"] += len(trial)
        if same:
            require(
                all(digest(left[k][0][6:]) == val[2] for k, val in original.items()),
                "changed unchanged team",
            )
            verified["unchanged"] += len(left)
        references.append([j, same, full[2][j], new[2][j]])
        for tag, rows in (("original", original), ("linked", a), ("care", b)):
            for ((n, m, t), profile), row in rows.items():
                weight, z = row[:2]
                require(weight == b[(n, m, t), profile][0], "different hero mass")
                for batch in (str(1 + j // 286), "all"):
                    v = totals[tag, m, t, n, batch]
                    v["starts"] += weight
                    body = score(z) if tag == "original" else z
                    for key, val in body.items():
                        v[key] += val * weight
                if tag == "original" or n == "Ref":
                    continue
                r = rows[("Ref", m, t), 0][1]
                for metric in (
                    "atRisk",
                    "heroDown",
                    "allyDown",
                    "delivered",
                    "everUp",
                    "anyTurn",
                ):
                    pair = f"{int(z[metric])}{int(r[metric])}"
                    paired[tag, m, t, n, metric][pair] += weight
        for key, (weight, u) in a.items():
            (actor, m, t), profile = key
            h = original[key][1]
            z = b[key][1]
            for effect, before, after in (("team", h, u), ("treatment", u, z)):
                delta = changes[effect, m, t, actor]
                delta["denominator"] += weight
                for k in (
                    "delivered",
                    "earned12",
                    "dead",
                    "safe",
                    "protected",
                    "leftBeforeFort",
                    "arrived",
                    "acquired",
                ):
                    diff = after[k] - before[k]
                    if diff:
                        label = k + ("More" if diff > 0 else "Less")
                        delta[label] += weight
                        delta[label + "Units"] += abs(diff) * weight
            lr, lo = left[key]
            rr, hi = right[key]
            pick = list(meta["opening"][j][2])
            pick[slot] = meta["byRole"][actor][profile]
            for event in hi:
                if event[1] == "grant":
                    card = cleric_cards[pick[event[2]]]
                    require(
                        card["profile"]["cls"] == "Cleric"
                        and event[4] == card["profile"]["stat"][4],
                        "incorrect casting modifier",
                    )
            count = tie[m, t]
            tie[m, t] = count + 1
            if actor == "Ref" and "Cleric" not in trio:
                require(lr[6:] == rr[6:], "unrelated change in control")
                verified["noPriest"] += 1
            if m != "square":
                continue

            def save(
                tag,
                j=j,
                actor=actor,
                slot=slot,
                profile=profile,
                m=m,
                t=t,
                lo=lo,
                hi=hi,
                lr=lr,
                rr=rr,
            ):
                if tag not in cases_found:
                    cases_found[tag] = dict(
                        index=j,
                        role=actor,
                        slot=slot,
                        profile=profile,
                        mode=m,
                        day=t,
                        crew=meta["opening"][j][-1],
                        case=meta["world"][j],
                        before=lo,
                        after=hi,
                        oldState=lr[6],
                        newState=rr[6],
                        proof=[full[2][j], new[2][j]],
                    )

            if (
                actor == LIFE
                and z["extraPatients"]
                and z["delivered"] != u["delivered"]
            ):
                save("preserve-" + t + str(z["delivered"]))
            if (
                actor == LIFE
                and z["musterReal"]
                and (u["atRisk"] != z["atRisk"] or u["delivered"] != z["delivered"])
            ):
                save("outOfCombat-" + t + str(z["delivered"]))
            if actor == "Ref" and z["sparkAlly"] and z["earned12"] != u["earned12"]:
                save("ally-" + t)
            if actor == "Cleric" and z["sparkHero"] and z["earned12"] != u["earned12"]:
                save("cleric-" + t)
            if actor == LIFE and z["musterCast"] and not z["musterReal"]:
                save("ceiling")
    if not smoke:
        require(
            all(digest(receipts) == witness for _, _, witness, receipts in sources),
            "invalid old archive",
        )
        require(
            verified["unchanged"] == (572 - meta["effects"]["parties"]) * 68
            and verified["noPriest"] == 4 * (572 - 132),
            "shared control",
        )
        require(
            len(totals) == 3 * 2 * 2 * 3 * 3 and set(tie.values()) == {572 * 17},
            "unbalanced",
        )
        for k, x in totals.items():
            require(
                x["starts"] == (572 if k[-1] == "all" else 286) * MASS
                and x["starts"] * 4 == x["safe"] + x["open"] + x["dead"],
                "denominator",
            )
    out.mkdir()
    exact = dict(
        eligible=False,
        smoke=smoke,
        unit=MASS,
        binding=meta["version"],
        profiles=meta["byRole"],
        found=meta["mismatches"],
        changed=meta["effects"],
        checked=verified,
        archive=[w for _, _, w, _ in sources],
        inputs=[prior[3], full[3], new[3]],
        pairedStarts=digest(references),
        totals=ordered(totals),
    )
    for name, doc in (
        ("triage", exact),
        (
            "triage-pairs",
            dict(
                eligible=False,
                basis=digest(exact),
                changes=ordered(changes),
                pairs=ordered(paired),
            ),
        ),
        (
            "triage-examples",
            dict(eligible=False, basis=digest(exact), witnesses=cases_found),
        ),
    ):
        (out / (name + ".json")).write_bytes(encode(doc))
    print(verified, flush=True)
    for k, v in sorted(totals.items()):
        if k[1] == "square" and k[-1] == "all":
            print(
                k,
                *(
                    round(v[n] / v["starts"] * 100 / i, 4) if n in v else None
                    for n, i in [
                        ("earned12", 12),
                        ("delivered", 1),
                        ("protected", 3),
                        ("safe", 4),
                        ("dead", 4),
                        ("atRisk", 1),
                        ("anyTurn", 1),
                    ]
                ),
            )


if __name__ == "__main__":
    summarize(*(Path(k) for k in sys.argv[1:8]), smoke="--sample" in sys.argv[8:])
