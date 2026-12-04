"""Exact, counterfactual, source-qualified checks for optional access to the Valda bundle."""
from collections import Counter
from fractions import Fraction as F
from functools import cache
from itertools import product
from library import catalogue,write
from books import VALDA,VALDA_UPDATE,archive,optional_shelves,scope,book_spells,assets
from casting_book import top,slots
from dpr.resource_matrix.model import spell_data
@cache
def die(n,faces):
    dist={0:F(1)}
    for _ in range(n):
        out=Counter()
        for v,p in dist.items():
            for j in range(1,faces+1):out[v+j]+=p/faces
        dist=out
    return dist
def spell_access(s,linked,name,level):
    if not s.base and level<3:return False
    if name in spell_data() and s.cls in spell_data()[name][1]:return True
    learn=any(name in book_spells(b,s.cls) for b in optional_shelves(s,linked))
    rank=next((r['level'] for b in sorted(VALDA|{VALDA_UPDATE}) if (r:=assets(b,'spell').get(name))),99)
    if rank>5 and s.cls=='Warlock':return learn and level>=2*rank-1 # paid arcanum, replaces its only pick
    return learn and rank<=top(slots(s.key,level))
def roll_reconstruction(rank,missing,maximum):
    n=3+2*(rank-1);d=1+rank-1
    current=maximum-missing
    return sum(a*b*(min(current+h,max(1,maximum-loss))-current) for h,a in die(n,6).items() for loss,b in die(d,6).items())
def write_scope():
    rows=[];counter=Counter()
    for s in catalogue()[0].values():
        if s.book not in VALDA or s.mapped:continue
        base_shelves=optional_shelves(s);opened=optional_shelves(s,True)
        for b in sorted(opened):
            for kind,n,owner,base in sorted(archive()[0][b]):
                if kind not in ('spell','feat','optionalfeature','baseitem','item'):continue
                obj=archive()[0][b][kind,n,owner,base][0]
                identity=f'{b}/{n}'
                if kind=='spell' and n not in book_spells(b,s.cls):
                    treatment='须有具名特性另行授予'
                elif b in base_shelves:treatment='同一本；仍付已知／准备／装备／专长成本'
                elif b in scope(s) and (kind=='baseitem' or kind=='optionalfeature') and s.cls=='Gunslinger':treatment='本职印明选择；资格与已选装备另验'
                else:treatment='选用整套时另测'
                rows.append((s.key,b,kind,n,treatment,identity,obj.get('level',''),obj.get('rarity','')))
                counter[s.key,treatment]+=1
    write('valda-permissions.csv',['人物','书','资源类型','资源','入口','来源键','环级','稀有度'],rows)
def examples():
    vals=catalogue()[0];rows=[]
    for s in vals.values():
        if s.book not in VALDA or s.mapped:continue
        for lv in range(1,21):
            got=lambda name:(spell_access(s,False,name,lv),spell_access(s,True,name,lv))
            # Explicit local targets, same alternative and starting resource on both sides.
            # Ordinary healer's kit: if an ally is at zero, stabilisation is not waking.
            # Existing Healing Word/Cure Wounds grant equal wake capability where available.
            can_heal=any(s.cls in spell_data()[n][1] for n in ('Healing Word','Cure Wounds')) and top(slots(s.key,lv))>0
            for n,work,control,benefit,unit,why in (
              ('Flawed Reconstruction','接触一名0/30的活体同伴，自己的主动作可用，支付1环；立即起身',int(can_heal),1,'成功概率','无药水、无独立治疗特性；已有治疗法术的职业此题已过'),
              ('Flawed Reconstruction','已受伤18/30生命，触碰并花一环；实收HP',0,float(roll_reconstruction(1,12,30)),'HP','同时扣减生命上限，期望3.5；未计其他治疗路线，仅查这条路线'),
              ('Swift Flight','距离地面40尺处递交物件，当回合仍须用主动作，飞行落点安全',0,1,'可合法交付','近邻触及、一名目标、二环与附赠；保留主动作，无预置飞行'),
              ('Clue','10天内现场有两组相互交叠的足迹，区分来源，未知人物姓名',0,1,'可区分两组','支付一环、主动作；只能分清痕迹，不能确认谁是目标'),
              ('Paradox','上轮60尺内的一次动作已知直接造成伤害且施动者在场，撤回同一动作',0,1,'一次直接效果可撤回','行动与九环或唯一九环秘奥；间接后果不恢复，和祈愿等顶环选择分别测'),
            ):
                direct,linked=got(n);rank=next((assets(b,'spell')[n]['level'] for b in sorted(VALDA) if n in assets(b,'spell')),0)
                paid=next((i for i,x in enumerate(slots(s.key,lv),1) if x and i>=rank),rank if linked and s.cls=='Warlock' and rank>=6 else 0)
                if n=='Flawed Reconstruction' and unit=='HP':
                    benefit=float(roll_reconstruction(paid,12,30)) if paid else 0
                    work='18/30 HP，实际最低可付环位，计入生命上限下降后的净变化'
                    why='固定试放可为负；理性选择列允许保留法术位。无一环位时按实际契约位升环。'
                rows.append((s.key,lv,n,work,unit,paid if direct or linked else '',control,benefit if direct else '',benefit if linked else '',
                             max(control,benefit) if direct else control,max(control,benefit) if linked else control,why))
    write('valda-controlled.csv',['人物','等级','法术','任务及预设','单位','实际支付环级','无此法术','同书固定试放','关联书固定试放','同书择优','关联书择优','使用条件'],rows)
if __name__=='__main__':
    write_scope();examples()
