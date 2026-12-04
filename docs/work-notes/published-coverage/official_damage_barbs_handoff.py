"""Transaction metadata for the staged SCC physical run. A partial handoff cannot replace dpr-run.json."""
import argparse
import csv
import gzip
import hashlib
import json
import shutil
from pathlib import Path
from tempfile import NamedTemporaryFile
from official_damage_atomic import replace
from official_damage_barbs_inputs import HERE,ROOT,OUT,SCRATCH,original,rows,key_digest
from official_damage_barbs_kernel import program
from official_damage_barbs_run import stamp
from official_damage_barbs_full import revision
from official_damage_barbs_parent import asset,ARCHIVE

def file_hash(path):
    with path.open("rb") as f:return hashlib.file_digest(f,"sha256").hexdigest()

def export_source():
    return {n:file_hash(HERE/n) for n in ('official_damage_barbs_publish.py','official_damage_barbs_compatible.py',
                                           'official_damage_barbs_outputs.py','official_damage_barbs_handoff.py','official_damage_verify.py')}

def compat_copy(source,target,decompress=False):
    op=gzip.open if decompress else open
    with op(source,"rb") as inp,NamedTemporaryFile(dir=target.parent,delete=False) as out:
        shutil.copyfileobj(inp,out,length=1024*1024);temp=Path(out.name)
    replace(temp,target)
