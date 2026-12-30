"""2A and 2E. Restoring the same HP to one patient does not settle the caster's status."""

import gzip
import hashlib
import json
import sys
from pathlib import Path

import branch
import ledger
import library
import play
import review

from strength.adventure.chain_catalog import require
from strength.adventure.validation import digest, encode


def read(cache, day, index, i, m, request):
    record, at, size, h = index[i, m]
    with (cache / "saved" / day / "bank" / (m + ".bin")).open("rb") as stream:
        stream.seek(at)
        buf = stream.read(size)
    require(hashlib.sha256(buf).hexdigest() == h, "cached actor missing")
    data = json.loads(gzip.decompress(buf))
    require(ledger.admit(data, m, request, day) == record, "not the asserted control")
    return data


def detect(row, mode):
    # This exception covers only an ordinary resident at zero hit points.
    # The cap is taken at cast time, including any still-active earlier Aid.
    log = row["record"]
    usual = row["journal"]
    own = {t[0] for t in log["end"]}
    caps = {k: 4 for k, *_ in log["arriving"]}
    require(len(caps) == 8 and caps.keys().isdisjoint(own), "missing residents")
    casts = [
        e
        for e in log["events"]
        if e["action"] in ("Healing Word", "Cure Wounds")
        and e.get("actorId", e.get("id")) == "cleric"
    ]
    aid = [e for e in log["events"] if e["action"] == "Aid"]
    first = {}
    mask = []
    seen = 0
    end = None
    for step, (key, at, obs, decisions) in enumerate(usual["tests"]):
        for other, name in decisions.items():
            if name != decisions[mode]:
                first.setdefault(other, step)
        if decisions[usual["mode"]] == decisions[mode]:
            continue
        if key != "slot-heal" or obs["patient"] not in caps:
            end = at
            break
        cast = casts[seen]
        require(
            (cast["at"], cast["target"], cast["rank"], cast["rolled"])
            == (at, obs["patient"], obs["rank"], obs["rolled"]),
            "wrong dose",
        )
        require(
            cast["before"]["hp"] == obs["before"] == 0
            and not cast["before"]["dead"]
            and obs["who"] == "cleric",
            "different healer",
        )
        maximum = caps[obs["patient"]]
        for buff in aid:
            if buff["at"] < at < buff["expires"] and any(
                r[0] == obs["patient"] for r in buff["changes"]
            ):
                maximum += buff["grant"]
        require(
            cast["restored"] == min(maximum, obs["rolled"]) == cast["after"]["hp"],
            "wrong prior ceiling",
        )
        if obs["rolled"] < maximum:
            end = at
            break
        mask.append(
            dict(
                kind="life",
                at=at,
                cost=0,
                left=0,
                **obs,
                plus=2 + obs["rank"],
                received=maximum,
                self=0,
                after=maximum,
                now=obs["own"],
            )
        )
        seen += 1
    if end is not None:
        return mask, end, None
    updated = usual | {"mode": mode, "first": first, "paid": mask}
    ledger.validate(updated)
    return mask, None, row | {"journal": updated}


def check(cache, dest):
    rows, index = library.validate(cache, "2A", branch.CACHE)
    results = []
    for i, r in enumerate(rows):
        if r["day"] != "2A" or r["request"]["control"]:
            continue
        for m, mode in (("parent", "fixed"), ("orders", "team")):
            row = read(cache, "2A", index, i, m, r)
            bill, at, rebuilt = detect(row, mode)
            if bill:
                results.append(
                    [
                        i,
                        m,
                        mode,
                        bill,
                        at,
                        [ledger.identify(rebuilt), digest(rebuilt["journal"])] if rebuilt else None,
                    ]
                )
    # The other side's checked results are only opened after planning.
    _, proof = review.index(review.load(review.DEST))
    for i, src, m, bill, at, pair in results:
        h, j, *_ = proof[i, m, 0]
        require(bill == j["paid"][: len(bill)], "missing bonus")
        if pair:
            require(pair == [h, digest(j)], "claim did not rejoin")
        else:
            require(j["paid"][len(bill)]["at"] == at, "wrong earliest change")
    require(len(results) == 3 and sum(bool(x[-1]) for x in results) == 1, "scope changed")
    # For the two vault cohorts also compare the Blessed Healer receipt.
    other = {}
    for day in ("doors", "2E"):
        cohort = play.read(cache / "catalog.json")
        for m in ("fixed", "team"):
            issued = []
            for i, r in enumerate(cohort):
                if r["day"] != day:
                    continue
                events = proof[i, m, 0][1]["paid"]
                if not events:
                    continue
                charge = events[0]
                if charge["received"] <= charge["rolled"]:
                    require(
                        charge["patient"] != "cleric"
                        and charge["self"] > 0
                        and charge["own"] + charge["self"] == charge["now"],
                        "hidden injury",
                    )
                    issued.append(i)
            other[day + "/" + m] = issued
    print([(i, m, t) for i, m, n, b, t, p in results], {k: len(v) for k, v in other.items()})
    dest.write_bytes(encode({"town": results, "extra": other, "rankEligible": False}))


if __name__ == "__main__":
    check(*map(Path, sys.argv[1:3]))
