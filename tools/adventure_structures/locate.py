"""Isolated locator. It must not write a live release, a grade or a tally."""

import os
import sys
import time
from dataclasses import replace
from pathlib import Path
from unittest.mock import patch

from strength.adventure.chain_catalog import require
from strength.adventure.validation import digest, encode
from strength.damage import rebuild_inputs
from strength.storage import ROOT

from tools.ua_successors import candidates

TARGET = "XUA2026UnderdarkOptions3"


def identify():
    prior = rebuild_inputs.seed()
    starting = time.perf_counter()
    links = [
        u
        for u in candidates(
            ROOT,
            [
                replace(v, checked="- [x]")
                for v in prior
                if v.checked in ("[x]", "- [x]")
            ],
        )
        if u.get("target") == TARGET and u["kind"] == "revision"
    ]
    require(len(links) == 4, "expected four explicit successor links")
    changes = {(z["previous"], z["source"]): z for z in links}
    edited = []
    names = []
    for r in prior:
        hit = changes.get((r.name_en, r.source))
        if hit:
            row = replace(
                r,
                source=hit["target"],
                name_en=hit["next"],
                name_cn=hit["next"],
                checked="- [ ]",
                scale_version="unreviewed",
            )
            names.append(hit["next"].replace(" - ", "/") + "/" + TARGET)
            edited.append(row)
        else:
            edited.append(r)
    names.append("Wizard/Theurgy/Freedom Domain/" + TARGET)
    return links, names, edited, time.perf_counter() - starting


def run(path):
    require(
        Path("/tmp") in ROOT.resolve().parents
        and Path("/tmp") in path.resolve().parents
        and not path.exists()
        and os.environ.get("DND5R_SOURCE_ONLY_ROSTER") == "1",
        "separate source checkout and destination required",
    )
    links, names, edited, t = identify()
    import strength.resources.cold_cards as cc

    # Scope only the proposed identities of this edition. No accepted weights
    # or scores and no lookup of previous ranks are used.
    rows = {}
    start = time.perf_counter()
    with patch.object(rebuild_inputs, "seed", lambda: edited):
        subjects, *_ = cc.modules()
        incoming = {k for k in subjects if k.endswith("/" + TARGET)}
        require(incoming == set(names), "missing or extra active UA seat")
        enrollment = time.perf_counter() - start
        for key in names + [
            n for n in subjects if n == "Druid/Circle of Vermin/DnDBeyondDrops"
        ]:
            tick = time.perf_counter()
            s = subjects[key]
            meta = rows[key] = {
                "source": s.source,
                "features": [[l, v["name"], digest(v)] for l, v in s.features],
                "mapped": s.mapped,
                "levels": [],
            }
            for lv in range(1, 21):
                opts = cc.options(key, lv, 0, 0)
                opts = list(opts)
                require(abs(sum(w for w, r in opts) - 1) < 1e-7, "failed mass check")
                row = [p for w, group in opts for p in group]
                rules = sorted(
                    {
                        v.get("name", "")
                        for p in row
                        for v in (p.get("publication") or {}).get("rules", [])
                    }
                )
                meta["levels"].append(
                    {
                        "lv": lv,
                        "profileCount": len(row),
                        "receipt": digest(opts),
                        "rules": rules,
                        "dex": sorted({p["save"][1] for p in row}),
                        "eye": sorted({p["skills"][5] for p in row}),
                        "speed": sorted({p["speed"] for p in row}),
                    }
                )
            meta["compileSeconds"] = time.perf_counter() - tick
    result = {
        "rankEligible": False,
        "links": links,
        "searchSeconds": t,
        "enrollmentSeconds": enrollment,
        "actors": rows,
    }
    path.write_bytes(encode(result))
    for key in rows:
        print(key, len(rows[key]["features"]), rows[key]["levels"][6])


if __name__ == "__main__":
    run(Path(sys.argv[1]))
