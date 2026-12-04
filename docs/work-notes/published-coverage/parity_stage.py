"""Stage the current source measurements and their tables before any previous release file is replaced."""
import argparse
from pathlib import Path
from types import SimpleNamespace
import json
from library import HERE,read,write_bytes
from parity_inputs import WORK
from parity_obligations import label,source_manifest


def finalize(root,output,dpr,tiers):
    """Rebuild from immutable runs. The release command separately checks and installs the finished files."""
    from library import TMP
    from parity_controls import adopt
    from parity_observation_archive import assemble as observations
    from parity_settings import publish as regions
    from parity_fixed_controls import check as fixed
    from parity_peer_inputs import controls as refresh_peers,legacy as saved_peers
    from parity_peer_inputs import public as public_peers
    from parity_peer_results import refresh_harm
    from run_trial import digest
    from parity_official_probes import WORK as probes
    from parity_official_results import calculate
    from parity_official_join import join as official
    from parity_official_seal import seal
    from parity_comparison import compare
    from parity_class_duties import calculate as class_duties
    from parity_personal_scores import reconcile
    from parity_branch_harm import publish as personal_damage,early as early_damage,check_orders
    from parity_branch_harm_turns import certify as companion_timing
    from parity_preclass import build as early_characters
    from parity_release import remember,validate
    previous=remember()
    from official_func_damage_inputs import staged as physical_release
    if physical_release(output,raw_percentages=True) is None:
        raise ValueError("银光锐语已改变正式个人伤害，最后汇总需要新签出的整套官方逐级表和阶段表")
    peers=public_peers()
    if peers is None:raise ValueError("十三个官方对手的正式比较记录尚未合齐")
    if peers.get("physicalManifest")!=digest(output/"dpr-run.json"):
        refresh_harm(None)
    early_characters();early_damage();check_orders();companion_timing();personal_damage()
    levels=list(range(1,21));output=output.resolve()
    supplements=((probes.parent/"official-support-controls",(2,5),levels),
                 (probes.parent/"official-help-five",(4,),(5,)))
    calculate(probes.parent/"official-joint",probes.parent/"fixed-bard-probes",output,supplements=supplements)
    refresh_peers();saved_peers.cache_clear()
    adopt(TMP/"parity-joint-controls",root,levels,HERE/"parity-joint-skill-adoption.csv.gz",
          TMP/"warlord-pack-316-current",source_manifest(TMP/"parity-residual"))
    fixed(root,output)
    regions(root,output,levels,[source_manifest(TMP/name) for name in ("specialist-actions","parity-residual")])
    observations(root,output)
    stage("sources",root,output,dpr,tiers,None)
    official(output);seal(output)
    from official_damage_verify import run as check_physics
    physics=check_physics(output)
    if physics["与已冻结综合定档逐位相同的个人数值"]!=36240:raise ValueError("官方逐配置与综合个人输入没有全部闭合")
    write_bytes(output/"parity-official-dpr-verification.json",json.dumps({"sourceManifest":digest(output/"dpr-run.json"),
                "checks":physics},ensure_ascii=False,indent=2).encode("utf8"))
    for phase in ("scores","books","selective","aspects","report"):
        stage(phase,root,output,dpr,tiers,None)
    class_duties(output,output/"official-functional.csv");compare(previous,output)
    reconcile(output,dpr)
    print(validate(output,dpr,tiers),flush=True)


def stage(phase,root,output,dpr,tiers,only):
    output=output.resolve();output.mkdir(parents=True,exist_ok=True)
    if phase=="final":
        finalize(root,output,dpr,tiers);return
    if phase=="sources":
        import source_actions_audit as audit
        from library import write
        audit.write=lambda name,columns,rows:write(output/name,columns,rows)
        audit.export()
        return
    if phase=="raw":
        from archive_results import main
        for group in ((only,) if only else ("production","shelves")):
            main(root/group,label(root,group),group=="shelves",output)
        return
    if phase=="scores":
        from model_scores import run
        run(SimpleNamespace(input=root/"production",label=label(root,"production"),output=output,levels=list(range(1,21)),
                            prior=False,partial=False,expanded_only=False,extension_dpr=dpr,
                            regional_bridge=output/"setting-damage-seat-bridge.csv.gz",
                            regional_deltas=output/"setting-damage-weighted-deltas.csv",
                            official_functional=output/"official-functional.csv",official_dpr=output,current_peers=True))
        return
    if phase=="aspects":
        from aspect_tables import functions,damage,roles,official_ids
        starts=(1,5,11,17)
        eligible={(r["身份"],int(r["Tier"])):starts[int(r["Tier"])-1]+int(r["本阶出版等级数"])-1
                  for r in read(output/"scores.csv")}
        official=official_ids()
        print(functions(eligible,official,output),damage(eligible,official,folder=output,extension_file=tiers),
              roles(eligible,official,output),flush=True)
        return
    if phase=="books":
        from book_comparisons import calculate
        from parity_score_inputs import expansion_lanes
        calculate(root/"production",root/"shelves",label(root,"production"),label(root,"shelves"),release=output,
                  extension=expansion_lanes(dpr),bridge_file=output/"setting-damage-seat-bridge.csv.gz")
        return
    if phase=="selective":
        from parity_selective import score
        score(root,dpr,output)
        return
    if phase=="report":
        from published_rank_report import main
        main("",output)


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("stage",choices=("sources","raw","scores","aspects","books","selective","report","final"))
    p.add_argument("--root",type=Path,default=WORK);p.add_argument("--output",type=Path,default=WORK/"results")
    p.add_argument("--dpr",type=Path,default=HERE/"extension-damage-levels.csv.gz")
    p.add_argument("--tiers",type=Path,default=HERE/"extension-damage-tiers.csv")
    p.add_argument("--group",choices=("production","shelves"))
    a=p.parse_args();stage(a.stage,a.root,a.output,a.dpr,a.tiers,a.group)
