"""Run the historical named challenges from their rules and eligible subjects."""

from __future__ import annotations

import csv
import gzip
from pathlib import Path


def challenge_rows(work):
    from dpr import tarrasque_reference as probe
    from dpr.lightning_ring_ex import ex_witnesses
    from dpr.resource_matrix.subclasses import deployment_ex as cases
    from dpr.tarrasque_spells import spell_candidates
    from dpr.tarrasque_weapons import weapon_candidates

    work = Path(work)
    work.mkdir(parents=True, exist_ok=True)
    direct = cases.named_rows()
    target = work / "burst.csv.gz"
    with gzip.open(target, "wt", encoding="utf-8", newline="") as stream:
        out = csv.writer(stream)
        out.writerow((*probe.COMMON, "候选类别", *probe.RESULT))
        for key, scope, cls_name, label, cls, spec in probe.subjects():
            for lane in probe.LANES:
                meta = (key, scope, cls_name, label, 20, probe.CN[lane], 5 if lane == "close_burst" else 60)
                for kind, source in (("本体武器／徒手", weapon_candidates), ("本体施法", spell_candidates)):
                    for item in source(cls, spec, lane):
                        out.writerow((*meta, kind, *probe.candidate_values(item)))
    direct.extend(cases.named_burst_reference(target))
    from .observations import put

    rows = [*direct, *cases.inherited_conditions(direct), *ex_witnesses(), *cases.stage_rows()]
    put(work / "challenges.json.gz", rows)
    return rows
