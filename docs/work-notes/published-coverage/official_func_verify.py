"""Validate independent dice receipts and compare with the prior official trial."""
from collections import Counter,defaultdict
from statistics import mean
from pathlib import Path
import json,hashlib
from official_func_summary import HERE,ROOT,CACHE,FIELD,DAYS,SORROW,RETIRE,ALL,SUBJECTS,levels,read,rows,export

def sha(p):
    with p.open("rb") as f:return hashlib.file_digest(f,"sha256").hexdigest()
def main():
    basic={(r["身份"],int(r["Tier"])):r for r in rows(HERE/"official-functional.csv")}
    old={(r["身份"],int(r["Tier"])):r for r in rows(FIELD/"scores.csv")}
    assert len(basic)==4*len(SUBJECTS)==604
    assert {s for s,t in basic}-{s for s,t in old}=={SORROW}
    assert {s for s,t in old}-{s for s,t in basic}=={RETIRE}
    legacy=defaultdict(lambda:[0.,0.]);next_key=("混合","诗人")
    for r in rows(FIELD/"contributions.csv.gz"):
        if r["模块"]!="伤害":continue
        for i,c in enumerate(next_key):
            label="混合" if i==0 else "诗人队"
            # Original six and the four-location exposures occupy 5% each.
            legacy[r["身份"],int(r["Tier"])][i]=float(r["五日版"+label+"贡献pp"])*.5+float(r["新场合"+label+"贡献pp"])
    audit=[];table=[]
    for (k,t),r in basic.items():
        old_key="Fighter" if k==SORROW else k
        earlier=old[old_key,t]
        values=[];change=[]
        for i,label in enumerate(next_key):
            subtotal=sum(float(r[c+label+"贡献pp"]) for c in ("五日","十七岗位","控制题"))
            assert abs(subtotal-float(r["九成"+label+"净增pp"]))<1e-9
            name="混合队净增pp" if i==0 else "诗人队净增pp"
            before=float(earlier[name])-legacy[old_key,t][i]
            change.append(subtotal-before)
            values.extend((before,subtotal,subtotal-before))
        audit.append([k,t,old_key,*values,mean(change)])
        if k==SORROW:
            against=basic["Fighter",t]
            diff=mean(float(r["九成"+lab+"净增pp"])-float(against["九成"+lab+"净增pp"]) for lab in next_key)
            table.append([t,k,diff])
    export("official-functional-changes.csv","身份 Tier 旧版本对照 旧混合九成pp 本批混合九成pp 混合差pp 旧诗人九成pp 本批诗人九成pp 诗人队差pp 两队平均差pp".split(),audit)
    for local,expected in [(HERE/"official-days.csv.gz",len(SUBJECTS)*104*2),(HERE/"official-fields.csv.gz",len(ALL)*20*46),
                           (HERE/"official-roles.csv.gz",len(SUBJECTS)*4*17),(HERE/"official-controlled-features.csv.gz",len(SUBJECTS)*4*11),
                           (HERE/"official-ward.csv.gz",len(ALL)*20*16),
                           (HERE/"official-ward-repeat.csv.gz",len(ALL)*20*16),(HERE/"official-recovery.csv.gz",len(ALL)*20)]:
        assert sum(1 for r in rows(local))==expected,(local.name,expected)
    # Check original fixed-profile files against the earlier published receipt.
    frozen=json.loads((FIELD/"run.json").read_text());before=ROOT/"tmp/tier-adventure-days"
    for key,code in frozen["profiles"].items():assert sha(before/f"level-{key}.json.gz")==code
    assert sha(before/"world.json.gz")==frozen["world"]
    inputs=[HERE/p for p in ("official-functional.csv","official-roles.csv.gz","official-days.csv.gz","official-fields.csv.gz",
                             "official-ward.csv.gz","official-ward-repeat.csv.gz","official-alarms.csv.gz","official-recovery.csv.gz",
                             "official-dunamancy-book.csv","nova-impact.csv","official-spell-scope.csv","official-functional-changes.csv")]
    for p in inputs:assert p.stat().st_size>0
    paid_scope={(r["身份"],int(r["等级"])):r for r in rows(HERE/"official-paid-eligibility.csv")}
    assert len(paid_scope)==46*20
    for r in paid_scope.values():
        nominal=float(r["项目先验"]);available=float(r["原成长卡中可替换份额"])
        assert 0<=available<=1+1e-10 and abs(nominal*available-float(r["中心实际份额"]))<1e-10
    sensitivity=list(rows(HERE/"official-paid-sensitivity.csv"))
    assert len(sensitivity)==len(basic)
    for r in sensitivity:
        if (r["身份"],1) not in paid_scope:assert abs(float(r["中心较零差pp"]))<1e-8,r
    inputs += [HERE/n for n in ("official-paid-sensitivity.csv","official-paid-eligibility.csv","official-paid-probes.csv.gz",
                               "official-paid-joint.csv.gz","official-nova-policy-choices.csv","nova-original-policy-impact.csv",
                               "official-drops-feats.csv","nova-amulet.csv","official-gate-inputs.csv.gz","official-gates.csv.gz")]
    for n in ("official-guardians-changes.csv","official-guardians-cells.csv.gz","official-guardians-policy.csv",
              "official-paid-field-endpoints.csv.gz","official-paid-day-endpoints.csv.gz","official-controlled-features.csv.gz",
              "nova-physical-pairs.csv.gz","nova-physical-terms.csv.gz","official-nova-domain-receipts.csv.gz","official-nova-domain-terms.csv.gz",
              "nova-grade-impact.csv"):
        if (HERE/n).is_file():inputs.append(HERE/n)
    report={"identities":len(SUBJECTS),"levels":20,"tiers":4,"published_field_templates":17,
            "day_confirm":2048,"field_confirm":2048,"two_seeds":True,"unchanged_frozen_profiles":20,
            "active_snapshots":sorted({r["运行指纹"] for r in basic.values()}),
            "paid_source_identities":46,"paid_case_cells":40480,"fixed_comparison_seats":True,
            "sorrow_vs_current_fighter_nonDPR_pp":table,"files":{p.name:sha(p) for p in inputs}}
    if (HERE/"nova-grade-impact.csv").is_file():
        from official_func_nova_ablation import KEYS as operators
        from official_func_nova_terms import confirmed
        from official_func_damage_inputs import load as damage_load
        from missions import DAMAGE
        focal=set(operators[1:]);required={(k,l,n) for k in focal for l in range(1,21) for n in DAMAGE}
        normal,signed=damage_load(raw_percentages=True)
        absolutes=HERE/"dpr-nova-off-levels.csv.gz"
        published={(r["身份"],int(r["等级"]),r["分项"]):(float(r["N可归因%"])/100,float(r["own可归因%"])/100)
                   for r in rows(absolutes)} if absolutes.is_file() else {}
        attested={**published,**confirmed(normal,signed,published)}
        assert required<=normal.keys() and required<=attested.keys()
        full=HERE/"official-totals.csv"
        current={(r["身份"],int(r["Tier"])):r for r in rows(full if full.is_file() else HERE/"official-totals-ready.csv")}
        grades=list(rows(HERE/"nova-grade-impact.csv"))
        assert len(grades)==20 and {(r["身份"],int(r["Tier"])) for r in grades}=={(k,t) for k in focal for t in range(1,5)}
        for r in grades:
            q=current[r["身份"],int(r["Tier"])]
            assert (r["有新星分"],r["有新星档"],r["常规资格上限"])==(q["综合定档分"],q["档位"],q["资格上限"])
            assert (r["有新星档"]!=r["关闭新星档"])==(r["单独新星是否改变字母"]=="True")
        report["nova_all_grades_verified"]={"physical_cells":len(required),"grades":len(grades),
            "changed_grades":sum(r["单独新星是否改变字母"]=="True" for r in grades)}
    composite=None
    if (HERE/"official-totals-run.json").is_file():
        from official_func_total_manifest import public_inputs
        composite,score_tags=public_inputs()
        score_manifest=json.loads((HERE/"official-totals-run.json").read_text("utf8"))
        assert len(composite)==18120
        report["sealed_composite"]={"identity":score_manifest["identity"],"tier_scores":604,"N_own_cells":len(composite)}
    if (HERE/"dpr-run.json").is_file() and (HERE/"dpr-levels.csv.gz").is_file():
        from unittest.mock import patch
        import official_func_damage_inputs as damage_source
        with patch.object(damage_source,"ACTIVE",HERE/"not-a-local-run.json"):
            manifest=damage_source.public_manifest()
            numeric,receipt=damage_source.load(with_partial=False,raw_percentages=True)
        assert damage_source.all_component_cells(SUBJECTS,__import__('missions').DAMAGE,numeric)
        if composite is not None:
            assert (score_tags["rules"],score_tags["dice"])==(receipt["rules"],receipt["dice"])
            for k,v in composite.items():
                if numeric.get(k)!=v:raise ValueError(("全机会与独立封版个人数值不符",k,v,numeric.get(k)))
            report["sealed_composite"]["final_DPR_values_verified"]=2*len(composite)
        for n,fingerprint in manifest["sha256"].items():
            item=(HERE/n).resolve()
            if not item.is_relative_to(HERE.resolve()):raise ValueError(("公共签名文件越出目录",n))
            assert sha(item)==fingerprint,(n,"公共DPR附件哈希不符")
        report["offline_dpr_verified"]={"manifest":"dpr-run.json","rules":receipt["rules"],"dice":receipt["dice"],
                                       "level_cells":len(numeric),"signed_files":len(manifest["sha256"])}
    from official_func_controls import publish_bytes
    publish_bytes(HERE/"official-functional-validation.json",(json.dumps(report,indent=2,ensure_ascii=False)+"\n").encode("utf8"))
    print("覆盖",len(basic),"阶段，独立校验通过。",flush=True)
if __name__=="__main__":main()
