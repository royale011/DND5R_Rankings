"""Check effective on/off payments on every source sheet and cross-validate Python and JS."""
from collections import Counter
import json
import subprocess
from library import HERE,TMP,write
from barbs_inputs import WORK, packed
from barbs_profiles import FIELDS, SPELL, normalize_profile, receipt


def run():
    output=[];sources=Counter();checks={};seen=Counter()
    for group,root in (("official",WORK/"inputs-annotated/official"),("final-production",TMP/"parity/production"),("final-shelves",TMP/"parity/shelves")):
        for lv in range(1,21):
            d=packed(root/f"level-{lv}.json.gz");sig=[]
            for r in d["profiles"]:
                original=normalize_profile(r,"legacy")
                on=normalize_profile(r,"on");off=normalize_profile(r,"off");pay=receipt(original)
                old_known=original.get("known",());selected=SPELL in on.get("known",())
                if SPELL in off.get("known",()) or SPELL in off.get("free",()):raise ValueError(("撤术仍占用",group,lv))
                if SPELL in old_known or SPELL in on.get("free",()):
                    if normalize_profile(on,"legacy")!=original:raise ValueError(("无法恢复旧卡",group,lv))
                    if len(on.get("releasable",()))!=len(original.get("releasable",())):raise ValueError(("普通法术数量改变",group,lv))
                    sources[(group,lv,pay["policy"],pay["payer"])]+=1
                    # The complete ordered fields that can change, including an independent class grant.
                    small={k:original[k] for k in ("cls",*FIELDS) if k in original}
                    if original.get("publication"):small["publication"]={"innateKnown":original["publication"].get("innateKnown",[])}
                    key=json.dumps(small,ensure_ascii=False,sort_keys=True,separators=(",",":"))
                    checks.setdefault(key,small)
                sig.append((int(SPELL in old_known),int(selected),int(SPELL in on.get("free",())),
                            int(pay["policy"]=="inherited" and bool(pay["payer"])),int(selected and SPELL in on["releasable"])))
            for k,windows in d["families"].items():
                for win,stocks in enumerate(windows):
                    low=[0.]*5;high=[0.]*5
                    for stock,opts in enumerate(stocks):
                        for ids,w in opts:
                            for j in range(5):
                                v=[sig[i][j] for i in ids];p=d["gearWeights"][stock]*w
                                low[j]+=p*min(v);high[j]+=p*max(v)
                    output.append((group,k,lv,win,*low,*high));seen[group]+=1
    cards=list(checks.values())
    for i in range(0,len(cards),256):
        batch=cards[i:i+256]
        js=json.loads(subprocess.run(["node",str(HERE/"barbs_probe_profiles.mjs")],input=json.dumps(batch,ensure_ascii=False).encode(),
                                     capture_output=True,check=True).stdout)
        py=[[normalize_profile(c,m) for m in ("legacy","on","off")] for c in batch]
        if py!=js:raise ValueError(("跨语言普通卡不符",next((n for n,(a,b) in enumerate(zip(py,js)) if a!=b),None),i))
    cols=("旧版常备","新卡常备","真实免槽","修复了继承叠加","实际普通格")
    write("barbs-preparations.csv.gz",["输入组","身份","等级","准备窗口",*[k+"下界" for k in cols],*[k+"上界" for k in cols]],output)
    write("barbs-payment-sources.csv",["输入组","等级","名额判例","被替换法术","档案配置数"],[(*k,v) for k,v in sorted(sources.items())])
    print("支付名额、独立赠予与三态可逆：",dict(seen),"跨语言逐表",len(cards),flush=True)


if __name__=="__main__":run()
