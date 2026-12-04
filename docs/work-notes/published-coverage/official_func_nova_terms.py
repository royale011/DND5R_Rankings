"""Reweight Holy Nova's paired terms in official order and replay exceptional personal menus."""
import argparse
import csv
import hashlib
import json
import math
import os
from pathlib import Path
from decimal import Decimal
from tempfile import gettempdir
from collections import Counter
from official_func_damage_inputs import revision
from official_func_controls import HERE, ROOT, export

AUDITED = ("52ca0263c602ca2e", "0cd4cb57a7bde991")
PAIR_SCOPE_HASH = "f22df4fba3702d322d5c4c59dbe8983b7df0ca37d3b86a6b701ca6d1c3771bd0"
WORK = ROOT / "tmp/published-coverage/official/nova-physical"


def replay(identity, level, lanes, mode):
    from official_damage import CACHE, OPTIONAL_RULES_DICE, HIST_DICE
    from official_damage_nova_pair import obsolete_spell_off
    from official_damage_personal import evaluate
    from dpr.resource_matrix.subclasses import measure
    from dpr.resource_matrix.subclasses.adoption import probabilities
    from dpr.resource_matrix.subclasses.deployment import preparation
    from dpr.resource_matrix.subclasses.catalog import catalog
    from dpr.resource_matrix import engine
    from dpr.resource_matrix.model import LANES

    assert revision() == AUDITED
    if mode == "off":
        obsolete_spell_off()
    cls = identity.split("/")[0]
    spec = next((s for s in catalog() if s.key == identity), None)
    assert identity == cls or spec is not None
    initial = {lane: engine.native(cls, level, lane) for lane in LANES}
    stem = identity.replace("/", "_") + f"-{level}-{mode}"
    WORK.mkdir(parents=True, exist_ok=True)
    priors = [CACHE / ("dice-" + rev) / f"{cls}-{level}.sqlite3"
              for rev in dict.fromkeys((AUDITED[1], *sorted(OPTIONAL_RULES_DICE)))]
    priors += [Path(gettempdir()) / "dnd5r-official-dpr" / ("dice-" + HIST_DICE) / f"{cls}-{level}.sqlite3"]
    # The official event stores are opened read-only by JobCache. New events
    # are written only to this check's separate per-process database.
    sampler = measure.JobCache(WORK / (stem + f"-{os.getpid()}.sqlite3"), priors)
    terms = []
    try:
        for option, weight in probabilities(cls, level, spec).items():
            ports = measure.make_portfolios(cls, level, spec, option, initial)
            scope = preparation(cls, level, spec, option)
            for lane in lanes:
                data = evaluate(cls, level, lane, ports, scope, sampler)
                terms.append({"lane": lane, "option": option, "weight": weight, "values": data})
    finally:
        sampler.close()
    def summed(lane):
        return [math.fsum(r["weight"] * r["values"][i] for r in terms if r["lane"] == lane) for i in range(4)]
    doc = {"identity": identity, "level": level, "mode": mode, "rules": AUDITED[0], "dice": AUDITED[1],
           "terms": terms, "sums": {lane: summed(lane) for lane in lanes}}
    file = WORK / (stem + ".json")
    temp = file.with_suffix(f".tmp-{os.getpid()}")
    temp.write_text(json.dumps(doc, ensure_ascii=False, indent=2) + "\n", encoding="utf8")
    temp.replace(file)
    print(stem, doc["sums"], flush=True)


