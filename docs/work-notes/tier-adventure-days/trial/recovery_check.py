"""恢复量上界校验。只允许复用经证明不受这一个 HP 修正影响的等级。"""
import gzip
import hashlib
import json
from pathlib import Path
import subprocess
from calculate import CACHE,HERE,csv_out

def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()

def check_and_refresh():
    src=HERE/"combat.mjs";now=src.read_bytes()
    fixed=b'Math.min(day.party[j].p.hp,day.rd[index].sum(2*pay[1],4)+p.prime)'
    earlier=b'day.rd[index].sum(2*pay[1],4)+p.prime'
    assert now.count(fixed)==1
    prior=hashlib.sha256(now.replace(fixed,earlier)).hexdigest()
    bounds={};impacted=[]
    for lv in range(1,21):
        data=json.loads(gzip.decompress((CACHE/f"level-{lv}.json.gz").read_bytes()))
        profiles=data["profiles"]
        low=min(10+(lv-1)*6,13+(lv-1)*8,min(a["hp"] for a in profiles))
        high=max(8*max([i for i,val in enumerate(a["slots"],1) if val]+[1])+a["prime"] for a in profiles)
        bounds[lv]=(low,high)
        if high>low:impacted.append(lv)
    assert impacted==[1]
    register=[]
    for tag in ("measured","rush","open","repeat"):
        folder=CACHE/"final"/tag;file=folder/"run.json"
        if (folder/"in-progress.json").exists():raise ValueError(f"{tag} 仍在运行")
        receipt=json.loads(file.read_text("utf8"))
        if receipt["combat.mjs"] not in {sha(src),prior}:raise ValueError(f"{tag} 有其他物理差异，须全量复算")
        for n in ("actors.mjs","actions.mjs","high.mjs","finale.mjs","roll.mjs","scenes.mjs","inputs.py","run.py"):
            assert sha(HERE/n)==receipt[n],(tag,n)
        for lv in range(1,21):
            assert sha(CACHE/f"level-{lv}.json.gz")==receipt["inputs"][str(lv)]
        assert sha(CACHE/"world.json.gz")==receipt["world.json.gz"]
        params=receipt["params"];policy=params["policies"]
        expected_policy=sha(CACHE/policy/"run.json") if policy else None
        needs=receipt["combat.mjs"]!=sha(src) or receipt["policy_receipt"]!=expected_policy
        old_hash=sha(file);before={lv:sha(folder/f"level-{lv}.json.gz") for lv in range(1,21)}
        if needs:
            cmd=["node",str(HERE/"roll.mjs"),"levels=1",*(f"{k}={params[k]}" for k in ("run","n","screen","seed","condition","train"))]
            if policy:cmd.append("policies="+policy)
            subprocess.run(cmd,check=True)
            receipt["combat.mjs"]=sha(src);receipt["policy_receipt"]=expected_policy
            receipt["HP上界复核"]={"原记录SHA256":old_hash,"先前代码SHA256":prior,"重跑等级":impacted,
                "其余等级":"所有候选配置的最大可能治疗量不超过任何现场队员生命上限。骰流、分工与后续库存相同。"}
            tmp=folder/"checked-receipt.tmp"
            tmp.write_text(json.dumps(receipt,ensure_ascii=False,indent=2)+"\n",encoding="utf8");tmp.replace(file)
        for lv in range(1,21):
            current=sha(folder/f"level-{lv}.json.gz")
            if lv not in impacted:assert before[lv]==current
            register.append((tag,lv,*bounds[lv],"一级实跑" if lv in impacted else "同模型或上界证明",current))
    csv_out("recovery-check.csv",["批次","等级","在场最低HP上限","任意槽和属性的治疗上界","核查方法","结果文件SHA256"],register)
    print("4 批的 1 级结果与 2–20 级治疗上界均核对完毕。")
if __name__=="__main__":check_and_refresh()
