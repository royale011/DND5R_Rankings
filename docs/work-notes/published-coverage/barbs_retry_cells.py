"""Apply repaired source-level decisions to recorded cells, without interrupting other signed jobs."""
import argparse,json,subprocess,sys,time
from pathlib import Path
from barbs_fixed_service import FIXROOT,perform
from barbs_named_jobs import jdump
from concurrent.futures import ThreadPoolExecutor

def one(coord):
    label,g,r,lv=coord
    if not perform(g,r,lv,label):return 2
    marker=FIXROOT/'resolved-reactions'/label/g/r/f'L{lv}'/'checked.json'
    jdump(marker,{'study':'strict-target and individual reaction starts','task':coord})
    log=FIXROOT/'strict-errors'/label/g/r/f'L{lv}.json'
    if log.exists():
        mode=json.loads(log.read_text('utf8'));mode['recovered']=True;jdump(log,mode)
    return 0

def watch():
    current=Path(__file__).resolve()
    while not (FIXROOT/'resolved-reactions/complete.json').is_file():
        waiting=[]
        for f in (FIXROOT/'strict-errors').rglob('*.json'):
            log=json.loads(f.read_text('utf8'));args=log['coordinate'];label,g,r,l=args
            if log.get('recovered') or (FIXROOT/'resolved-reactions'/label/g/r/f'L{l}'/'checked.json').is_file():continue
            waiting.append(args)
        def retry(args):
            cp=subprocess.run([sys.executable,'-B','-X','utf8',str(current),'--one',*map(str,args)],capture_output=True,encoding='utf8',errors='replace')
            if cp.returncode not in (0,2):print('repair pending',args,cp.stderr[-330:],flush=True)
        with ThreadPoolExecutor(1) as pool:list(pool.map(retry,waiting))
        time.sleep(40)
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--one',nargs=4);a=p.parse_args()
    if a.one:raise SystemExit(one((*a.one[:3],int(a.one[3]))))
    watch()