def collect():
    from official_damage import CACHE
    from dpr.resource_matrix.model import CN
    from dpr.resource_matrix.subclasses.adoption import probabilities
    from dpr.resource_matrix.subclasses.catalog import catalog
    assert revision() == AUDITED
    path = HERE / "dpr-nova-counterfactual.csv"
    with path.open(encoding="utf-8-sig", newline="") as f:
        pairs = list(csv.DictReader(f))
    assert len(pairs) == len({(r["身份"], r["等级"], r["分项"]) for r in pairs}) == 600
    # Only the eligibility and provenance declarations come from this table.
    # The measured numbers below are reconstructed independently per build.
    scope = sorted((r["身份"], int(r["等级"]), r["分项"], r["判定依据"], bool(r["N开%"]), bool(r["own开%"])) for r in pairs)
    assert hashlib.sha256(json.dumps(scope, ensure_ascii=False, separators=(",", ":")).encode()).hexdigest() == PAIR_SCOPE_HASH
    lane_names = {n: lane for lane, n in CN.items()}
    nums, terms = [], []
    leaf = CACHE / "nova-replay"
    specs = {s.key: s for s in catalog()}
    state_by_level, complete = {}, {}
    for delta in WORK.glob("*.json"):
        d = json.loads(delta.read_text("utf8"))
        assert (d["rules"], d["dice"]) == AUDITED
        for lane in d["sums"]:
            complete[d["identity"], d["level"], lane, d["mode"]] = {
                r["option"]: (r["weight"], r["values"]) for r in d["terms"] if r["lane"] == lane}
    def append_terms(who, level, lane, source, cards):
        on = [math.fsum(weight * a[i] for option, weight, a, b in cards) for i in (0, 1)]
        off = [math.fsum(weight * b[i] for option, weight, a, b in cards) for i in (0, 1)]
        nums.append((who, level, CN[lane], source, len(cards), on[0], off[0], on[1], off[1], *AUDITED))
        for opt, weight, a, b in cards:
            terms.append((who, level, CN[lane], source, opt, weight, *a[:2], *b[:2], *a[2:], *b[2:]) if len(a) == 4
                         else (who, level, CN[lane], source, opt, weight, *a, *b, "", "", "", ""))
    for r in pairs:
        who, level, lane = r["身份"], int(r["等级"]), lane_names[r["分项"]]
        if not r["N开%"]:
            assert not r["own开%"] and r["判定依据"] in {"未取得四环", "同固定配置、动作、部署与单体后备"}
            assert float(r["N差pp"]) == float(r["own差pp"]) == 0.
            nums.append((who, level, CN[lane], "同菜单", "", "", "", "", "", *AUDITED))
            continue
        key = who, level, lane
        weights = probabilities(who.split("/")[0], level, specs.get(who))
        if (*key, "on") in complete and (*key, "off") in complete:
            on, off = complete[*key, "on"], complete[*key, "off"]
            assert list(weights) == list(on) == list(off)
            assert all(on[o][0] == w == off[o][0] for o, w in weights.items())
            append_terms(*key, "完整菜单", [(o, w, on[o][1], off[o][1]) for o, w in weights.items()])
            continue
        if level not in state_by_level:
            def read(name):
                return json.loads((leaf / name).read_text("utf8"))
            state_by_level[level] = (read(f"{level}-on-signatures.json"), read(f"{level}-off-signatures.json"),
                                     read(f"state-{level}.json"))
        up, down, values = state_by_level[level]
        assert list(weights) == list(up[who]) == list(down[who])
        if not all(up[who][o][lane] in values and down[who][o][lane] in values for o in weights):
            nums.append((who, level, CN[lane], "待完整菜单", "", "", "", "", "", *AUDITED))
            continue
        cards = [(o, w, values[up[who][o][lane]], values[down[who][o][lane]]) for o, w in weights.items()]
        append_terms(*key, "受限菜单", cards)
    export("nova-physical-pairs.csv.gz",
           "身份 等级 分项 依据 配置数 N开% N关% own开% own关% 规则指纹 投骰指纹".split(), nums)
    export("nova-physical-terms.csv.gz",
           "身份 等级 分项 依据 配置 份额 N开归因% own开归因% N关归因% own关归因% N开原始% own开原始% N关原始% own关原始%".split(), terms)
    print("神圣新星逐配置份额", Counter(r[3] for r in nums), len(terms), flush=True)


def confirmed(raw_percentages, signed, source):
    """Return off-values only when the open menu agrees with the signed, unrounded percentage."""
    from shared import rows
    path = HERE / "nova-physical-pairs.csv.gz"
    if not path.is_file() or (signed["rules"], signed["dice"]) != AUDITED:
        return {}
    absolute = {}
    for r in rows(path):
        if (r["规则指纹"], r["投骰指纹"]) != AUDITED:
            raise ValueError("独立新星配对与本轮版本不同")
        key = r["身份"], int(r["等级"]), r["分项"]
        if key not in raw_percentages:
            continue
        observed = raw_percentages[key]
        if r["依据"] == "同菜单":
            values = observed
        elif r["依据"] in {"受限菜单", "完整菜单"}:
            if (Decimal(r["N开%"]), Decimal(r["own开%"])) != observed:
                continue
            values = (Decimal(r["N关%"]), Decimal(r["own关%"]))
        else:
            continue
        result = tuple(float(v) / 100 for v in values)
        if key in source and source[key] != result:
            raise ValueError(("独立逐卡与已发布撤术复原不同", key, source[key], result))
        absolute[key] = result
    return absolute


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--identity", default="Bard")
    p.add_argument("--level", type=int)
    p.add_argument("--mode", choices=("on", "off"))
    p.add_argument("--lanes", nargs="+")
    p.add_argument("--collect", action="store_true")
    args = p.parse_args()
    if args.collect:
        collect()
    elif args.level and args.lanes and args.mode:
        replay(args.identity, args.level, args.lanes, args.mode)
    else:
        p.error("重演需要等级、分项与开关状态")
