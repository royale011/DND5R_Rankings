"""Separate a creature's named actions from the Spellcasting trait replaced by TCE."""
from functools import cache
from fractions import Fraction
import re
from library import DATA,load,plain,write
from physiology import SIDEKICKS,side_template
SPELL_UID=re.compile(r'\{@spell ([^}|]+)',re.I)
def picks(m,cls):
    result=[]
    for entry in m.get('spellcasting',[]):
        trait=entry['name']
        if cls=='Spellcaster Sidekick' and trait.casefold()=='spellcasting':continue
        for n in entry.get('will',[]):
            key=SPELL_UID.search(n)
            if key:result.append(dict(name=key[1],pool=trait,uses=-1,selfOnly='self only' in n.lower(),ability=entry.get('ability'),action=entry.get('displayAs','action')))
        for freq,ls in entry.get('daily',{}).items():
            mat=re.fullmatch(r'(\d+)(e)?',freq)
            if not mat:continue
            for x in ls:
                key=SPELL_UID.search(x)
                if key:result.append(dict(name=key[1],pool=trait+(' / '+key[1] if mat[2] else ''),uses=int(mat[1]),
                                         selfOnly='self only' in x.lower(),ability=entry.get('ability'),action=entry.get('displayAs','action')))
    return result
def audit():
    monsters=load(DATA/'bestiary/bestiary-xmm.json')['monster'];rows=[]
    for m in monsters:
        cr=m.get('cr','');cr=cr.get('cr') if isinstance(cr,dict) else cr
        try:score=Fraction(cr)
        except (ValueError,TypeError,ZeroDivisionError):continue
        if score>Fraction(1,2):continue
        language=bool(m.get('languages')) and not all('understands' in z.lower() and ("can't speak" in z.lower() or 'cannot speak' in z.lower()) for z in m.get('languages',[]))
        for cls in SIDEKICKS:
            if cls!='Warrior Sidekick' and not language:continue
            rows.append((m['name'],str(cr),cls,' / '.join(m.get('languages',[])),' / '.join(f"{r['name']} [{r['pool']}, {r['uses']}]" for r in picks(m,cls)),
                         ' / '.join(x['name'] for x in m.get('action',[])),' / '.join(x['name'] for x in m.get('reaction',[]))))
    write('sidekick-template-check.csv',['2024怪物图鉴生物','CR','可用协力者','印明语言','保留的施法动作与共享池，−1为任意','原生动作','原生反应'],rows)
    print('eligible body/class pairs',len(rows))
if __name__=='__main__':audit()
