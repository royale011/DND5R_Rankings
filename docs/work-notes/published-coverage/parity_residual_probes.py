"""Use the same paid choices in independent tasks. Applied only by this sparse replay."""
from functools import cache
from fractions import Fraction as F
from parity_residual_choices import PATHS,FOCUS,skill_add,wearing_heavy,dread_magic,defense_save

def install():
    from characters import PublishedCard
    from cards import Card
    import panels
    from mechanics import R,best,adv,attack_chance,check
    if hasattr(PublishedCard,'residual_probe_version'):return
    PublishedCard.residual_probe_version=1
    oldmod=PublishedCard.mod;oldac=PublishedCard.ac.fget
    oldsave=PublishedCard.save_mod;oldsheet=PublishedCard.sheet_data.fget
    @cache
    def modifier(c,sk,attr):
        value=oldmod(c,sk,attr)
        return value+skill_add(c,sk,attr,value)
    @cache
    def armored(c):
        v=oldac(c);candidate=wearing_heavy(c)
        if candidate is None:return v
        return max(v,candidate+sum(g in c.gear for g in ('cloak','ring')))
    @cache
    def saves(c,at):
        return oldsave(c,at)+defense_save(c,at)
    @cache
    def sheet(c):
        old=oldsheet(c);tiny,names=dread_magic(c)
        if not names:return old
        vals=list(old)
        vals[5]=frozenset(vals[5])|set(tiny)
        vals[1]=frozenset(vals[1])|set(names)
        vals[2]=frozenset(vals[2])|set(names)
        return tuple(vals)
    PublishedCard.mod=modifier;PublishedCard.ac=property(armored)
    PublishedCard.save_mod=saves;PublishedCard.sheet_data=property(sheet)

    hit0=panels.help_hit;save0=panels.assist_save;recon0=panels.recon_panel
    @cache
    def help_hit(c,melee):
        previous=hit0(c,melee)
        if not isinstance(c,PublishedCard) or c.source.name!='Hellspeaker' or c.lv<11:return previous
        # The full task has one attack whose ordinary chance is 1/2 at every tier.
        # No unearned Bardic Inspiration and no extra attack; the deal is offered
        # before the roll to a willing teammate within the task's 5/30 feet.
        dc=panels.DC[c.t-1]
        return best(previous,R(adv(attack_chance(dc,dc-11+c.prof)),"盟友接受十分钟内一次的地狱交易"))
    @cache
    def assist_save(c,near,panic,budget=True):
        previous=save0(c,near,panic,budget)
        if not budget or not isinstance(c,PublishedCard) or c.source.name!='Hellspeaker' or c.lv<11:return previous
        dc=panels.DC[c.t-1];p=adv(check(dc,dc-11+c.prof))
        return best(previous,R(p,"可以听见并接受条件的盟友获得优势与熟练加值"))
    panels.help_hit=help_hit;panels.assist_save=assist_save
    # aid_panel resolves its helpers through the panels module globals. Other
    # civic tasks get the correct learned spells and bonuses from PublishedCard.

def runpanel(task):
    from dataclasses import replace
    from pathlib import Path
    import legacy_checks as lc
    from parity_probe_cards import install as base_tools
    from trial import PANEL,adjust
    from book_parents import register
    from library import TMP
    from prepare import readzip,writezip
    lv,which=task;base_tools();register()
    if which=="on":install()
    lc.cache_subclass();dst=TMP/'parity-residual/panels'
    deck=readzip(dst/'plan.json.gz').get(str(lv),{})
    samples={}
    for k,groups in deck.items():
        original=k.removesuffix(' [关联出版物]');values=[[0.]*4 for _ in range(11)];cached={}
        for weight,base in lc.counterfactual(original,lv,k!=original):
            for w in lc.WINDOWS:
                for gear,prior in zip(lc.PRIMARY,lc.weights(base.t)):
                    c=replace(base,window=w,stock=gear);mass=weight*float(prior)/len(lc.WINDOWS)
                    sig=lc.signature_panel(c)
                    if sig not in cached:cached[sig]=[[float(v.p) for v in adjust(c,j,fn(c))] for j,fn in enumerate(PANEL)]
                    for j,row in enumerate(cached[sig]):
                        for z,value in enumerate(row):values[j][z]+=mass*value
        samples[k]=values
    writezip(dst/which/f'level-{lv}.json.gz',samples);return len(samples)

def run(a):
    from concurrent.futures import ProcessPoolExecutor
    from library import TMP,write
    from prepare import readzip,writezip
    from panels import AXES
    from parity_inputs import subjects
    from parity_residual_results import origin
    import json
    dst=TMP/'parity-residual/panels';dst.mkdir(exist_ok=True)
    region=json.loads((dst.parent/'affected.json').read_text('utf8'))['tasks'];registry=subjects('shelves')
    plan={}
    for r in region:
        k=r['key'];s=registry[origin(k)]
        if not (s.cls=='Mystic' or s.name in ('Painkiller','Hellspeaker','Sanguine Knight','Hand of Dread','Squared Circle','Piss and Vinegar')):continue
        groups=plan.setdefault(str(r['lv']),{}).setdefault(k,[])
        if r['group'] not in groups:groups.append(r['group'])
    writezip(dst/'plan.json.gz',plan)
    with ProcessPoolExecutor(max_workers=a.jobs,max_tasks_per_child=1) as workers:
        for n in workers.map(runpanel,[(lv,regime) for lv in a.levels if str(lv) in plan for regime in ('on','off')]):pass
    rows=[]
    for lv in a.levels:
        if str(lv) not in plan:continue
        old=readzip(dst/'off'/f'level-{lv}.json.gz');new=readzip(dst/'on'/f'level-{lv}.json.gz')
        for k,val in new.items():
            for j,line in enumerate(val):
                for z,v in enumerate(line):
                    if abs(v-old[k][j][z])>1e-9:
                        for g in plan[str(lv)][k]:rows.append((g,k,lv,AXES[j],'ABCD'[z],v,old[k][j][z]))
    write('parity-residual-panel-adoption.csv.gz',['来源组','身份','等级','分项','题目','修正后本席完成率','前层实际达成率'],rows)
    print(len(rows),'changed absolute panel rows',flush=True)
