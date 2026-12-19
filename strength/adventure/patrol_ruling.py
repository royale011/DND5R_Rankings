"""Measure the price of assembling before persuasion without assigning a cooperation rate."""

import csv
import json
import sys
from collections import Counter, defaultdict
from pathlib import Path

from . import lifeline_grid as board
from . import lifeline_report as parent
from . import lifeline_requests as original
from . import patrol_consent as test
from .chain_catalog import require
from .chapter_trials import save
from .grid_policy import RangeConflict, choose, consistent
from .live_pilot import sha
from .secure_checks import direction
from .validation import digest

HERE = Path(__file__).parent
SOURCE = "4a251cea16f84cc1e09817226b89191175a1bfc06a51b643a7a85e9ccb4d2657"


def report(inputs, work, dest):
    require(not dest.exists() and not dest.resolve().is_relative_to(parent.ROOT), "external report only")
    prior = parent.public()
    old = json.loads((inputs / "appeal/sums.json").read_bytes())
    fresh = json.loads((inputs / "fresh/sums.json").read_bytes())
    signals = json.loads((work / "sums.json").read_bytes())
    require(
        digest(old) == prior["influence"]["results"]
        and digest(fresh) == prior["confirmation"]["runs"]
        and digest(signals) == SOURCE,
        "wrong signals",
    )
    tables = defaultdict(list)
    totals = defaultdict(Counter)
    check = {"square": {}, "alternating": {}}
    for (s, hero, values), (first, existing), (second, updates) in zip(fresh, old, signals, strict=True):
        require(s == first == second, "wrong seed")
        previous = {(n, m): r for n, m, r in existing}
        later = {(n, m): r for n, m, r in updates}
        require(len(later) == len(updates) and len(previous) == len(existing), "duplicate slot")
        for n, m, arms, notes in values:
            before = previous.pop((n, m), None)
            after = later.pop((n, m), None)
            issued = "call" in notes.get("scene", {})
            require(issued == bool(after), "different participation")
            for arm in test.ARMS:
                for action, entry in ((arm, before), (arm + "Move", after)):
                    error = None
                    if issued:
                        valueset = entry[(test.ARMS if action != arm else test.ask.ARMS).index(arm)]
                        v, note, speech, source = valueset
                        require(
                            source == before[0][3] and note["call"] == notes["scene"]["call"],
                            "communication started earlier",
                        )
                        z = dict(zip(test.ask.SAVED, v, strict=True))
                        yes = original.validate(arm, z, note, speech)
                        try:
                            board.audit(m, note)
                        except RangeConflict as e:
                            error = str(e)
                        row = original.profile(z, hero)
                        row.update(
                            rolls=len(speech),
                            passes=len(yes),
                            attempts=len(speech),
                            any=int(bool(speech)),
                            agreements=len(yes),
                            ownActions=sum(t[1] == hero for t in speech),
                            ownOK=sum(t[1] == hero and t[7] for t in speech),
                            allWilling=int(len(yes) == 3),
                        )
                        if action != arm:
                            tables["replies"].append(
                                {
                                    "seed": s,
                                    "identity": n,
                                    "mode": m,
                                    "arm": action,
                                    "attempts": len(speech),
                                    "yes": sum(1 << (i - 4) for i in yes),
                                    "moves": z["moves"],
                                    "aboard": z["present"],
                                    "safe": z["safe"],
                                    "patrol": z["patrol"],
                                    "joined": z["joined"],
                                    "role": hero,
                                    "origin": source,
                                }
                            )
                    else:
                        row = original.profile(
                            dict(zip(test.ask.study.experiment.FIELDS, arms[2][:-1], strict=True)), hero
                        )
                    check[m][s, n, action] = error
                    totals[n, action, m, s // 10000].update(row)
                    if n != "Ref" and "/" not in n:
                        totals["13", action, m, s // 10000].update(row)
        require(not previous and not later, "unpriced request")
    a, b = test.ask.study.SEEDS
    with (parent.PUBLIC / "consent.csv").open(encoding="utf-8-sig") as fp:
        previous = {(x["identity"], x["arm"], x["mode"]): x for x in csv.DictReader(fp)}
    for key, arm, m, seed in sorted(totals):
        if seed != a:
            continue
        merged = totals[key, arm, m, a].copy()
        merged.update(totals[key, arm, m, b])
        scale = 13 if key == "13" else 1
        require(merged["n"] == 572 * scale, "unmatched comparison")
        if arm in test.ARMS:
            require(all(merged[k] == int(previous[key, arm, m][k]) for k in merged), "initial order changed")
            continue
        net = {
            k + "Net": merged[k] - scale * sum(totals["Ref", arm, m, h][k] for h in (a, b))
            for k in original.COLUMNS
        }
        tables["consent"].append(
            {
                "identity": key,
                "arm": arm,
                "mode": m,
                **merged,
                **net,
                "teamPP": round(25 * net["teamNet"] / merged["n"], 6),
                "patrolPP": round(100 * net["patrolNet"] / merged["n"] / 3, 6),
            }
        )
    with (parent.PUBLIC / "approach/history.csv").open(encoding="utf-8-sig") as stream:
        tables["history"].extend(csv.DictReader(stream))
    direction(
        tables,
        "lifeline-before-request",
        {k: v for k, v in totals.items() if k[0] != "13"},
        "Ref",
        [(q, q + "Move") for q in test.ARMS],
        original.COLUMNS,
        (a, b),
    )
    result = choose(check, lambda m, k, v: consistent(not v, v or ""))
    dest.mkdir()
    files = [save(dest, k, tables[k], compress=k == "replies") for k in sorted(tables) if tables[k]]
    meta = {
        "rankEligible": False,
        "primary": result,
        "source": SOURCE,
        "parent": sha((parent.PUBLIC / "audit.json").read_bytes()),
        "scripts": {k: sha((HERE / k).read_bytes()) for k in ("patrol_consent.py", "patrol_ruling.py")},
        "files": files,
        "comparisons": tables["history"][-1]["n"],
        "reversals": len(tables["opposite"]),
        "both": sum(r["both"] for r in tables["opposite"]),
    }
    (dest / "audit.json").write_text(json.dumps(meta, indent=2, sort_keys=True) + "\n")
    print(result, meta["comparisons"], meta["reversals"], meta["both"])


if __name__ == "__main__":
    report(*map(Path, sys.argv[1:]))
