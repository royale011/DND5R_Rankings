"""Host-side preparation of a single ordinary official card and damage lane."""
from __future__ import annotations

import argparse
import gzip
import hashlib
import json
import sys
import time
from functools import cache, lru_cache
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
PUB = ROOT / "docs/work-notes/published-coverage"
sys.path[:0] = [str(PUB), str(ROOT)]

from dpr.resource_matrix import engine, model
from dpr.resource_matrix.subclasses import measure, team_frequency
from dpr.resource_matrix.subclasses.adoption import probabilities
from dpr.resource_matrix.subclasses.catalog import catalog
from dpr.resource_matrix.subclasses.deployment import preparation
from dpr.retained_support import REGISTRY, registered, witnesses
from official_damage_barbs_full import funded_scopes, revision
from official_damage_barbs_inputs import entry, key_digest
from official_damage_barbs_kernel import program
from official_damage_barbs_reserved import portfolio
from official_dpr_party_policies import policy


@cache
def facts(level):
    target = {lane: model.targets()[level, lane] for lane in model.LANES}
    # Keep only the normalized monster population used by the party opportunity
    # model and the rules scalars needed by this solver.
    return {
        "targets": target,
        "pop": {str(t["cr"]): team_frequency.population(str(t["cr"])) for t in target.values()},
        "slots": {c: {str(n): model.slots(c, n) for n in range(1, 21)}
                  for c in [*model.CLASSES, "EldritchKnight"]},
        "spell": {name: [r["level"], r.get("school"), sorted(classes)]
                  for name, (r, classes) in model.spell_data().items()},
    }


@cache
def native(cls, level):
    return {lane: engine.native(cls, level, lane) for lane in model.LANES}


@lru_cache(maxsize=2)
def sheet_parts(identity,level,option):
    cls = identity.split("/")[0]
    spec = next((s for s in catalog() if s.key == identity), None)
    if identity != cls and spec is None:
        raise ValueError(("unrecognized identity", identity))
    if probabilities(cls, level, spec).get(option, 0) <= 0:
        raise ValueError(("inactive fixed card", identity, level, option))
    portfolios = portfolio(identity, level, measure.make_portfolios(cls, level, spec, option, native(cls, level)))
    retained = registered(REGISTRY.stat().st_mtime_ns).get((cls, level), {}) if REGISTRY.is_file() else {}
    for col in model.LANES:
        selected = retained.get((identity, option, col))
        if selected:
            portfolios[col] = [*portfolios[col], *witnesses(cls, level, col, portfolios[col], selected)]
    original_scopes = preparation(cls, level, spec, option)
    funded = funded_scopes(original_scopes, cls, level, spec, option)
    return cls,spec,portfolios,funded,measure.lane_keys(portfolios,original_scopes)


def prepare(identity, level, option, lane, paid=False):
    """Build an input without running any coarse or final projection or querying dice."""
    if lane not in model.LANES or not 1 <= level <= 20:
        raise ValueError((identity,level,lane))
    share,payer,_ = entry(identity,level)
    if paid and (share <= 0 or len(payer) != 1):
        raise ValueError(("no paid SCC seat",identity,level))
    fee = next(iter(payer)) if paid else ""
    cls,spec,portfolios,funded,keys = sheet_parts(identity,level,option)
    rules, physical = revision(), program()[1]
    original_lane = keys[lane]
    key = key_digest([rules, physical, cls, level, repr(original_lane), "external", paid, fee])
    columns = [lane]
    if lane.endswith("aoe"):
        columns.append(lane.replace("aoe", "burst"))
    return {
        "cls": cls, "who": identity, "lv": level, "lane": lane, "option": option,
        "own": paid, "fee": fee, "hash": key, "rules": rules, "dice": physical, "policy": policy(),
        # Keep world iteration order. NULL-certified parents can legitimately have
        # a different last binary digit from a fresh general-case solve.
        "variants": {variant: [[sorted(scope), weight] for scope, weight in states.items()]
                     for variant, states in funded.items()},
        "sample": [256, 8192, engine.SEED],
        "spec": {k: getattr(spec, k) for k in ("cls", "name", "source", "short", "file_class", "cn")} if spec else None,
        "portfolios": {col: [dict(vars(r), access=vars(r.access)) for r in portfolios[col]] for col in columns},
        "facts": facts(level),
    }


def pack(value):
    return gzip.compress(json.dumps(value, ensure_ascii=False, separators=(",", ":"), allow_nan=False).encode(),
                         compresslevel=5, mtime=0)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("identity")
    ap.add_argument("level", type=int)
    ap.add_argument("card")
    ap.add_argument("lane", choices=model.LANES)
    ap.add_argument("out", type=Path)
    ap.add_argument("--paid", action="store_true")
    args = ap.parse_args()
    start = time.perf_counter()
    data = prepare(args.identity, args.level, args.card, args.lane, args.paid)
    body = pack(data)
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_bytes(body)
    print(json.dumps({"h": data["hash"], "packed_sha256": hashlib.sha256(body).hexdigest(),
                      "bytes": len(body), "prepare_seconds": time.perf_counter() - start}))
