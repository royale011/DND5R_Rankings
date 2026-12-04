"""Add the third paid Spellslinger route to the common three-way source archive."""
import json
from concurrent.futures import ThreadPoolExecutor
from barbs_inputs import WORK,packed,published
from barbs_named_engine import BASIC,sha
from barbs_run import snapshot,execute
from barbs_named_jobs import jdump
from barbs_pack import run as pack
from library import TMP

def run():
    g='final-selective';label='selective-confirmation';new=TMP/'parity/selective';old=TMP/'valda-selective/joined'
    rev=snapshot(BASIC);jobs=[(g,'standard',l,512) for l in range(1,21)]
    plan=WORK/(label+'-plan.json');jdump(plan,{'revision':rev,'anchor':'on','sourceEngine':BASIC.name,'jobs':jobs})
    def worker(l):
        assert published(g,l,root=old,label='full',anchor='legacy',regions=('standard',))
        assert published(g,l,root=new,label='complete',anchor='on',regions=('standard',))
        execute(g,'standard',l,512,rev,absolute=False,anchor='on',input_override=new)
    with ThreadPoolExecutor(2) as executor:list(executor.map(worker,range(1,21)))
    jdump(WORK/(label+'-complete.json'),{'revision':rev,'count':20,'plan':sha(plan)});pack(label,'selective')
if __name__=='__main__':run()
