"""Join complete matched receipts as soon as each independently running batch finishes."""
import argparse,gzip,json,time
from pathlib import Path
from official_func_run import CACHE,HERE

def done(path,field=None):
    if not path.is_file():return False
    if field is None:return True
    try:return bool(json.loads(path.read_text("utf8")).get(field))
    except (OSError,json.JSONDecodeError):return False

def await_material(fn):
    while not fn():time.sleep(15)

def start():
    p=argparse.ArgumentParser();p.add_argument("--with-damage",action="store_true")
    p.add_argument("--resume-join",action="store_true",help="复核当前试验身份和全部中央数后，跳过已经签出的敏感性和端点写出")
    args=p.parse_args()
    primary=(CACHE/"revision.txt").read_text().strip();base=CACHE/"revisions"/primary
    def paths():
        if not all(done(CACHE/f) for f in ("dunamancy.json","nova-usage.json","nova-policy-request.json","paid-official.json","guardians.json")):return False
        s=json.loads((CACHE/"dunamancy.json").read_text("utf8"))
        n=json.loads((CACHE/"nova-usage.json").read_text("utf8"))
        decision=CACHE/"nova-policy"/json.loads((CACHE/"nova-policy-request.json").read_text("utf8"))["revision"]
        paid=CACHE/"paid-official"/json.loads((CACHE/"paid-official.json").read_text("utf8"))["revision"]
        guardians=CACHE/"guardians"/json.loads((CACHE/"guardians.json").read_text("utf8"))["revision"]
        return (done(base/"completion.json") and done(CACHE/"schools"/s["revision"]/"run.json","complete") and
                done(CACHE/"nova-ablation"/primary/"complete.json") and done(CACHE/n["folder"]/"run.json") and
                done(CACHE.parent/"controls/run.json") and done(CACHE/"grave.json","complete") and
                done(decision/"run.json","complete") and done(paid/"run.json","complete") and done(paid/"controls/run.json") and
                done(paid/"dispel.json","complete") and done(paid/"nova-guard/run.json") and done(paid/"bard-count.json","complete") and
                done(guardians/"run.json","complete"))
    await_material(paths)
    from official_func_summary import ratings,rows
    from official_func_nova_impact import run as impact
    from official_func_sources import run as sources
    from official_func_verify import main as verify
    from official_func_report import run as report
    from official_paid_sensitivity import run as frequencies
    from official_paid_receipts import run as paid_receipts
    from official_guardians_evidence import run as guardians_proof
    if args.resume_join:
        from official_func_summary import rows
        public={(r["身份"],r["Tier"]):r for r in rows(HERE/"official-functional.csv")}
        sensitivity={(r["身份"],r["Tier"]):r for r in rows(HERE/"official-paid-sensitivity.csv")}
        expected=[primary,*[json.loads((CACHE/f).read_text("utf8"))["revision"] for f in
                ("dunamancy.json","nova-policy-request.json","paid-official.json","guardians.json")]]
        assert public.keys()==sensitivity.keys() and len(public)==604
        for k,r in public.items():
            assert r["运行指纹"].split("+")==expected
            cost=(float(r["九成混合净增pp"])+float(r["九成诗人净增pp"]))/2
            assert abs(cost-float(sensitivity[k]["中心九成pp"]))<1e-10
    else:
        sources();guardians_proof();frequencies();paid_receipts()
    impact(True);impact();verify();report()
    print("官方九成与单机制反事实已发布",flush=True)
    if args.with_damage:
        ordered=HERE/"dpr-nova-off-levels.csv.gz"
        from official_func_damage_inputs import all_component_cells,load as signed_damage,PendingSignatures,public_manifest
        from official_func_summary import SUBJECTS,DAMAGE
        last=None;available=False
        def full_components():
            nonlocal last,available
            files=[HERE/n for n in ("dpr-levels.csv.gz","dpr-ready-levels.csv.gz","dpr-certified-lanes.csv.gz")]
            stamp=tuple((f.stat().st_size,f.stat().st_mtime_ns) if f.is_file() else None for f in files)
            if stamp!=last:
                try:available=all_component_cells(SUBJECTS,DAMAGE,signed_damage()[0])
                except (PendingSignatures,EOFError,OSError):available=False
                last=stamp
            return available
        await_material(full_components)
        frequencies();verify();report()
        print("全部综合定档所需N/own已签，公布完整分档",flush=True)
        def complete_dpr():
            if not done(ordered) or not done(CACHE/"nova-peer-ablation"/primary/"run.json"):return False
            try:
                from official_func_nova_ablation import KEYS
                keys={(r["身份"],r["等级"],r["分项"]) for r in rows(ordered) if r["身份"] in KEYS[1:]}
                return len(keys)==(len(KEYS)-1)*20*6
            except (EOFError,OSError,KeyError):return False
        await_material(complete_dpr)
        from official_func_nova_grade import run as grades
        from official_func_totals_ready import run as complete_tiers
        grades();verify();report();complete_tiers()
        print("含六项DPR及撤术资格重测的完整定档已发布",flush=True)
        await_material(lambda:done(HERE/"dpr-run.json") and done(HERE/"dpr-levels.csv.gz"))
        public_manifest();complete_tiers();verify()
        print("正式DPR全机会百分数与公共清单SHA已复核",flush=True)
if __name__=="__main__":start()
