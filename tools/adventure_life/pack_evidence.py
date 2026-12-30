"""A released wolf closes no quest. Replace only the previously open first-H2 stop."""

import sys
from collections import Counter, defaultdict
from pathlib import Path

from strength.adventure.chain_catalog import require
from strength.adventure.validation import digest, encode

from post_verify import read, rows


def joined(prior, proof, meeting, home):
    require(
        prior["west"]["stop"] == "no-complete-departure"
        and "gate" not in prior
        and "home" not in prior,
        "prior terminal overlap",
    )
    early = bool(proof["priorReceipt"] or proof.get("wagon", {}).get("confirmed"))
    require(
        not proof.get("wagon")
        and proof["post"] == "wolf-released"
        and not proof["eligible"],
        "changed outside input",
    )
    if meeting:
        require(
            meeting["priorReceipt"] == proof["priorReceipt"]
            and not meeting["eligible"],
            "changed prior receipt",
        )
    extra = bool(meeting and meeting.get("wagon", {}).get("confirmed"))
    require(not (extra and early), "second wagon")
    released = bool(home and home.get("released") is not None)
    safe = bool(home and home.get("reason") == "escorted")
    if home:
        require(
            home["cargo"] == (early or extra) and not home["eligible"], "separate trip"
        )
        require(
            safe
            == (
                home["guide"]["location"] == "village"
                and home["guide"]["hp"] > 0
                and not home["guide"]["bound"]
                and not home["guide"]["dead"]
            ),
            "missing living guide",
        )
    return Counter(
        loose=1,
        early=int(early),
        extra=int(extra),
        free=int(released),
        escort=int(safe),
        survived=int(safe and not home["casualties"]),
        joint=int(safe and (early or extra)),
    )


def run(folder, old, project, waves):
    day = read(folder / "proof.json")
    require(
        day["policy"] == old
        and day["primary"] == "square"
        and not day["quarantined"]
        and not day["eligible"],
        "unsigned parent",
    )
    ref = {tuple(k[:-1]): Counter(k[-1]) for k in day["summaries"]}
    totals = defaultdict(Counter)
    checks = {}
    actual = {}
    for phase in waves:
        q = read(phase / "summary.json")
        require(
            q["primary"] == "square"
            and not q["eligible"]
            and not q["quarantined"]
            and q["source"]
            == digest(read(project / "watch-results/travel-report.json")),
            "not this trip",
        )
        name = q["policy"]
        require(name not in checks, "two results per player choice")
        checks[name] = digest(q)
        local = {tuple(k[:-1]): Counter(k[-1]) for k in q["groups"]}
        for side in ("ranged", "close"):
            visit = phase / side
            markers = []
            supply = []
            departure = []
            manifest = read(visit / "proof.json")
            require(
                manifest["march"] and not manifest["test"] and manifest["rule"] == name,
                "unfinished approach",
            )
            for j in range(572):
                party = rows(folder, side, j)
                meet = rows(project / "watch-results/return-one", side, j)
                departure.append([j, digest(party)])
                supply.append([j, digest(meet)])
                indices = [
                    i for i, o in enumerate(meet) if o["post"] == "wolf-released"
                ]
                path = visit / f"{j}.gz"
                require(
                    len(meet) == len(party) == 8 and path.exists() == bool(indices),
                    "wrong trigger",
                )
                plus = {}
                if indices:
                    values = rows(phase, side, j)
                    require([v["key"][1] for v in values] == indices, "substitution")
                    markers.append([j, digest(values)])
                    plus = {v["key"][1]: v for v in values}
                for i, (first, r) in enumerate(zip(meet, party, strict=True)):
                    x = Counter()
                    if i in plus:
                        v = plus[i]
                        require(
                            v["key"] == first["key"] == r["west"]["key"]
                            and v["rule"] == name
                            and not v["eligible"],
                            "other person",
                        )
                        body = (v["beyond"] or {}).get("result", {}).get("home")
                        x = joined(r, first, v["meeting"], body)
                    ticket = int(
                        bool(
                            first["priorReceipt"]
                            or first.get("wagon", {}).get("confirmed")
                        )
                    )
                    paid = int(r.get("home", {}).get("reason") == "escorted")
                    _, _, seed, role, grid, edition, _ = first["key"]
                    require(
                        (paid + x["escort"]) <= 1
                        and ticket + x["extra"] <= 1
                        and (seed, role, grid, edition) == tuple(r["west"]["key"][2:6]),
                        "mixed claims",
                    )
                    actual[name, side, j, i] = (ticket + x["extra"], paid + x["escort"])
                    for wave in ("all", 1 + j // 286):
                        totals[name, side, edition, grid, role, wave].update(x)
            require(
                digest(markers) == q["witnesses"][side]
                and digest(departure) == day["receipts"][side]
                and digest(supply)
                == read(project / "watch-results/return-one-report.json")["receipts"][
                    side
                ],
                "different ledger",
            )
        for (side, grid, book, who, batch), cell in local.items():
            t = totals[name, side, book, grid, who, batch]
            p = ref[side, book, grid, who, batch]
            require(
                t["loose"] == cell["loose"] == p["wolfOpen"]
                and t["early"] == cell["priorSigned"]
                and t["extra"] == cell["newReceipt"]
                and t["free"] == cell["later-released"]
                and t["escort"] == cell["later-delivered"]
                and t["joint"] == cell["later-both"]
                and t["survived"] == cell["later-living"],
                "ambiguous credit",
            )
            t.update(
                starts=p["starts"],
                signed=p["signed"] + t["extra"],
                sent=p["delivered"] + t["escort"],
                both=p["both"] + t["joint"],
                aliveWithGuide=p["living"] + t["survived"],
            )
            if (side, grid, book, batch) == ("ranged", "square", "XMM", "all"):
                print(old, name, who, t)
    pairs = defaultdict(Counter)
    for (name, side, j, i), claim in actual.items():
        if i % 2:
            continue
        alt = actual[name, side, j, i + 1]
        for field, a, b in zip(("cargo", "hostage"), claim, alt, strict=True):
            pairs[
                name,
                side,
                "XMM" if i < 4 else "MM",
                "square" if i % 4 == 0 else "alternating",
                field,
            ][str(a) + str(b)] += 1
    out = dict(
        eligible=False,
        policy=old,
        original=digest(day),
        source=checks,
        counts=[[*k, c] for k, c in totals.items()],
        pairs=[[*k, c] for k, c in pairs.items()],
    )
    return out


if __name__ == "__main__":
    basis, policy, records, out, *dirs = sys.argv[1:]
    require(policy in ("historical", "next") and len(dirs) == 3, "controls")
    data = run(Path(basis), policy, Path(records), [Path(x) for x in dirs])
    with Path(out).open("xb") as record:
        record.write(encode(data))
    print(digest(data))
