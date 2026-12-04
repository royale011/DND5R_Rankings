"""Observe the individual prerequisites for Bloodstroke in a real high-tier party."""
import json,shutil,subprocess,os
from parity_residual_run import WORK,HERE,ENTRY,patch
from specialist_results import runargs
from library import write

def run():
    base=WORK/'engine';root=WORK/'blood-witness';rt=root/'engine';shutil.copytree(base,rt,dirs_exist_ok=True)
    f=rt/'published-coverage/parity_illrigger.mjs'
    patch(f,"friend.special.parityBloodShield={owner:a,initial:dealt};","friend.special.parityBloodShield={owner:a,initial:dealt};globalThis.residualEvent?.(day,a,'diagnostic: Exsanguinate issued');")
    c=rt/'tier-adventure-days/trial/combat.mjs'
    patch(c,"if(attack&&attacker&&a.special.parityBloodShield)remain.protection.bloodstroke","""if(attack&&attacker&&a.special.parityBloodShield){
       globalThis.residualEvent?.(day,a.special.parityBloodShield.owner,'diagnostic: holder hit '+m.name+'/'+m.attack+'/gap='+(m.windowReach??day.combatReach??5)+'/temp='+t0);
    }
    if(attack&&attacker&&a.special.parityBloodShield)remain.protection.bloodstroke""")
    for file in ('level-15.json.gz','world.json.gz'):shutil.copyfile(WORK/'production'/file,root/file)
    trace=root/'trace.json';cmd=['node',str(rt/ENTRY['day']),*runargs('day0',15,'standard',128,16),'keys=Illrigger/Sanguine Knight/IllriggerRevised','run=raw']
    r=subprocess.run(cmd,capture_output=True,env={**os.environ,'DND5R_TRIAL_CACHE':str(root),'DND5R_BARBS':'on','DND5R_RESIDUAL_EVENTS':str(trace)})
    if r.returncode:raise ValueError(r.stderr.decode('utf8','replace')[-1300:])
    counts=json.loads(trace.read_text('utf8'))
    write('parity-residual-bloodstroke-witness.csv',['阶段','等级','日程','本职/子职','事件','次数'],((*k.split('|'),n) for k,n in counts.items() if 'diagnostic:' in k or 'Bloodstroke' in k))
    print([(tag,sum(v for n,v in counts.items() if tag in n)) for tag in ('issued','holder hit','Bloodstroke')],flush=True)
if __name__=='__main__':run()
