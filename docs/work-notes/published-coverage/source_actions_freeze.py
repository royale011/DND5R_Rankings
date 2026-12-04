"""Freeze the input rule modules and smoke-test the exact corpus consumed by a score run."""
from collections import Counter
from pathlib import Path
import argparse,csv,gzip,hashlib,json,subprocess
from library import HERE,ROOT,read,sha,write

RULE_INPUTS=("mechanisms.py","source_actions.py","source_actions_chassis.py","source_actions_domains.py","source_actions_extra.py",
"source_actions_first.py","source_actions_grammar.py","source_actions_parse.py","source_actions_psionics.py",
"source_actions_settings.py","source_actions_companions.py","source_actions_audit.py","source_actions_runtime.mjs")
EVIDENCE=("identities.csv","source-effects.csv.gz","source-effects-audit.csv.gz","source-effects-counts.csv","source-effects-controls.csv",
"source-effects-tamer-cards.csv","source-effects-tamer-limits.csv","source-effects-tamer-options.csv.gz","source-effects-psionic-options.csv")
ACTIVE_CONTEXT=("library.py","books.py","casting_book.py")
AUDIT="source-effects-freeze.json"

def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()

def checked(r):
    return subprocess.run(r,cwd=ROOT,check=True,capture_output=True,encoding='utf8').stdout.strip()

def build():
    from source_actions_audit import export,level_effects
    from source_actions_psionics import audit as psionic_audit,sheet
    from source_actions_companions import limits,spell_shelf
    from library import catalogue
    from mechanisms import CUSTOM
    from source_actions import install
    export();psionic_audit()
    cmds=checked(['node','docs/work-notes/published-coverage/source_actions_checks.mjs','--write'])
    for fn in RULE_INPUTS:
        if fn.endswith('.py'):compile((HERE/fn).read_text('utf8'),fn,'exec')
    total,miss,_=catalogue()
    assert not miss
    for key,row in total.items():
        if row.source=='TLotRR':
            assert row.limit==10
            try:level_effects(key,11)
            except ValueError:pass
            else:raise ValueError(key)
    bh=[s for s in total.values() if s.branch and s.cls=='Blood Hunter']
    assert len(bh)==9
    for s in bh:
        r=[e for e in level_effects(s.key,20,'int') if e['name']=='Rite Focus']
        assert r,s.key
        if s.branch!='The Celestial':assert not any(e['kind']=='heal' and e.get('target')=='oneCreature' for e in r)
    for lv in (1,3,7,14,20):
        for m in ('灵能支援','灵能作战'):
            normal,extra,talents=sheet('Mystic/Order of the Wu Jen/UATheMysticClass',lv,m)
            assert set(normal).isdisjoint(extra)
            assert len(extra)==(2 if lv>=3 else 0)
    assert limits(1)[2]==.5 and limits(20)[2]==6
    assert 'Fly' not in spell_shelf('Pixie','XMM',5)
    assert 'Fly' in spell_shelf('Pixie','XMM',9)
    assert 'Detect Thoughts' in spell_shelf('Pixie','XMM',5)
    blast=next(r for r in level_effects('base:Mystic/UATheMysticClass',7,'灵能作战') if r.get('sourceOption')=='Psychic Blast')
    assert blast['amount']=='8d8' and blast['extraAmount']=='2d8'
    install();declared={(owner,name) for owner,rows in CUSTOM.items() for name,_,_ in rows}
    seen=set()
    for s in total.values():
        if s.mapped:continue
        names={r['name'] for _,r in s.features}
        for owner in ([s.cls] if s.base else [s.key,s.name]):
            seen.update((owner,n) for n,_,_ in CUSTOM.get(owner,[]) if n in names)
    missing=sorted(declared-seen)
    if missing:raise ValueError(('registered names not in printed catalogue',missing))
    rowcount=lambda n:sum(1 for _ in read(HERE/n))
    source_rows=list(read(HERE/'source-effects-audit.csv.gz'))
    pending=[r for r in source_rows if r['核对状态']=='需逐项核对或建立操作']
    out={'schema':1,'source_rules_sha256':{n:digest(HERE/n) for n in RULE_INPUTS},
         'catalogue_context_sha256':{n:digest(HERE/n) for n in ACTIVE_CONTEXT},
         'evidence_sha256':{n:digest(HERE/n) for n in EVIDENCE},
         'identities':len(total),'feature_rows':len(source_rows),'named_effect_rows':rowcount('source-effects.csv.gz'),
         'hand_feature_pairs':len(seen),'printed_psionic_options':rowcount('source-effects-psionic-options.csv'),
         'untranslated_features':len(pending),'identities_with_untranslated_features':len({r['身份'] for r in pending}),
         'coverage_status':dict(sorted(Counter(r['核对状态'] for r in source_rows).items())),
         'js_checks':cmds,'python_checks':['all registered feature names found','Middle-earth cap','nine patron shelves disjoint','Mystic order slots','publisher corrected 7-point Psychic Blast','Tamer actual spell and slot at level']}
    path=HERE/AUDIT;path.write_text(json.dumps(out,ensure_ascii=False,indent=2,sort_keys=True)+'\n','utf-8')
    print(json.dumps({k:v for k,v in out.items() if 'sha256' not in k},ensure_ascii=False),flush=True)

def check(rules_only=False):
    frozen=json.loads((HERE/AUDIT).read_text('utf-8'))
    sections=('source_rules_sha256',) if rules_only else ('source_rules_sha256','catalogue_context_sha256','evidence_sha256')
    differs=[(section,n) for section in sections for n,h in frozen[section].items() if digest(HERE/n)!=h]
    if differs:raise ValueError(differs)
    print('rules hash verified' if rules_only else 'freeze hashes verified')
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--check',action='store_true');p.add_argument('--rules-only',action='store_true');args=p.parse_args()
    if args.check or args.rules_only:check(args.rules_only)
    else:build()

