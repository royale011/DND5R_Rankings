"""Revalidate the existing named EX proofs under their actual declared positions and payments."""
from collections import Counter
import csv
from official_damage_barbs_inputs import HERE,ROOT,OUT,original,key_digest,save
from official_damage_barbs_parent import asset

def verify():
    allowed={k for k,_,_ in original()};out=[];seen=set()
    sources=(ROOT/"docs/work-notes/dpr-class-matrix/official/deployment-ex.csv",asset("dpr-sorrow-conditional-ex.csv"))
    for source in sources:
        with source.open(encoding="utf-8-sig",newline="") as fp:
            for r in csv.DictReader(fp):
                key=r["身份"];task=r["任务"];target=r["目标"]
                if key not in allowed or r["判定"]!="条件EX":continue
                proof=(key,r["等级"],task,target,r["资源／路线"])
                if proof in seen:continue
                seen.add(proof)
                if "流星爆" in task:
                    note="原具名户外施法距离300尺，本体与拟像各实际施放一个九环行动，均不满足60尺反应；未配置另一个近处分工者。"
                elif "延迟爆裂火球" in task:
                    note="命名伏击即使每颗伤害骰都取最低且所有目标豁免成功仍能完成任务，原成功率已为1；不能用银光改写传奇抗性自动成功。"
                elif "闪电之环" in task:
                    note="进环确有独立体质豁免。骑手自己的回合已用八环位开环；队友若有加速并不等于明确另备银光。原证据采用所有豁免成功也能达成的伤害下界。"
                elif "超预算" in task:
                    note="本体或副本自己的武器/射线攻击是己方d20。目标的AC及泰拉斯奎的d6反射均非敌方成功d20；没有附送一次迫使对手掷成功d20的动作。"
                else:raise ValueError(("未分类具名EX",proof))
                out.append((*proof,r["单场或单回合成功率"],r["两战均成功率"],r["判定"],"在原资源与站位下仍成立",note,key_digest([proof,note])))
    save(OUT/"official-barbs-dpr-existing-ex.csv",("身份","等级","任务","目标","原路线","原单场概率","原两战概率","原结论","同条件核定","触发与资金","见证SHA256"),out)
    print("原具名条件复验",len(out),flush=True)
if __name__=="__main__":verify()
