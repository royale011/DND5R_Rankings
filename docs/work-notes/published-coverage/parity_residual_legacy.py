"""Full paid legacy rows with unchanged peers, including the recomputed career's ward/alarm/civil/joint."""
import json
from concurrent.futures import ProcessPoolExecutor
from functools import cache
from pathlib import Path
from library import HERE,TMP,CORE,read,write
from prepare import readzip,writezip
from run_trial import digest
from parity_residual_run import WORK,PARITY
from parity_residual_results import origin,dump,control
from parity_residual_ward import PATHS

def add_deal_solver(legacy):
    import alarm
    old_signature=legacy.signature;old_saves=legacy.saves;old_passive=legacy.passive_signature
    @cache
    def sig(c):
        record=old_signature(c)
        if getattr(c,'key','')=='Illrigger/Hellspeaker/IllriggerRevised' and c.lv>=11:
            record=(*record[:9],(*record[9],'actualHellspeakerDeal'),*record[10:])
        return record
    @cache
    def resolve(record,spread,locked,single=False):
        base=old_saves(record,spread,locked,single)
        if 'actualHellspeakerDeal' not in record[9]:return base
        # Anyone who voluntarily strikes the deal must do so before the
        # signal. A real briefing has time for up to PB separate Bonus Actions.
        # During an already locked workplace there is still one own Bonus Action.
        t,ready,pb=record[:3];n=min(3,pb) if ready else 1
        dc=(12,15,17,19)[t-1];q=max(0.,min(1.,(21+2-dc)/20));p=1-(1-max(0.,min(1.,(21+2+pb-dc)/20)))**2
        candidate=(n*p+(3-n)*q)/3 if single else p**n*q**(3-n)
        return max(base,candidate)
    legacy.signature=sig;legacy.saves=resolve

def prepare_guard():
    from parity_controls import ward_engine
    target=WORK/'complete-legacy';root=ward_engine(target)
    path=root/'ward_rolls.mjs';s=path.read_text('utf8')
    ordinary='if(m.kind==="radiantresist"&&!h.arrow&&h.dist[j]<=m.reach&&operatorHP>0)resisted=true;'
    assert s.count(ordinary)==1
    s=s.replace(ordinary,ordinary+'\n          if(m.kind==="saintAura"&&h.arrow&&h.dist[j]<=10&&operatorHP>0)resisted=true;')
    ward='if(hp[j]<=0&&ward[j]){hp[j]=1;ward[j]=0;}'
    assert s.count(ward)==1
    s=s.replace(ward,ward+'''\n        if(hp[j]<=0&&-hp[j]<maximum[j]&&operatorHP>0&&!react)
          for(let e=0;e<2;e++)if(effects[e].kind==="commandZero"&&active[e]===1&&uses[e]>0&&h.dist[j]<=30){
            react=true;uses[e]--;hp[j]=1;break;
          }''')
    before='if(k==="aid")for(const j of js)'
    assert s.count(before)==1
    s=s.replace(before,'''if(k==="dedicatedGrit")operatorTemp=Math.max(operatorTemp,m.flat+roll(1,m.sides,s,r,4,21+64*e,salt));
          '''+before)
    path.write_text(s,'utf8');return path

def worker(task):
    from parity_controls import enable_surge_relay
    from parity_probe_cards import install as paid
    from parity_residual_probes import install as residual
    from book_parents import register
    from casting_book import base_subject
    from library import catalogue
    import legacy_checks as lc
    paid();residual();register();enable_surge_relay();add_deal_solver(lc)
    lv,group,selected=task;directory=WORK/'complete-legacy'/group
    lc.LEG=WORK/'complete-legacy/ward-engine'
    actual={origin(k) for k in selected}
    if not actual:return
    # Keys with the explicitly retained one-spell exchange share the three
    # original legal training histories; never replace this paid card by full-shelf.
    selective='Gunslinger/Spellslinger/ValdaGunslinger [关联出版物·仅换燃烧之手]'
    if group=='selective':
        from characters import PublishedCard
        from valda_selective import KEY,WORK as schedule_root,readobj
        schedule=readobj(schedule_root/'schedules.json')
        first=PublishedCard.sheet_data.fget
        @cache
        def selective_sheet(c):
            base=first(c)
            if c.key==KEY and c.related:return (tuple(schedule[str(c.lv)]['selective']['actual']),*base[1:])
            return base
        PublishedCard.sheet_data=property(selective_sheet)
    normal=lc.fieldpack
    @cache
    def options(c):
        routes,gate,signal=normal(c);items=list(routes)
        key=getattr(c,'key','')
        if c.lv>=11 and key in PATHS:
            kind,name,reach=PATHS[key];items.append((name,kind,'residual/'+kind,'bonus' if kind=='saintAura' else 'passive',0,0,1,4,reach,0,1,0,0))
        if c.cls=='Gunslinger' and c.lv>=18:
            items.append(('Bite the Bullet／额外机动','dedicatedGrit','residual/deft','maneuver',c.lv,1,12,1,0,0,1,0,0))
        return tuple(sorted(set(items))),gate,signal
    lc.fieldpack=options
    requested=list(sorted(actual));packet=(lv,requested,directory)
    lc.runlevel(packet);lc.guardlevel(packet)
    f=f'level-{lv}.json.gz';out=readzip(directory/'legacy'/f)
    if group=='selective':
        old='Gunslinger/Spellslinger/ValdaGunslinger [关联出版物]'
        if old in out:out[selective]=out[old]
    assert set(selected)|control<=set(out),(group,lv,set(selected)-set(out))
    actual_rows={k:out[k] for k in set(selected)|control}
    dest=WORK/'joined'/group/'legacy'/f;writezip(dest,actual_rows)
    req=directory/'legacy-in'/f
    dump(dest.with_name(f'level-{lv}.receipt.json'),dict(result=digest(dest),ward=digest(lc.LEG/'ward_rolls.mjs'),
      wardAndControlInput=digest(req),sheet=digest(WORK/group/f),engine=digest(WORK/'engine.json'),
      controlledRules=digest(HERE/'parity_residual_probes.py'),sourceEngine='f756531312ea179d91',jointSkillBase=digest(HERE/'parity-joint-skill-adoption.csv.gz'),
      keys=sorted(actual_rows)))
    return lv,group,len(selected)

def run(a):
    prepare_guard();base=json.loads((WORK/'affected.json').read_text('utf8'))
    scopes={}
    for r in base['tasks']:
        if r['kind']=='day0' and r['env']=='standard':
            actual_group=r['file'].split('/')[2];scopes.setdefault((r['lv'],actual_group),set()).add(r['key'])
    jobs=[(lv,g,sorted(keys)) for (lv,g),keys in scopes.items() if lv in a.levels]
    with ProcessPoolExecutor(max_workers=a.jobs,max_tasks_per_child=1) as pool:
        for i,info in enumerate(pool.map(worker,jobs),1):
            if i==1 or not i%4 or i==len(jobs):print(i,len(jobs),info,flush=True)
