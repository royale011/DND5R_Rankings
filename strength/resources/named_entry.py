from pathlib import Path
import json,gzip,sys,sqlite3,subprocess
from contextlib import closing
from ..function import FunctionStore
from ..function.named_profiles import raw
from ..function.kernel import materialize
from ..damage.named_cards import card
from ..storage import write_json,checksum
def check(folder,out):
    folder,out=Path(folder),Path(out);q=[];count=0
    with FunctionStore(folder)as f,closing(sqlite3.connect((folder/'function-builds.sqlite3').resolve().as_uri()+'?mode=ro',uri=True))as db:
        world=json.loads(gzip.decompress(f.meta.execute('select data from world where cohort=1').fetchone()[0]))
        for k,v,l in db.execute('select identity,variant,level from loadout order by 1,2,3'):
            p=raw(card(folder,k,l,v),world);count+=bool(p.get('barbsSource'))
            q.append([k,v,l,p])
        e=materialize(f,'named');script=Path(__file__).with_suffix('.mjs')
        measured=json.loads(subprocess.run(['node',str(script),str(e)],input=json.dumps(q,ensure_ascii=False).encode(),capture_output=True,check=True).stdout)
    if measured['interactions'] or len(q)!=320:raise ValueError(measured)
    result=dict(complete=True,inputs={n:checksum(folder/n) for n in ('function-builds.sqlite3','damage-build-cards.sqlite3')},state_before_reentry=count,real_engine=e.name,script=checksum(script),**measured)
    write_json(out/'named-entry-check.json',result);print(len(q),count,len(measured['actually_carried_scc']),len(measured['interactions']))
if __name__=='__main__':check(*sys.argv[1:])
