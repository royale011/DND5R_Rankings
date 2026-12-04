"""Keep the original funded alternative reports and reconfirm them under final reaction prerequisites."""
import json
from barbs_inputs import WORK
from barbs_named_engine import build,BASIC,sha
from barbs_guard_engine import guarded
from barbs_named_jobs import jdump
from barbs_run import execute,snapshot
from barbs_pack import run as pack
from barbs_purchase_results import run as summarize

def run():
    core=guarded(build(BASIC));revision=snapshot(core)
    for old,tag,out,source in [('purchase-confirmation','purchases-strict','barbs-purchases-strict.csv',WORK/'inputs/purchases'),
                               ('purchase-refund','purchases-redeemed-strict','barbs-purchases-redeemed-strict.csv',WORK/'refund-inputs')]:
        base=json.loads((WORK/(old+'-plan.json')).read_text('utf8'));study=old+'-strict';plan=WORK/(study+'-plan.json')
        jdump(plan,{**base,'revision':revision,'sourceEngine':core.name})
        for g,r,l,n in base['jobs']:execute(g,r,l,n,revision,absolute=True,rescreen=True,anchor='legacy',input_override=source)
        jdump(WORK/(study+'-complete.json'),{'revision':revision,'count':len(base['jobs']),'plan':sha(plan)})
        summarize(study,out);pack(study,tag)
if __name__=='__main__':run()
