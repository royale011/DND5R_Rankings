"""Read explicitly published player options, including class/collection files absent from an index."""
from functools import lru_cache
import json
import re
from pathlib import Path
from urllib.parse import unquote

ROOT=Path(__file__).resolve().parents[1]
SPECIAL={"BH2022","GuideDrakkenheim","ChroniclesOfEberron","KT-CLL","ktwe","MercerMaestro","MercerGunslinger","MercerFundamentalChaos","LoRDToB"}
RETIRED={"CrookedMoon14","BH2020","BloodHunter","BHMagus","SterlingVermin","GrimHollowPG14"}
LABEL={"Magus2024":"魔战士2024","PartneredDDDoD":"DrDhrolins24"}
CLASS_CN=dict(zip("Artificer Barbarian Bard Cleric Druid Fighter Monk Paladin Ranger Rogue Sorcerer Warlock Wizard".split(),"奇械师 野蛮人 吟游诗人 牧师 德鲁伊 战士 武僧 圣武士 游侠 游荡者 术士 魔契师 法师".split()))
CLASS_CN.update({"Magus":"魔战士","Pugilist":"拳斗士","Gunslinger":"铳士","Blood Hunter":"血猎手","Illrigger":"邪狱使","Kindred":"血族"})
@lru_cache(None)
def translated():
    mapping={}
    p=ROOT/'5etools-cn/search/index-partnered.json'
    data=json.loads(p.read_text('utf-8-sig'));sources={n:k for k,n in data['m'].get('s',{}).items()}
    for r in data['x']:
        if not r.get('cn') or not r.get('n'):continue
        if r.get('c') not in (5,40):continue
        s=sources.get(r.get('s'),r.get('s','') if isinstance(r.get('s'),str) else '')
        if not s:s=unquote(r.get('u','')).split('_')[-1]
        en=re.sub(r' \([^()]+\)$','',r['n'])
        cn=r.get('b') or re.sub(r' \([^()]+\)$','',r['cn'])
        if cn and '\ufffd' not in cn and any('\u4e00'<=x<='\u9fff' for x in cn):
            mapping[str(s).lower(),en.casefold()]=cn
    return mapping

@lru_cache(None)
def release_files():
    root=ROOT/'5etools-homebrew';out=[]
    for parent in ('class','subclass','collection','adventure','book'):
        for p in sorted((root/parent).glob('*.json')):
            with p.open(encoding='utf-8-sig') as f:head=f.read(9000)
            if not any(s in head for s in ('"partnered"',*(f'"{x}"' for x in SPECIAL))):continue
            d=json.loads(p.read_text('utf-8-sig'))
            for meta in d.get('_meta',{}).get('sources',[]):
                s=meta['json']
                if s not in RETIRED and (s in SPECIAL or meta.get('partnered')):
                    out.append((s,p))
    return tuple(out)

def player_rows():
    """Name, verified Chinese counterpart (English fallback), project source, printed date."""
    names=translated();out={}
    for source,path in release_files():
        data=json.loads(path.read_text('utf-8-sig'))
        for k in ('class','subclass'):
            for entry in data.get(k,()):
                if entry.get('source')!=source or entry.get('isReprinted'):continue
                name=entry['name'];parent=entry.get('className','')
                if source=='KT-CLL' and (parent or name)!='Warlord':continue
                display=names.get((source.lower(),name.casefold()),CLASS_CN.get(name,name))
                if source=='DnDBeyondDrops' and name=='Sorrow Knight':display='哀恸骑士'
                if parent:display=CLASS_CN.get(parent,parent)+' - '+display
                n=parent+' - '+name if parent else name
                if source=='GrimHollowPlayerPack' and name in ('College of Requiems','Inquisition Domain','Oath of Zeal','Misfortune Bringer'):continue
                label='ObojimaOathOfDelivery' if source=='ObojimaTalesYatamon' and name=='Oath of Delivery' else LABEL.get(source,source)
                out[n,label]=(n,display,label,entry.get('page'))
    return out.values()
