"""将当前试算发布到既有单页；历史计算收据与编辑过的其他章节保持各自来源。"""
from pathlib import Path
import re
from calculate import BASE,SUB,SUBS,SUBJECTS,CLASSES
from publish_trial import slug
from seat_score import adventure_panel

def publish():
    heading="## 分阶段冒险日综合定档"
    patches=[]
    for k in SUBJECTS:
        p=BASE/"sheets"/(k+".md") if k in CLASSES else SUB/"reviews"/(slug(SUBS[k])+".md")
        raw=p.read_bytes();text=raw.decode("utf-8")
        lines=adventure_panel(k)
        if not lines:raise ValueError((p,"缺当前四阶段分数"))
        section="\n".join(lines).strip()+"\n"
        if heading in text:
            start=text.index(heading)
            end=re.search(r"^## ",text[start+len(heading):],re.M)
            stop=start+len(heading)+end.start() if end else len(text)
            new=text[:start]+section+("\n" if stop<len(text) else "")+text[stop:]
        else:new=text.rstrip()+"\n\n"+section
        new=new.replace("新试算档（综合定档分）","三日版档（综合定档分）")
        new=new.replace("新试算另用扩展任务和高档资格换算定档分","三日版另用扩展任务和高档资格换算定档分")
        new=new.replace("新试算单列扩展任务后的综合定档分","三日版单列扩展任务后的综合定档分")
        new=new.replace("[新定档分总表和计算口径](../../overall-score-trial/index.md)","[当前冒险日总表](../../tier-adventure-days/trial/index.md) · [三日版口径](../../overall-score-trial/index.md)")
        new=new.replace("[新定档分总表与校准](../../overall-score-trial/index.md)","[当前冒险日总表](../../tier-adventure-days/trial/index.md) · [三日版校准](../../overall-score-trial/index.md)")
        if raw!=new.encode("utf8"):patches.append((p,new.encode("utf8")))
    for p,body in patches:p.write_bytes(body)
    print(f"核对 {len(SUBJECTS)} 张职业单页，更新 {len(patches)} 张。")
if __name__=="__main__":publish()
