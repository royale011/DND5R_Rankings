"""Identify the affected acquired spell lists, then rebuild those character, panel and encounter populations."""
import argparse
import json
import shutil
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
from library import HERE, TMP, CORE, catalogue, write, write_bytes
from books import paired_shelves
from book_parents import register
from casting_book import branches
from character_spells import loadout
from characters import cards
from spell_growth import bound, corrected
from prepare import prepare_level, readzip
from legacy_checks import runlevel, guardlevel

WORK=TMP/'spell-growth'
GUN='Gunslinger/Spellslinger/ValdaGunslinger'
ENGINE='606d3e66ce2d357b54'
def keybase(k):return k.removesuffix(' [关联出版物]')

def scan():
    WORK.mkdir(exist_ok=True);register();subjects=catalogue()[0]
    candidates={k for k in subjects if bound(k)}
    selections={};matrices={'production':{},'shelves':{}};ledger=[];checks=[]
    for lv in range(1,21):
        actual={g:set(readzip(TMP/g/f'level-{lv}.json.gz')['families']) for g in matrices}
        subjects_here=set.union(*actual.values());changed=set()
        for k in sorted(candidates & {keybase(n) for n in subjects_here}):
            s=subjects[k];opts=branches(s)
            for linked in paired_shelves(s):
                name=k+(' [关联出版物]' if linked else '')
                if name not in subjects_here:continue
                seen=set()
                for w,c in cards(k,lv,linked):
                    if not w:continue
                    signature=c.mode,c.variant,c.branch,c.prime,c.invest
                    if signature in seen:continue
                    seen.add(signature)
                    raw=loadout(k,lv,c.mode,c.variant,opts[c.branch],c.prime,linked,c.invest)
                    derived=corrected(c,raw)
                    checks.append((name,lv,c.mode,c.variant,opts[c.branch],c.invest,len(raw[0]),len(derived[0]),raw!=derived))
                    if raw==derived:continue
                    changed.add(name)
                    ledger.append((name,lv,c.mode,c.variant,opts[c.branch],c.invest,' | '.join(raw[0]),' | '.join(derived[0]),
                                   ' | '.join(sorted(set(derived[1])-set(raw[1]))),' | '.join(sorted(derived[5]))))
        for g in matrices:matrices[g][str(lv)]=sorted(changed & actual[g])
        selections[str(lv)]=sorted(changed)
        print('level',lv,'revised identities/shelves',len(changed),flush=True)
    for name,data in [('selection',selections),*matrices.items()]:
        write_bytes(WORK/(name+'.json'),json.dumps(data,ensure_ascii=False,indent=1).encode())
    write('spell-growth-scope.csv.gz','身份 等级 配法 成长线 分支 另选 出版普通格 合法持有格 需复测'.split(),checks)
    write('spell-growth-changes.csv','身份 等级 配法 成长线 分支 另选 原普通表 合法普通表 另有来源的常备 合法戏法'.split(),ledger)
    print('total',sum(map(len,selections.values())),'identity-level changes,',len(ledger),'character branch records')

def prepare(lv):
    selection=json.loads((WORK/'selection.json').read_text('utf8'))
    names=sorted({keybase(k) for k in selection[str(lv)]})
    if not names:return
    register();prepare_level((lv,names,WORK));runlevel((lv,names,WORK));guardlevel((lv,names,WORK))

def build(workers):
    WORK.mkdir(exist_ok=True);origin=TMP/'production'
    for n in ('world.json.gz','targets.json'):shutil.copyfile(origin/n,WORK/n)
    (WORK/'batches/source').mkdir(exist_ok=True,parents=True)
    shutil.copyfile(origin/'batches/companion-book/engine.json',WORK/'batches/source/engine.json')
    selection=json.loads((WORK/'selection.json').read_text('utf8'))
    levels=[int(lv) for lv,keys in selection.items() if keys]
    if workers==1:
        for lv in levels:prepare(lv)
    else:
        with ProcessPoolExecutor(workers) as pool:list(pool.map(prepare,levels,chunksize=1))
    print('built lawful inputs and controlled scenes for',levels,flush=True)
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('step',choices=('scan','build','events'));p.add_argument('--workers',type=int,default=3);a=p.parse_args()
    if a.step=='scan':scan()
    elif a.step=='build':build(a.workers)
    else:
        import subprocess,sys
        selection=json.loads((WORK/'selection.json').read_text('utf8'));levels=[lv for lv,ks in selection.items() if ks]
        if levels:
            subprocess.run([sys.executable,'-B','-X','utf8',str(HERE/'run_trial.py'),'--input',str(WORK),'--selection',str(WORK/'selection.json'),
                            '--levels',*levels,'--parent-study','--engine',ENGINE,'--engine-from','source','--label','growth','--n','512','--screen','48',
                            '--harm','1024','--workers',str(a.workers)],check=True)