def handoff(complete=False):
    OUT.mkdir(parents=True,exist_ok=True)
    if complete:
        from official_damage_personal_release import official as independent_personal
        verified=independent_personal()
        if not verified or not verified['complete'] or verified['rows']!=18360:raise ValueError('完整资源需要同版个人独立终签')
    ref=asset("dpr-run.json");old=json.loads(ref.read_text("utf8"));expected=set(original())
    personal=OUT/"official-barbs-dpr-personal-ready.csv.gz"
    base="official-barbs-dpr-" if complete else "official-barbs-dpr-full-ready-"
    levels=OUT/(base+"levels.csv.gz")
    def certified(path):
        if not path.is_file():return set()
        hit=set()
        for r in rows(path):
            key=r["身份"],int(r["等级"]),r["lane"]
            if key not in expected or key in hit:raise ValueError(("暂存键或重复",path,key))
            hit.add(key)
        return hit
    pn,fc=certified(personal),certified(levels)
    from official_dpr_party_policies import final_rules,policy
    physical=program()[1];raw_full=revision();full_rule=final_rules(raw_full) if complete else raw_full;personal_rule=stamp()
    perso_meta=OUT/"official-barbs-dpr-personal-metadata.json"
    if not perso_meta.is_file():pn=set()
    else:
        doc=json.loads(perso_meta.read_text("utf8"))
        if doc.get("rules")!=personal_rule or doc.get("dice")!=physical or doc.get("sha256")!=file_hash(personal):pn=set()
    if fc and any(r["规则指纹"]!=full_rule or r["投骰指纹"]!=physical for r in rows(levels)):fc=set()
    files={}
    def attach(role,path,decision,evidence,required=True):
        files[role]={"path":str(path.relative_to(ROOT)).replace("\\","/"),"status":decision if path.is_file() else "等待签收","evidence":evidence,
                     "required":required,"sha256":file_hash(path) if path.is_file() else None}
    attach("适用范围及准备付款",HERE/"official-barbs-dpr-eligibility.csv.gz","四准备窗与实际角色表核对","151个身份×20级×4窗；当期固定配发没有免槽本术。")
    attach("母版等级",asset("dpr-levels.csv.gz"),"原发行封存","153个身份、18,360个等级分项。可按前版ZIP、文件名及SHA恢复。")
    files['母版等级'].update(reference_only=True,archive=ARCHIVE.relative_to(ROOT).as_posix(),member='dpr-levels.csv.gz')
    attach("本人两列",personal,"逐格实测／资格等价",f"{len(pn)}个分项，{len(pn)*2}个N/own数。")
    attach("本人签名",perso_meta,"与当前规则、骰核及文件SHA一致",f"{len(pn)}个本人签出。")
    attach("个人独立网格及逐卡验算",OUT/"official-damage-personal-run.json","与旧数或实付分支的原始小数逐位相符","全153身份×20级×6栏及输入SHA均须能独立重建。")
    attach("等级及归属",levels,"逐固定卡重新加权",f"{len(fc)}个分项；含个人、部署、稀少、丰富与完整支援。")
    attach("阶段",OUT/"official-barbs-dpr-tiers.csv.gz","按实际等级等权复原","153个身份×4阶段×6栏。")
    attach("联合选卡",OUT/(base+"fixed.csv.gz"),"实际付款生涯与原构筑的联合实测","每一原构筑内同时保留实际准备与未准备的正份额。")
    attach("全部部署与机会",OUT/(base+"opportunities.csv.gz"),"逐条件真实数值","完整JSON含十种资源投影、原始/有效伤害和部署份额。")
    attach("物理控制",OUT/"official-barbs-dpr-rules.csv","独立抽样控制","一人、两人、真实当前HP、使用及未使用的下一枚优势。")
    attach("付费后同骰式复用",OUT/"official-barbs-dpr-dice-alias-controls.csv","同种子逐字段相等","两个物理内核分别配对两档样本，保留了额外本人回合、多人付费、灼烧续投、余血和传奇抗性的处理接口。",required=False)
    for path in sorted(OUT.glob('official-barbs-dpr-dice-alias-routes-*.csv')):
        attach('真实路线同骰式 '+path.stem[-12:],path,'实际抽样端点逐字段相等','未用外部缓存时按同一个物理事件重新投骰；原机会费用与构筑仍在逐卡表。',required=False)
    attach('固定豁免的概率复用控制',OUT/'official-barbs-dpr-save-cache-controls.csv','原内核与缓存表达式逐样本相等','两个物理核分别在多目标、新回合与攻击附带豁免的320个原始／规范化输入上对照。',required=False)
    for path in sorted(OUT.glob('official-barbs-dpr-dice-save-cache-*.csv')):
        attach('真实路线概率回放 '+path.stem[-12:],path,'同样本逐字节验证与成对Node处理器计时','只在同一内核至少两张实际卡均参与检验，且精算组总体CPU节省超过4%时启用。',required=False)
    attach("选卡次序",OUT/"official-barbs-dpr-order-controls.csv","正逆序完整实测","原公开求解器、新完整求解器以及独立个人入口复验。")
    attach('圣武士源归属捷径',OUT/'official-barbs-dpr-paladin-owner-controls.csv','9级完整数值及20级实际动作请求相符','双持与盾装两条生涯均逐项回放，混合本体/部署及免费范围伤害保留原归属处理。',required=False)
    attach("适用旧数的范围",OUT/"official-barbs-dpr-unpaid-reuse.csv.gz","按不可能变更的施法者付款状态证明或逐字段实测","每一来源的已签规则与物理骰核分别记录。")
    attach("原条件EX",OUT/"official-barbs-dpr-existing-ex.csv","经原位置与真实成功条件复核","原300尺、骑手同回合、保证伤害、武器d20/反射d6均可追踪。")
    attach("新增流星条件",HERE/"meteor-staff-witness.csv","实测变更","另有1或2名合法支援各付反应/充能；原无支援值复现，没有新增跨50%的目标。")
    attach("新星联合反事实",OUT/"dpr-nova-off-levels.csv.gz","经付费卡开关合并","四个牧师身份均未实备银光，诗人10–20级逐张付费卡核对，1–9级按实际准备资格复原。")
    attach("新星开关配对",OUT/"dpr-nova-counterfactual.csv","同一付款条件的直接比较","五个身份各20级六栏，同时给出开、关及差值。")
    attach("独立新星实测签名",HERE/"official-barbs-nova-run.json","独立复核同一数值版本","保留付费诗人开关的逐卡数值、来源及代码版本。")
    attach("统一格式的固定配置",OUT/"dpr-measured-profiles.csv.gz","按原表头逐行可校验","原固定构筑的份额及按SCC实际准备条件混合的完整值。")
    attach("统一格式的部署",OUT/"dpr-formation-profiles.csv.gz","按原表头逐行可校验","实际固定选择下每一非零部署状态、原始/有效及本体/部署归属。")
    attach('原队友增益的可用动作',OUT/'official-barbs-dpr-party-policy.csv.gz','按真实同费同部署组复核','新增银光或其法杖后，保留原有合法组对优势、强迫豁免和近身暴击的实际选择。')
    attach("全部数值送验",OUT/"dpr-ex-screens.csv","按本次截断前HP实测重筛","固定选卡与每种部署可分别复现，原始伤害达到送验值后再看具名任务成功率。")
    attach("新增数值送验",OUT/"dpr-ex-new-screens.csv","与上一正式数字送验逐格比较","以记录种类、身份、阶段、分项判定是否首次送验。")
    attach("退出票面送验",OUT/"official-barbs-dpr-removed-screens.csv","与上一正式数字送验逐格比较","阈值以上的同一项下统计配置数波动不会被计作新项目。")
    attach("新送验机会界",OUT/"dpr-ex-new-bounds.csv","用相同投影的原始数与取得条件核算","阶段EX仅接受实际具名任务；已知最高档物品的成套要求另给机会界。")
    attach("改变的阶段分项",OUT/"dpr-changes.csv","从此次模型与直接前版逐格比较","差值使用未舍入削血，另保留旧字母。")
    attach("哀恸骑士逐级",OUT/"dpr-sorrow-levels.csv.gz","本次与同版战士逐级比较","同一机会与同一随机样本口径。")
    attach("哀恸骑士各阶段",OUT/"dpr-sorrow-tiers.csv","本次与同版战士按阶段比较","六栏、四阶，另有具名泰拉斯奎击杀对照。")
    pending=[k for k,v in files.items() if v["required"] and not v["sha256"]]
    if complete and (pn!=expected or fc!=expected or pending):raise ValueError(("终版交接未齐",len(pn),len(fc),pending))
    if complete:
        compat_copy(levels,OUT/"dpr-levels.csv.gz")
        compat_copy(OUT/"official-barbs-dpr-tiers.csv.gz",OUT/"dpr-tiers.csv",decompress=True)
        attach("标准等级入口",OUT/"dpr-levels.csv.gz","与本次完整153身份等级表逐字节一致","原项目普通载入名，另留具名SCC来源。")
        attach("标准阶段入口",OUT/"dpr-tiers.csv","逐级有效比例复算","原项目普通载入名。")
    data={"complete":bool(complete),"identities":153,"expectedLevels":len(expected),"expectedOriginalOfficialIdentities":151,
          "personalReady":len(pn),"fullReady":len(fc),"expectedTiers":3672,"seed":7313621,"coarse_samples":256,"final_samples":8192,
          "parent":{"manifest":"dpr-run.json","archive":ARCHIVE.relative_to(ROOT).as_posix(),"archive_sha256":file_hash(ARCHIVE) if ARCHIVE.is_file() else None,"resolved":ref.relative_to(ROOT).as_posix(),
                    "sha256":file_hash(ref),"rules":old["rules"],"dice":old["dice"]},
          "previous_physical":{"rules":old["rules"],"dice":old["dice"]},
          "fixed_input_rule_sha256":key_digest([old["fixed_input_rule_sha256"],full_rule,personal_rule,physical]),
          "submodules":old.get("submodules",{}),
          "rules":full_rule,"base_and_scc_rules":raw_full,"party_policy_rules":policy(),"personal_rules":personal_rule,"dice":physical,"rank_scale":old["rank_scale"],"assets":files,"pending":pending,
          "publication_source_sha256":export_source(),
          "sha256":{Path(v["path"]).name:v["sha256"] for v in files.values() if v["sha256"]}}
    if complete:
        from official_damage_verify import run as verify
        checks=verify(OUT)
        data.update(levels=checks['逐级格'],tiers=checks['阶段格'],fixed_profiles=checks['固定选卡格'],
                    formation_profiles=checks['逐张固定卡核对的场况'],checks=checks,
                    raw_screen_rows=sum(1 for _ in rows(OUT/'dpr-ex-screens.csv')),
                    new_screen_rows=sum(1 for _ in rows(OUT/'dpr-ex-new-screens.csv')),
                    new_general_screen_cells=sum(1 for _ in rows(OUT/'dpr-ex-new-bounds.csv')))
        additions=list(rows(OUT/'dpr-ex-new-screens.csv'))
        data['new_formation_rows_for_previously_screened_cells']=sum(
            r['与旧表及本职的关系']=='该身份的平均配置此前已送验，本次另保留逐部署记录' for r in additions)
    name="dpr-run.json" if complete else "official-barbs-dpr-staging.json"
    with NamedTemporaryFile(dir=OUT,mode="w",encoding="utf8",delete=False) as f:
        f.write(json.dumps(data,ensure_ascii=False,indent=2)+"\n");tmp=Path(f.name)
    replace(tmp,OUT/name)
    print(name,len(pn),len(fc),pending,flush=True)
    return data
if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("--complete",action="store_true");a=p.parse_args();handoff(a.complete)
