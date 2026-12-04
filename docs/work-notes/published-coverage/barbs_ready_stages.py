"""Expose each fully resolved level as soon as all of its joint observations exist."""
from pathlib import Path
import json,time,os,sys
from barbs_named_join import registered,normal_assets,run_level
from barbs_named_jobs import LROOT,jdump
from barbs_fixed_service import FIXROOT
from barbs_named_results import ROOT,stage_versions
from barbs_inputs import WORK
from barbs_named_engine import sha

def run():
    engines=registered();scopes={tuple(j[:3]) for tag in ('official','published') for j in normal_assets(tag)};emitted=set()
    folder=Path(__file__).resolve().parent
    watched=[folder/n for n in ('barbs_named_join.py','barbs_fixed_integrate.py','barbs_named_results.py','barbs_ready_stages.py')]
    source=tuple(p.stat().st_mtime_ns for p in watched)
    for key in scopes:
        g,r,l=key;f=ROOT/g/r/f'L{l}.json.level-receipt.json';current=stage_versions(g,r,l)
        if f.is_file() and current is not None and json.loads(f.read_text('utf8')).get('dependencies')==current:emitted.add(key)
    while True:
        if source!=tuple(p.stat().st_mtime_ns for p in watched):
            os.execv(sys.executable,[sys.executable,'-B','-X','utf8',str(Path(__file__).resolve())])
        todo=set(scopes)
        for key in list(emitted):
            g,r,l=key;f=ROOT/g/r/f'L{l}.json.level-receipt.json'
            if not f.is_file() or json.loads(f.read_text('utf8')).get('dependencies')!=stage_versions(g,r,l):emitted.discard(key)
        todo-=emitted
        for tag in ('official','published'):
            desired={v for v in scopes if (v[0]=='official')==(tag=='official')}
            if desired<=emitted:jdump(ROOT/f'all-{tag}-ready.json',{'jobs':len(desired),'states':sorted(desired)})
        if not todo:break
        for g,r,l in sorted(todo,key=lambda q:(q[2],q[1]!='standard',q[0])):
            if g=='final-selective' and not (ROOT/'final-production'/r/f'L{l}.json.gz').is_file():continue
            if g!='official':
                base=FIXROOT/'resolved-reactions/common'/g/r/f'L{l}'
                if not (base/'confirmation1.receipt.json').is_file():continue
                config=FIXROOT/'field-plan.json'
                if not config.exists():continue
                world=json.loads(config.read_text('utf8'))['worlds'].get(g)
                if not world or not (FIXROOT/'fields'/world/r/f'L{l}.json.gz').is_file():continue
            else:
                spec=json.loads((WORK/'official-confirmation-plan.json').read_text('utf8'))
                if not (WORK/'batches'/spec['revision']/g/r/f'level-{l}-0-2048.json.gz').is_file():continue
            try:data=run_level(g,r,l,engines,False)
            except Exception as error:
                import traceback
                jdump(ROOT/'errors'/g/r/f'L{l}.json',{'task':[g,r,l],'error':repr(error),'trace':traceback.format_exc()})
                continue
            if data is None:continue
            emitted.add((g,r,l));p=ROOT/g/r/f'L{l}.json.gz';jdump(p.with_suffix('.level-receipt.json'),{'sha256':sha(p),'g':g,'region':r,'level':l,'dependencies':data['dependencies']})
        todo-=emitted
        if todo:time.sleep(65)
    jdump(ROOT/'complete-stages.json',{'jobs':len(emitted)})
if __name__=='__main__':run()
