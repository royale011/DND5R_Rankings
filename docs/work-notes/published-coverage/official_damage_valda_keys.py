"""Update the identifier on existing preview exports and prove all numeric columns stayed identical."""
import hashlib
import json
from official_damage_barbs_inputs import HERE,OUT,rows,save,key_digest
from official_damage_personal_release import manifest,sha
from extension_damage_publish import book_key
from extension_damage_sources import SHELF_NAMES
from valda_selective import KEY,SELECT


def run():
    old=KEY+' [仅换Flawed Reconstruction]';books=SHELF_NAMES[2];receipts=[]
    files=[*(HERE/n for n in ('extension-damage-ready-levels.csv.gz','extension-damage-ready-tiers.csv')),
           *(OUT/n for n in ('extension-barbs-dpr-ready-levels.csv.gz','extension-barbs-dpr-ready-tiers.csv.gz','extension-damage-personal-ready-levels.csv.gz'))]
    for f in files:
        if not f.is_file():continue
        prior=sha(f);data=list(rows(f));columns=tuple(data[0]);others=[k for k in columns if k!='计算身份']
        digest=lambda rs:key_digest([[r[k] for k in others] for r in rs]);before=digest(data);changed=seen=0
        for r in data:
            if r['身份']==KEY and r['书架']==books:
                if r['计算身份'] not in (old,SELECT):raise ValueError((f,r['计算身份']))
                seen+=1;changed+=r['计算身份']!=SELECT;r['计算身份']=SELECT
            elif r['计算身份']==old:raise ValueError(('别的书架占用单换身份',f))
        if not seen:continue
        if sha(f)!=prior:continue
        if changed:save(f,columns,([r[k] for k in columns] for r in data))
        after=sha(f);read=list(rows(f))
        if digest(read)!=before or any(r['计算身份']!=SELECT for r in read if r['身份']==KEY and r['书架']==books):raise ValueError(('计算键以外存在变化',f))
        if 'personal-ready-levels' in f.name:
            m=OUT/'extension-damage-personal-ready-run.json';v=json.loads(m.read_text('utf8'))
            if v['file']==f.name and v['sha256']==prior:
                v['sha256']=after;v['selective_identity']=SELECT;manifest(m,v)
        receipts.append((f.name,len(data),seen,changed,before,prior,after));print(f.name,'单换',seen,'本次修订',changed,flush=True)
    for lv in range(1,21):assert book_key(KEY,2)==SELECT
    save(OUT/'extension-damage-selective-key-audit.csv',('文件','总行数','单换行','本次变更标识数','其余全部列SHA256','旧文件SHA256','新文件SHA256'),receipts)


if __name__=='__main__':run()
