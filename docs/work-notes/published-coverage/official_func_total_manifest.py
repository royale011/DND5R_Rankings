"""Seal or verify the complete official composite before the all-opportunity damage display."""
from decimal import Decimal
from pathlib import Path
import hashlib
import json
from official_func_controls import HERE, export, publish_bytes

PROJECT = HERE.parents[2]
FIELD = HERE.parent / "tier-adventure-days/field-trial"
TOTAL = "official-totals.csv"
PERSONAL = "official-totals-damage-inputs.csv.gz"
EVIDENCE = "official-totals-qualification-inputs.csv.gz"
MANIFEST = "official-totals-run.json"
COLUMNS = "身份 本职 Tier 混合净增pp 诗人队净增pp 两队平均pp DPR混合贡献pp DPR诗人贡献pp 资格上限 综合定档分 档位 原分 原档位 高档见证".split()


def sha(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def encoded(number):
    s = format(number, "f")
    s = s.rstrip("0").rstrip(".") if "." in s else s
    return "0" if s in ("-0", "") else s


def compare_totals(expected):
    from official_func_summary import rows
    actual = {(r["身份"], int(r["Tier"])): r for r in rows(HERE / TOTAL)}
    assert len(actual) == len(expected) == 604
    for record in expected:
        key = record[0], int(record[2])
        saved = actual[key]
        for i, col in enumerate(COLUMNS):
            if i in {3, 4, 5, 6, 7, 9, 11} and record[i] != "":
                if Decimal(str(record[i])) != Decimal(saved[col]):
                    raise ValueError(("独立定档数值不符", key, col, record[i], saved[col]))
            elif str(record[i]) != saved[col]:
                raise ValueError(("独立定档身份或档位不符", key, col, record[i], saved[col]))


def seal(out, raw, receipt, roster, axes, functional, kept, passes):
    expected = {(k, l, n) for k in roster for l in range(1, 21) for n in axes}
    required = {(k, t) for k in roster for t in range(1, 5)}
    assert len(roster) == 151 and len(expected) == 18120 and expected <= raw.keys()
    assert len(out) == 604 and {(r[0], r[2]) for r in out} == required
    assert not receipt["functional_source_update_pending_tiers"] and len(receipt["included_functional_snapshots"]) == 1
    for r in out:
        assert all(r[i] != "" for i in (3,4,5,6,7,8,9,10))
    tags = receipt["rules"], receipt["dice"]
    manifest_path = HERE / MANIFEST
    if manifest_path.is_file():
        old = json.loads(manifest_path.read_text("utf8"))
        same = (old["rules"], old["dice"], old["functional_snapshot"]) == (*tags, receipt["included_functional_snapshots"][0])
        if same and (HERE / TOTAL).is_file():
            compare_totals(out)
            earlier,_=public_inputs()
            if any(raw[k]!=earlier[k] for k in expected):raise ValueError("已发布个人伤害与本次签出不一致")
            return old
    export(PERSONAL, "身份 本职 Tier 等级 分项 N可归因% own可归因% 规则指纹 投骰指纹".split(),
           ((k, roster[k], 1+(l>=5)+(l>=11)+(l>=17), l, name, *map(encoded, raw[k,l,name]), *tags)
            for k in sorted(roster) for l in range(1,21) for name in axes))
    export(TOTAL, COLUMNS, sorted(out,key=lambda r:(r[0],r[2])))
    compare_totals(out)
    evidence=[]
    for k in sorted(roster):
        for l in range(1,21):
            t=1+(l>=5)+(l>=11)+(l>=17)
            q=functional[k,t]
            evidence.append((k,roster[k],l,t,q["九成混合净增pp"],q["九成诗人净增pp"]," / ".join(sorted(kept[k,l])),
                             " / ".join(sorted(passes[k,l])),q["运行指纹"]))
    export(EVIDENCE,"身份 本职 等级 Tier 九成混合净增pp 九成诗人净增pp 复测前具名见证 已验证见证 运行指纹".split(),evidence)
    deps = [HERE / f for f in (TOTAL, PERSONAL, EVIDENCE)]
    deps += [FIELD / "conversion.csv", FIELD / "scores.csv"]
    hashes = {p.relative_to(PROJECT).as_posix(): sha(p) for p in deps}
    identity = hashlib.sha256(json.dumps((tags, receipt["included_functional_snapshots"][0], hashes),
                                         sort_keys=True,separators=(",", ":")).encode()).hexdigest()
    m = {"identity":identity,"rules":tags[0],"dice":tags[1],"functional_snapshot":receipt["included_functional_snapshots"][0],
         "identities":151,"tiers":4,"complete_tier_scores":604,"level_lane_cells":18120,"unrounded_personal_values":36240,
         "two_party_seats":True,"score_file":TOTAL,"personal_inputs":PERSONAL,"functional_inputs":EVIDENCE,"sha256":hashes,
         "initial_source_files":{n:sha(HERE/n) for n in ("official-functional.csv","official-gates.csv.gz","official-gate-inputs.csv.gz")}}
    publish_bytes(manifest_path,(json.dumps(m,ensure_ascii=False,indent=2)+"\n").encode())
    return m


def public_inputs():
    from official_func_summary import rows, DAMAGE
    from official_func_damage_inputs import merge
    m=json.loads((HERE/MANIFEST).read_text("utf8"))
    for rel, expected in m["sha256"].items():
        path=(PROJECT/rel).resolve()
        if not path.is_relative_to(PROJECT.resolve()) or sha(path)!=expected:
            raise ValueError(("综合定档封版文件哈希不符", rel))
    identity=hashlib.sha256(json.dumps(((m["rules"],m["dice"]),m["functional_snapshot"],m["sha256"]),
                                       sort_keys=True,separators=(",", ":")).encode()).hexdigest()
    assert identity==m["identity"]
    packed=list(rows(HERE/PERSONAL))
    assert len(packed)==18120 and {(r["规则指纹"],r["投骰指纹"]) for r in packed}=={(m["rules"],m["dice"])}
    values={};parents={}
    assert merge(packed,PERSONAL,values,parents)==(18120,0)
    roster={r["身份"] for r in packed}
    assert len(roster)==151 and all((k,l,n) in values for k in roster for l in range(1,21) for n in DAMAGE)
    return {k:v[1] for k,v in parents.items()},dict(rules=m["rules"],dice=m["dice"],files=[],unique=len(values),
                                                    excluded_other_or_unmarked_revision=[])


def public_functional():
    from collections import defaultdict
    from official_func_summary import rows
    raw={};kept=defaultdict(set);passes=defaultdict(set)
    evidence=list(rows(HERE/EVIDENCE))
    assert len(evidence)==len({(r["身份"],int(r["等级"])) for r in evidence})==3020
    for r in evidence:
        k,l,t=r["身份"],int(r["等级"]),int(r["Tier"])
        assert t==1+(l>=5)+(l>=11)+(l>=17)
        summary={col:r[col] for col in ("身份","本职","Tier","九成混合净增pp","九成诗人净增pp","运行指纹")}
        assert raw.setdefault((k,t),summary)==summary
        kept[k,l].update(filter(None,r["复测前具名见证"].split(" / ")))
        passes[k,l].update(filter(None,r["已验证见证"].split(" / ")))
    return raw,kept,passes


def verify_final_dpr():
    """Cross-check directly against the public final files, even after the working queues are removed."""
    from official_func_damage_inputs import public_manifest, merge
    from official_func_summary import rows, DAMAGE
    frozen, score = public_inputs()
    final = public_manifest()
    if (score["rules"], score["dice"]) != (final["rules"], final["dice"]):
        raise ValueError("完整伤害表与综合定档的规则或投骰版本不同")
    for name,digest in final["sha256"].items():
        candidate=(HERE/name).resolve()
        if not candidate.is_relative_to(HERE.resolve()) or sha(candidate)!=digest:
            raise ValueError(("正式DPR附件哈希不符",name))
    data=list(rows(HERE/"dpr-levels.csv.gz"))
    if not data:raise ValueError("完整伤害表无逐级数据")
    if "规则指纹" in data[0] or "投骰指纹" in data[0]:
        assert {(r["规则指纹"],r["投骰指纹"]) for r in data}=={(final["rules"],final["dice"])}
    values={};parents={}
    count,_=merge(data,"dpr-levels.csv.gz",values,parents)
    names={k[0] for k in values}
    assert len(names)==final["identities"] and count==final["levels"]==len(names)*20*len(DAMAGE)
    assert all((k,l,n) in values for k in names for l in range(1,21) for n in DAMAGE)
    for k,v in frozen.items():
        if k not in parents or parents[k][1]!=v:
            raise ValueError(("正式全机会与已封版N/own不符",k,v,parents.get(k)))
    print("完整DPR",count,"个逐级单元与公开校验和已核；其中官方",len(frozen),"格的",2*len(frozen),"个未舍入个人量逐项相同。",flush=True)
