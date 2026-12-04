"""Rebuild every personal Nova comparison from signed deliverables once scratch caches are removed."""
from pathlib import Path
import argparse,csv,gzip,hashlib,json,math
from zipfile import ZipFile
HERE=Path(__file__).resolve().parent

def sha(p):
    with p.open('rb') as fp:return hashlib.file_digest(fp,'sha256').hexdigest()

def asset(name):
    try:from official_damage_barbs_parent import asset as source
    except ModuleNotFoundError as error:
        if error.name!='official_damage_barbs_parent':raise
        return HERE/name
    return Path(source(name))

def freeze():
    from barbs_nova_personal import paid_source
    from barbs_inputs import save,packed
    from barbs_named_jobs import jdump
    run=json.loads((HERE/'official-barbs-nova-run.json').read_text('utf8'));pack={}
    for lv in range(1,21):
        f=paid_source(lv,run['rules'],run['dice']);source=packed(f)
        pack[str(lv)]={'sha256':sha(f),'share':source['share'],'levels':source['levels'],'rules':source['rules'],'dice':source['dice']}
    out=HERE/'official-barbs-nova-bard-endpoints.json.gz';save(out,pack)
    manifest={'data':out.name,'sha256':sha(out),'parent':run['oldRules'],'rules':run['rules'],'dice':run['dice'],
              'publishedControl':'official-barbs-nova-run.json','controlSHA256':sha(HERE/'official-barbs-nova-run.json')}
    jdump(HERE/'official-barbs-nova-offline.json',manifest)

def verify():
    mark=json.loads((HERE/'official-barbs-nova-offline.json').read_text('utf8'));src=HERE/mark['publishedControl']
    if sha(src)!=mark['controlSHA256']:raise ValueError(src)
    run=json.loads(src.read_text('utf8'));f=HERE/mark['data']
    if sha(f)!=mark['sha256'] or sha(HERE/run['archive'])!=run['archiveSHA256'] or sha(HERE/run['table'])!=run['tableSHA256']:raise ValueError('交付签名不一致')
    with gzip.open(f,'rt',encoding='utf8') as r:paid=json.load(r)
    parent=json.loads(asset('dpr-run.json').read_text('utf8'))
    if (parent['rules'],parent['dice'])!=(run['oldRules'],run['oldDice']):raise ValueError('父版不一致')
    previous=[]
    for name in ('dpr-levels.csv.gz','dpr-nova-off-levels.csv.gz'):
        f=asset(name)
        if sha(f)!=parent['sha256'][name]:raise ValueError(f)
        with gzip.open(f,'rt',encoding='utf-8-sig') as r:
            previous.append({(v['身份'],int(v['等级']),v['分项']):v for v in csv.DictReader(r)})
    with (HERE/run['table']).open(encoding='utf-8-sig') as fp:rows=list(csv.DictReader(fp))
    labels={'close_sustained':'近距持续','ranged_sustained':'远距持续','close_burst':'近距爆发','ranged_burst':'远距爆发','close_aoe':'近距范围','ranged_aoe':'远距范围'}
    # The parent contains both the stable English lane and its published Chinese component name.
    labels.update({v['lane']:v['分项'] for v in previous[0].values() if v['身份']=='Bard'})
    with ZipFile(HERE/run['archive']) as z:parts={lv:json.loads(gzip.decompress(z.read(f'Bard/{lv}.json.gz'))) for lv in range(10,21)}
    tested=0
    for row in rows:
        who=row['身份'];lv=int(row['实际等级']);l=row['lane'];key=who,lv,labels[l]
        old=[[float(m[key][h]) for h in ('N可归因%','own可归因%')] for m in previous]
        if who!='Bard':current=old
        elif lv<10:current=[paid[str(lv)]['levels'][l]['mixed'][:2]]*2
        else:
            cards=parts[lv]['cells'][l];w=paid[str(lv)]['share'];current=[]
            for side,idx in enumerate((3,4)):
                conditional=[math.fsum(c[1]*c[idx][j] for c in cards) for j in range(4)]
                if side==0 and conditional!=paid[str(lv)]['levels'][l]['conditional']:raise ValueError((key,'未重建付费端点'))
                current.append([a if a==b else math.fsum(((1-w)*a,w*b)) for a,b in zip(old[side],conditional[:2])])
        printed=[[float(row[c]) for c in ('混合N新星开%','混合own新星开%')],[float(row[c]) for c in ('混合N新星关%','混合own新星关%')]]
        if current!=printed:raise ValueError((key,current,printed))
        tested+=4
    if tested!=2400:raise ValueError(tested)
    print('完全由签名公开文件重建',len(rows),'格、',tested,'个原始百分比',flush=True)
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--freeze',action='store_true');a=p.parse_args()
    if a.freeze:freeze()
    verify()
