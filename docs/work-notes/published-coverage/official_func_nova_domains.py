"""Independently certify still-missing personal damage cells for three Holy Nova domains."""
import argparse
import hashlib
import json
import math
import os
import sqlite3
from pathlib import Path
from tempfile import gettempdir
from official_damage import CACHE, HIST_DICE, OPTIONAL_RULES_DICE
from official_damage_personal import evaluate
from official_func_damage_inputs import load
from official_func_nova_terms import AUDITED, WORK
from official_func_controls import export
from dpr.resource_matrix import engine
from dpr.resource_matrix.model import LANES, CN
from dpr.resource_matrix.subclasses import measure
from dpr.resource_matrix.subclasses.deployment import preparation
from dpr.resource_matrix.subclasses.catalog import catalog
from dpr.resource_matrix.subclasses.adoption import probabilities

FOCAL = ("Cleric/Discipline Domain/WoW", "Cleric/Life Domain/XPHB", "Cleric/Grave Domain/RHW")
FOLDER = WORK / "domains"


def keyhash(payload):
    return hashlib.sha256(payload).hexdigest()


def run(level):
    FOLDER.mkdir(parents=True, exist_ok=True)
    destination = FOLDER / f"Cleric-{level}.json"
    if destination.exists():
        previous = json.loads(destination.read_text("utf8"))
        if previous["complete"] and (previous["rules"], previous["dice"]) == AUDITED:
            return
    raw, stamp = load(raw_percentages=True)
    assert (stamp["rules"], stamp["dice"]) == AUDITED
    manifest = json.loads((CACHE / "active-run.json").read_text("utf8"))
    specs = {s.key: s for s in catalog()}
    initial = {lane: engine.native("Cleric", level, lane) for lane in LANES}
    priors = [CACHE / ("dice-" + rev) / f"Cleric-{level}.sqlite3"
              for rev in dict.fromkeys((AUDITED[1], *sorted(OPTIONAL_RULES_DICE)))]
    priors += [Path(gettempdir()) / "dnd5r-official-dpr" / ("dice-" + HIST_DICE) / f"Cleric-{level}.sqlite3"]
    sampler = measure.JobCache(FOLDER / f"events-{level}.sqlite3", priors)
    direct = CACHE / manifest["folders"]["Cleric"] / f"Cleric-{level}-lanes.sqlite3"
    lane_db = sqlite3.connect(direct.resolve().as_uri() + "?mode=ro", uri=True, timeout=60) if direct.is_file() else None
    terms = []
    signed = {}
    evaluated = {}
    try:
        for identity in FOCAL:
            owner = specs[identity]
            missing = [l for l in LANES if (identity, level, CN[l]) not in raw]
            if not missing:
                continue
            groups = {lane: [] for lane in missing}
            for opt, w in probabilities("Cleric", level, owner).items():
                portfolio = measure.make_portfolios("Cleric", level, owner, opt, initial)
                scopes = preparation("Cleric", level, owner, opt)
                keys = measure.lane_keys(portfolio, scopes)
                for lane in missing:
                    desc = repr(keys[lane])
                    h = keyhash(desc.encode())
                    if desc not in evaluated:
                        row = lane_db.execute("SELECT value FROM result WHERE key=?", (desc,)).fetchone() if lane_db else None
                        if row:
                            result = json.loads(row[0])
                            values = [result[k][stat] for stat in ("attributed", "pct") for k in ("N", "own")]
                            how = "同输入完整投影"
                        else:
                            values = evaluate("Cleric", level, lane, portfolio, scopes, sampler)
                            how = "完整候选个人投影"
                        evaluated[desc] = values, how
                    values, how = evaluated[desc]
                    terms.append((identity, level, lane, opt, w, h, *values, how))
                    groups[lane].append((opt, w, h, values))
            for lane, group in groups.items():
                values = [math.fsum(w * v[i] for _, w, _, v in group) for i in range(4)]
                proof = keyhash(json.dumps([(o, w, h) for o, w, h, _ in group], separators=(",", ":")).encode())
                signed[identity + "|" + lane] = [[None] * 4 + values, len(group), proof]
            print("配对牧师", level, identity, len(missing), len(evaluated), flush=True)
    finally:
        sampler.close()
        if lane_db:
            lane_db.close()
    body = {"rules": AUDITED[0], "dice": AUDITED[1], "level": level, "method": 3, "complete": True,
            "rows": signed, "terms": terms}
    tmp = destination.with_suffix(f".tmp-{os.getpid()}")
    tmp.write_text(json.dumps(body, ensure_ascii=False, separators=(",", ":")), "utf8")
    tmp.replace(destination)


def publish():
    cells = []
    terms = []
    specs = {s.key: s for s in catalog()}
    for p in sorted(FOLDER.glob("Cleric-*.json")):
        d = json.loads(p.read_text("utf8"))
        assert d["complete"] and (d["rules"], d["dice"]) == AUDITED
        details = {}
        for who, lv, lane, opt, weight, h, *values in d["terms"]:
            assert lv == d["level"] and who in FOCAL and len(h) == 64
            details.setdefault((who, lane), []).append((opt, weight, h, values[:4]))
        for k, (scores, n, proof) in d["rows"].items():
            who, lane = k.split("|")
            group = details.pop((who, lane))
            assert [(o, w) for o, w, _, _ in group] == list(probabilities("Cleric", d["level"], specs[who]).items())
            assert len(group) == n and scores[4:] == [math.fsum(w * v[i] for o, w, h, v in group) for i in range(4)]
            assert proof == keyhash(json.dumps([(o, w, h) for o, w, h, _ in group], separators=(",", ":")).encode())
            cells.append((who, d["level"], CN[lane], *scores[4:], n, proof, *AUDITED))
        assert not details
        for who, lv, lane, *other in d["terms"]:
            terms.append((who, lv, CN[lane], *other))
    export("official-nova-domain-receipts.csv.gz",
           "身份 等级 分项 N可归因% own可归因% N原始% own原始% 实测配置数 完整候选证明 规则指纹 投骰指纹".split(), cells)
    export("official-nova-domain-terms.csv.gz",
           "身份 等级 分项 配置 权重 候选签名 N可归因% own可归因% N原始% own原始% 依据".split(), terms)
    print("牧师子职独立补片", len(cells), len(terms), flush=True)


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--level", type=int, choices=range(7, 21))
    p.add_argument("--publish", action="store_true")
    args = p.parse_args()
    if args.level:
        run(args.level)
    if args.publish:
        publish()
