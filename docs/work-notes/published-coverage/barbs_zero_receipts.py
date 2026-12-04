"""Certify original-extended switch cells that have no participant or stage capable of a difference."""
from pathlib import Path
import json
from barbs_named_jobs import LROOT,WORK,get_cards,study,jdump
from barbs_named_engine import BASIC,build,sha
from library import write

def run():
    core=build(BASIC);jobs=json.loads((WORK/'published-confirmation-plan.json').read_text('utf8'))['jobs'];rows=[]
    for group,region,lv,n in jobs:
        data=get_cards(group,lv);delta=study([],group,region,lv,'common')
        if delta:continue
        for mode in ('on','off','legacy'):
            for rep in (0,1):
                p=LROOT/'common'/core.name/group/region/f'L{lv}'/f'{mode}-{rep}'/'complete.json'
                if not p.exists():
                    jdump(p,dict(group=group,region=region,lv=lv,branch='common',engine=core.name,mode=mode,rep=rep,
                                index=[],files={},input=data['src'],proof='No affected success, timed feature or automatic failure on these fixed four-seat inputs'))
        rows.append((group,region,lv,len(data['keys']),len(data['sccKeys']),len(data['clockKeys']),data['src']))
    write('barbs-original-no-change-scopes.csv',['原输入组','环境','等级','登记身份','全表内有银光入口的身份','全表内有时钟依赖候选的身份','正权重人物输入SHA256'],rows)
    print('旧端点直接复用',len(rows),flush=True)
if __name__=='__main__':run()
