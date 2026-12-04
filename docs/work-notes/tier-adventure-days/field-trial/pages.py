"""仅发布当前完整角色总评与前一版的模块差额。"""
import re
from rank import BASE,CLASSES,SUBS,SUBJECTS
from shared import SUB
from publish_trial import slug
from seat_score import field_panel
def main():
    patches=[];heading="## 最终综合定档与岗位差额"
    for k in SUBJECTS:
        p=BASE/"sheets"/(k+".md") if k in CLASSES else SUB/"reviews"/(slug(SUBS[k])+".md")
        text=p.read_text(encoding="utf8");panel=field_panel(k)
        if not panel:raise ValueError((p,"包含四个阶段的总分尚未准备好"))
        content="\n".join(panel).strip()+"\n"
        if heading in text:
            start=text.index(heading);next_h=re.search(r"^## ",text[start+len(heading):],re.M)
            end=start+len(heading)+next_h.start() if next_h else len(text)
            new=text[:start]+content+("\n" if end<len(text) else "")+text[end:]
        else:new=text.rstrip()+"\n\n"+content
        new=new.replace("[当前冒险日总表](../../tier-adventure-days/trial/index.md)","[最终综合总表](../../tier-adventure-days/field-trial/index.md) · [只换冒险日的总表](../../tier-adventure-days/trial/index.md)")
        if text!=new:patches.append((p,new))
    for p,v in patches:p.write_text(v,"utf8",newline="\n")
    print(len(SUBJECTS),"份单页已核对，更新",len(patches),"份。")
if __name__=="__main__":main()
