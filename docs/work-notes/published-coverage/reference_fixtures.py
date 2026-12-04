"""Archive the original 13 ordinary classmates and Ref who set the common comparison conditions."""
from pathlib import Path
from hashlib import sha256
import gzip,json,zipfile,io,os
from library import HERE,ROOT,CORE,stable,write
ARCHIVE=HERE/'reference-fixtures.zip'
PREVIOUS=ROOT/'tmp/tier-adventure-days'
def load_fixed(name):
    if ARCHIVE.is_file():
        with zipfile.ZipFile(ARCHIVE) as z:return json.loads(gzip.decompress(z.read(name)))
    return json.loads(gzip.decompress((PREVIOUS/name).read_bytes()))
def freeze():
    encoded={};audit=[]
    for name in ['world.json.gz',*(f'level-{lv}.json.gz' for lv in range(1,21))]:
        original=(PREVIOUS/name).read_bytes();data=json.loads(gzip.decompress(original));raw=data
        if name!='world.json.gz':
            keep=['Ref',*CORE];profiles=[];ids={};families={}
            def take(i):
                if i not in ids:ids[i]=len(profiles);profiles.append(data['profiles'][i])
                return ids[i]
            for k in keep:
                families[k]=[[[[[take(i) for i in idx],w] for idx,w in draws] for draws in win] for win in data['families'][k]]
            raw=dict(lv=data['lv'],profiles=profiles,families=families,gearWeights=data['gearWeights'])
            for k in keep:
                for after,before in zip(families[k],data['families'][k]):
                    for a,b in zip(after,before):
                        assert [([profiles[i] for i in idx],w) for idx,w in a]==[([data['profiles'][i] for i in idx],w) for idx,w in b]
        body=stable(raw).encode();encoded[name]=gzip.compress(body,6,mtime=0)
        audit.append((name,sha256(original).hexdigest(),sha256(body).hexdigest(),len(raw.get('profiles',[]))))
    buf=io.BytesIO()
    with zipfile.ZipFile(buf,'w') as z:
        for name,value in encoded.items():
            info=zipfile.ZipInfo(name,(2026,12,1,0,0,0));info.compress_type=zipfile.ZIP_STORED;z.writestr(info,value)
    path=ARCHIVE.with_suffix('.tmp');path.write_bytes(buf.getvalue());os.replace(path,ARCHIVE)
    write('reference-fixtures.csv',['输入','原始已核包SHA256','保留使用部分的展开SHA256','不同配置'],audit)
    print(len(encoded),'frozen inputs;',ARCHIVE.stat().st_size,'bytes')
if __name__=='__main__':freeze()
