"""The same player-pack subclass with three already costed manuscript spell choices."""
from collections import defaultdict
from contextlib import closing
import csv
import json
from math import fsum
from pathlib import Path
from .handoff import COLUMNS,atomic
from .store import HERE,LANES,connection,file_sha,legacy_imports,unpack,parse_name
from .assignment import policy

IDENTITY='Gunslinger/Spellslinger/ValdaGunslinger'


def report(stage):
    legacy_imports()
    from extension_damage_sources import subjects,shelves
    from dpr.resource_matrix.rank_bands import grade
    root=Path(stage);loadouts=HERE/'valda-selective-loadouts.csv';ed=policy()['edition'];result={}
    with loadouts.open(encoding='utf-8-sig',newline='') as paper:
        decisions={(parse_name(r['身份'])[1],int(r['等级'])):[v for v in r['本级实际环法表'].split(' | ') if v]
                   for r in csv.DictReader(paper) if parse_name(r['身份'])[0]==IDENTITY}
    with closing(connection(root/'damage.sqlite3')) as db:
        for book in ('same','related','selective'):
            ident=db.execute('SELECT id FROM identity WHERE identity=? AND shelf=?',(IDENTITY,book)).fetchone()[0];tiers={}
            for tier,(lo,hi) in enumerate(((1,4),(5,10),(11,16),(17,20)),1):
                src=db.execute('''SELECT c.level,c.lane,v.* FROM cell c JOIN current_cell v ON v.cell=c.id WHERE c.who=? AND c.level BETWEEN ? AND ?
                                  AND v.edition=? ORDER BY c.level,c.lane''',(ident,lo,hi,ed)).fetchall();wanted=(hi-lo+1)*6
                if len(src)!=wanted:tiers[tier]={'signed':len(src),'expected':wanted};continue
                lanes={}
                for lane in LANES:
                    cut=[r for r in src if r['lane']==lane];vals={k:fsum(r[k] for r in cut)/len(cut) for k in COLUMNS}
                    lanes[lane]={**vals,'ordinary_grade':grade(lane,vals['central'],tier),'level_proofs':[[r['level'],r['proof']] for r in cut]}
                selected={}
                for lv in range(lo,hi+1):
                    by_view={v:defaultdict(list) for v in ('N','own')}
                    for f in db.execute('''SELECT f.weight,v.body FROM current_fixed f JOIN current_value v ON v.measurement=f.measurement
                                      WHERE f.who=? AND f.level=? AND f.lane='close_aoe' AND f.edition=? ORDER BY f.profile''',(ident,lv,ed)):
                        value=unpack(f['body'])
                        for v,c in by_view.items():
                            row=value[v];key=row['route'] if row['attributed']>0 else 'no positive attributed damage';c[key].append(float(f['weight']))
                    selected[lv]={v:{k:fsum(weights) for k,weights in sorted(c.items())} for v,c in by_view.items()}
                tiers[tier]={'signed':wanted,'expected':wanted,'lanes':lanes,'close_aoe_observed_personal_winners':selected}
            result[book]=tiers
    spell_delta={lv:{book:{'learned':sorted(set(decisions[book,lv])-set(decisions['same',lv])),
                           'forgone':sorted(set(decisions['same',lv])-set(decisions[book,lv]))} for book in ('related','selective')} for lv in range(1,21)}
    char=subjects()[IDENTITY];record={'complete':all('lanes' in t for b in result.values() for t in b.values()),'identity':IDENTITY,'edition':ed,
          'books':{'same':list(shelves(char,False)),'related_and_selective':list(shelves(char,True))},'source_loadouts':loadouts.name,
          'loadout_sha256':file_sha(loadouts),'actual_spell_replacements':spell_delta,'tiers':result,
          'interpretation':'Each legal shelf/actual spell selection has a separate full career, with ordinary threshold grades. Authorization to use another book retains the original choices.'}
    atomic(root/'damage-spellslinger-books.json',json.dumps(record,ensure_ascii=False,indent=2).encode());return record
