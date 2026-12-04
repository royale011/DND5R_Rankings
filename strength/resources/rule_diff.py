"""Logical comparison of resource metadata/tables across SQLite versions and page layouts."""
from pathlib import Path
import json,sqlite3,sys
def diff(original,fresh):
    original,fresh=map(Path,(original,fresh));out={}
    for b in sorted(fresh.glob('resource-*.sqlite3')):
        if 'profiles-L' in b.name:continue
        a=original/b.name;cx=sqlite3.connect(':memory:',uri=True)
        cx.execute('attach database ? as old',(a.resolve().as_uri()+'?mode=ro',));cx.execute('attach database ? as fresh',(b.resolve().as_uri()+'?mode=ro',))
        try:
            tables=lambda n:{r[0] for r in cx.execute(f"select name from {n}.sqlite_master where type='table' and name not like 'sqlite_%'")}
            if tables('old')!=tables('fresh'):raise ValueError(('difference in resource tables',a,b))
            stats={}
            for t in sorted(tables('old')):
                if not t.replace('_','').isalnum():raise ValueError(t)
                q=f'select * from old."{t}"';r=f'select * from fresh."{t}"'
                stats[t]=[cx.execute(f'select count(*) from ({q})').fetchone()[0],cx.execute(f'select count(*) from ({r})').fetchone()[0],
                          cx.execute(f'select count(*) from ({q} except {r})').fetchone()[0],cx.execute(f'select count(*) from ({r} except {q})').fetchone()[0]]
            out[b.name]=stats
        finally:cx.close()
    return out
if __name__=='__main__':
    r=diff(*sys.argv[1:3]);Path(sys.argv[3]).write_text(json.dumps(r,sort_keys=True,indent=2)+'\n','utf8')
    print([(f,[(k,v)for k,v in q.items() if v[2:]!=[0,0]])for f,q in r.items() if any(z[-2:]!=[0,0]for z in q.values())])
