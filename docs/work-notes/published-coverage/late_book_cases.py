"""Replay the sources whose actions can reach an unseen foreign spell, and all players on affected settings."""
import gzip,json
from functools import cache
from library import HERE,TMP,CORE,catalogue,write
from settings import fraction
from spell_actions import for_spell
from books import optional_shelves,assets
@cache
def table_attacks(shelves):
    return frozenset(n for b in shelves for n in assets(b,'spell') if for_spell(n,b))
@cache
def reasons(lv):
    ss=catalogue()[0];raw=json.loads(gzip.decompress((TMP/'production'/f'level-{lv}.json.gz').read_bytes()));out={}
    for k,windows in raw['families'].items():
        original=k.removesuffix(' [关联出版物]');s=ss.get(original)
        if not s or s.group in ('官方','EGW对照','旧中文档案对照','同书本职配对对照'):continue
        if s.cls=='Warlord':out[original]='作者印本军阀的具名行动和岗位';continue
        if fraction(original,lv)>0:out[original]='设定场景中所有席位使用同一合格出版物';continue
        if s.book=='CrookedMoon24' or s.mapped and 'CrookedMoon24' in s.mapped:
            out[original]='同书治疗与伤害不能在同一动作内重复领取';continue
        for i in {idx for win in windows for gear in win for opts,w in gear for idx in opts}:
            p=raw['profiles'][i];pub=p.get('publication',{})
            if not pub:continue
            oldnames={r['name'] for r in pub.get('rays',[])}
            accessible=set(p['known'])|set(p['flex'])|set(p['longBook'])|set(p['shortBook'])
            if lv>=5 and 'Spirit Guardians' in accessible:out[original]='已投入的近距灵体卫士与后续主动作并行';break
            new_action=bool((accessible-oldnames)&table_attacks(optional_shelves(s,k.endswith(' [关联出版物]'))))
            if new_action:out[original]='表中已备或可换的同书即时伤害行动';break
            highest=max((i for i,n in enumerate(p['slots'],1) if n),default=0)
            changed=False
            for ray in pub.get('rays',[]):
                accurate=for_spell(ray['name'],ray['source'])
                if not accurate:continue
                old_n=ray['dice']*(1+sum(lv>=g for g in (5,11,17)) if ray.get('scale') else 1)
                curve=accurate.get('levelDice',{})
                now=next((v for g,v in sorted(curve.items(),key=lambda x:-int(x[0])) if lv>=int(g)),accurate['dice'])
                if accurate.get('allowedTypes',[])!=ray.get('allowedTypes',[]) or old_n!=now or highest>ray['rank'] and (ray['up']!=accurate['up'] or accurate.get('upEvery',1)!=1):
                    changed=True;break
            if changed:out[original]='按源文的升环增量与戏法逐级骰式';break
            if p['readyDI'] or p['greater'] or 'Wish' in set(p['known'])|set(p['arcanum']):
                out[original]='神圣干预或祈愿复制的桌面书目';break
            if any(r.get('kind') in ('castList','castAny','chooseSpell','spellCopy') or r.get('name') in ('Master of Magic','Incomprehensible Arcana','Master of the Arcane','Arcane Prototype') for r in pub['rules']):
                out[original]='跨法表特性或具名借法';break
    return out
def export():
    write('additional-book-checks.csv.gz',['身份','等级','复测依据'],((s,lv,v) for lv in range(1,21) for s,v in sorted(reasons(lv).items())))
if __name__=='__main__':export()
