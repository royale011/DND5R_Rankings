"""Schedule the final strict reaction pass across all matched environments under one bounded pool."""
from concurrent.futures import ThreadPoolExecutor,wait,FIRST_COMPLETED
from pathlib import Path
import argparse,json,time,traceback
from barbs_fixed_service import WORK,FIXROOT,perform
from barbs_named_jobs import LROOT,jdump
from library import TMP

def tasks():
    jobs=[('common',g,r,l) for g,r,l,_ in json.loads((WORK/'published-confirmation-plan.json').read_text('utf8'))['jobs']]
    jobs.extend(('common','final-selective','standard',l) for l in range(1,21))
    jobs.extend(('ambuscade',g,'standard',l) for g in ('final-production','final-shelves') for l in range(1,6))
    specialist=json.loads((TMP/'specialist-actions/affected.json').read_text('utf8'))
    jobs.extend(sorted({('specialist','final-production',v['env'],v['lv']) for v in specialist['tasks'] if v['kind']=='day0'}))
    markers=json.loads((LROOT/'source-layers/expected.json').read_text('utf8'))
    for label in markers['sources']:
        row=json.loads((LROOT/'source-layers'/label/'registration.json').read_text('utf8'))
        jobs.extend((label,*t) for t in row['jobs'])
    return jobs

def run(workers):
    all_=set(tasks())
    # Preserve a mix of large institution-wide levels and small source-specific comparisons.
    jobs=sorted(all_,key=lambda x:(x[3],x[2]!='standard',x[0]!='common',x[1]))
    pending={k:0 for k in jobs};futures={}
    def status(q):
        layer,g,r,l=q
        return (FIXROOT/'resolved-reactions'/layer/g/r/f'L{l}'/'checked.json')
    with ThreadPoolExecutor(workers) as pool:
        while pending or futures:
            now=time.monotonic()
            def large(q):return q[:3]==('common','final-production','standard')
            active_large=sum(large(q) for q in futures.values())
            ranked=sorted(pending,key=lambda q:(pending[q]>now,0 if large(q) and active_large<2 else 2 if large(q) else 1,q[3],q[2]!='standard'))
            for cell in ranked:
                if len(futures)>=workers or pending[cell]>now:break
                label,g,r,l=cell
                if large(cell) and active_large>=2 and any(not large(q) and pending[q]<=now for q in pending):continue
                if status(cell).exists():pending.pop(cell);continue
                if label=='common' and not (TMP/'parity'/g.removeprefix('final-')/'batches/complete'/r/'day1'/f'level-{l}.json.gz').exists():
                    pending[cell]=now+45;continue
                if label not in ('common','ambuscade','specialist') and not (LROOT/'source-layers'/label/'resolved'/g/r/f'L{l}.json.gz').exists():
                    pending[cell]=now+45;continue
                pending.pop(cell);active_large+=int(large(cell));futures[pool.submit(perform,g,r,l,label)]=cell
            if not futures:
                if pending:time.sleep(15)
                continue
            finished,_=wait(futures,timeout=25,return_when=FIRST_COMPLETED)
            for f in finished:
                cell=futures.pop(f);label,g,r,l=cell
                try:ok=f.result()
                except Exception as error:
                    loc=FIXROOT/'strict-errors'/label/g/r/f'L{l}.json';jdump(loc,{'coordinate':cell,'error':repr(error),'trace':traceback.format_exc()})
                    pending[cell]=time.monotonic()+120;print('retry',cell,repr(error)[:280],flush=True);continue
                if not ok:pending[cell]=time.monotonic()+70;continue
                jdump(status(cell),{'study':'strict-target and individual reaction starts','task':cell})
                print('signed',cell,flush=True)
    jdump(FIXROOT/'resolved-reactions/complete.json',{'jobs':len(all_),'labels':sorted({j[0] for j in all_})})
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--workers',type=int,default=5);run(p.parse_args().workers)
