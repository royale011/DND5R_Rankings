"""Certify the one-enemy local dual-duty packets of the 13 official comparator seats."""
import ast,gzip,hashlib,json,re
from pathlib import Path
from barbs_inputs import packed
from barbs_named_engine import sha
from library import TMP,write

def run():
    root=TMP/'parity-peers';plan=json.loads((root/'plan.json').read_text('utf8'));eng=root/'engine'
    src=eng/'published-coverage/setting_days.mjs';sc=src.read_text('utf8');co=eng/'tier-adventure-days/trial/combat.mjs';patch=co.read_text('utf8')
    fallback=ast.literal_eval(re.search(r'const referenceMonsters\s*=\s*(\[.*?\]);',sc,re.S)[1])
    required=['return hold(d,ids,[foe],n,','hold(d,ids,[foe],2)']
    if any(q not in sc for q in required):raise ValueError('地方单敌几何发生改变')
    guards=['if(e.hp<=0||e.stopped>0||e.sealed)return;','const alive=foes.filter(e=>e.hp>(o.until??0)',
        'foes=foes.filter(f=>f.hp>0);','for(let j=0;j<atts&&e.hp>0;j++)','for(let j=0;j<n&&e.hp>0;j++)',
        'const victims=foes.filter(q=>q.hp>0','const targets=foes.filter(t=>t.hp>0',
        'classBonus(day,i,foes.find(z=>z.hp>0)','if(a.surge&&e.hp>0','const later=foes.find(x=>x.hp>0);',
        'const relevant=foes.filter(e=>!e.stopped&&!e.sealed&&e.hp>0);',"if(day.publicParty)onLevelledCast(","if(s==='Sorrow Knight'",
        "if(a.p.short!=='Chronurgy'"]
    for q in guards:
        if q not in patch:raise ValueError(('现场源码须重新核实',q))
    shapes=eng/'published-coverage/parity_shapes.mjs';ss=shapes.read_text('utf8')
    repeat=eng/'published-coverage/parity_actions.mjs';rr=repeat.read_text('utf8')
    for text,pattern in ((ss,'real.filter(e=>e.hp>0)'),(patch,'if(!saved&&e.hp>0'),(patch,'const e=foes[index-16];if(e.hp<=0)continue'),(rr,'if(e.parityScream&&h.save(')):
        if pattern not in text:raise ValueError(('通用形态/心灵尖啸的存活顺序变化',pattern))
    world=packed(root/'actors/world.json.gz');other=packed(root/'fixed-native/world.json.gz')
    if world['settingThreats']!=other['settingThreats']:raise ValueError('分组怪物不同')
    stamp=' / '.join(sha(p) for p in (src,co,shapes,repeat));tiers=((1,4),(5,10),(11,16),(17,20))
    roles=0;seen=set();rows=[]
    for k,v in sorted(plan.items()):
        a,reg=k.split('/');lv=int(a);ti=next(i for i,(lo,hi) in enumerate(tiers) if lo<=lv<=hi)
        ckeys=tuple(v['native'])+tuple(v['paid']);roles+=len(ckeys)
        counts=[]
        for group in ('actors','fixed-native'):
            f=root/group/f'level-{lv}.json.gz';data=packed(f);seats=[c for c in data['families'] if c in set(ckeys)|{'Ref','Bard','Bard@fixed'}]
            selected={i for c in seats for win in data['families'][c] for gear in win for ids,w in gear if w>0 for i in ids}
            if any(data['profiles'][i].get('publication') or data['profiles'][i].get('short') for i in selected):raise ValueError(('不能证明为官方无子职席',k,seats))
            counts.append((len(selected),sha(f)))
        for d in v['days']:
            spec=world['settingThreats'].get(reg,[[],[],[],[]])[ti]
            foe=spec[d%5] if spec else fallback[ti][d%5]
            if not isinstance(foe,str) or foe=='Vecna the Archlich':raise ValueError(('该场应独立核对',k,d,foe))
            seen.add(foe);rows.append([reg,lv,d,foe,counts[0][0],counts[1][0],len(ckeys),counts[0][1],counts[1][1],stamp,0,0])
    write('barbs-official-local-living-rolls.csv',['地方','实际等级','双岗日','唯一敌方数据块','第一组正权重无子职人物','第二组正权重无子职人物','该包另需比较席','第一输入SHA256','第二输入SHA256','settingDay与combat实际源码SHA256','冒险日付款与结果变化确认甲','冒险日付款与结果变化确认乙'],rows)
    print('环境等级/真实双岗/敌方数据块',len(plan),len(rows),len(seen),flush=True)
if __name__=='__main__':run()
