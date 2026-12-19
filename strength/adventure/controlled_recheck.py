"""Separate re-evaluation of a frozen controlled edition. Explicit, audited scenarios only."""
import argparse
import importlib
import json
from pathlib import Path
import shutil
import tempfile

from . import controlled_edition
from .live_pilot import HERE, ROOT, encode, sha, tree, refresh_runtime_manifests
from .module_loot_review import at
from .native_edition import once
from .validation import verify_bundle

EXTENSIONS = {'0.3':'focus_trial','1.2':'condition_trial','3.1':'dispel_trial','3.2':'dispel_trial',
              '6.1':'witness_trial','6.2':'history_trial'}
PARENTS = {
    'controlled.mjs':'f6f625e3891e9ced0028483c1b8ffa630fd799d5788aa0a7f5e6050418d1ab77',
    'controlled_edition.py':'27aa770080fa71cc4d67503cdfec81e2e1d579dbb4b59b19272a8946236c5239',
    'controlled_civil.py':'518d916740efdf524a61db5a23b39e8dc7a22a4a6ac0b29894575493d93bfca9',
}


def register(data, name, pins):
    for key,(path,pointer,expected) in pins.items():
        path=Path('5etools-src/data')/path
        if not (ROOT/path).resolve().is_relative_to(ROOT/'5etools-src/data'):
            raise ValueError('unreviewed source location')
        raw=(ROOT/path).read_bytes()
        row=at(json.loads(raw),pointer)
        controlled_edition.verified(name+'/'+key,encode(row),expected)
        ref=dict(ref=path.as_posix()+'#'+pointer,sha256=expected,documentSha256=sha(raw),row=row)
        if data['rules'].setdefault(key,ref)!=ref:
            raise ValueError('conflicting rule: '+key)


def mount(raw, selected):
    imports=[]
    routes=[]
    for i,code in enumerate(selected):
        imports.append(f"import * as trial{i} from './{EXTENSIONS[code]}.mjs';")
        routes.append(f"'{code}':trial{i}")
    header='\n'.join(imports)+'\nconst trials=Object.freeze({'+','.join(routes)+'});\n'
    raw=header.encode()+raw
    def change(old,new):
        nonlocal raw
        raw=once(raw,old.encode(),new.encode())
    change('  const inventory=createCastingInventory',"""  for(const mod of Object.values(trials)){
    if(mod.equipment)items.push(...mod.equipment(rule,{kit,level}));
  }
  const inventory=createCastingInventory""")
    change('  return {civil:inventory.civil,', '  return {kit,level,heal,reach,grants,view,stable,stand,civil:inventory.civil,')
    change("arm='both',holySymbol=true", "arm='both',dispelPolicy='conserve',holySymbol=true")
    change('  const opts={level,', """  check(['conserve','commit-high','record'].includes(dispelPolicy),'unknown dispel plan');
  const opts={level,""")
    change('const observed=perform(w,task,option);',
           'const observed=perform(w,task,option,dispelPolicy);')
    change('function perform(w,task,option){','function perform(w,task,option,dispelPolicy){')
    change('  if(civil.routes[scenario])',"""  if(Object.hasOwn(trials,scenario)){
    const r=trials[scenario].perform(w,{tier:t,option,scenario,dispelPolicy});
    check(r&&typeof r.why==='string'&&r.why.length>0&&[true,false,null].includes(r.observed),'unbound local observation');
    check(['performed','no-route','no-opportunity','unimplemented','interrupted'].includes(r.attempt),'unbound trial attempt');
    check(typeof r.gap==='string'&&r.gap.length>0||r.gap===null&&['3.1','3.2'].includes(scenario),
          'need remaining coverage boundary');
    return r;
  }
  if(civil.routes[scenario])""")
    change('detail:observed.why,gap:civil.routes[scenario]?.gap??gaps[scenario]??null,events:',
           'detail:observed.why,attempt:observed.attempt??null,gap:observed.gap??civil.routes[scenario]?.gap??gaps[scenario]??null,events:')
    return raw


def build(work,levels=controlled_edition.LEVELS,*,selected=None):
    work=Path(work).resolve()
    selected=tuple(EXTENSIONS if selected is None else selected)
    if not selected or len(set(selected))!=len(selected) or not set(selected)<=EXTENSIONS.keys():
        raise ValueError('supply distinct reviewed scenario codes')
    if work.is_relative_to(ROOT):
        raise ValueError('external work directory required')
    for name,expected in PARENTS.items():
        controlled_edition.verified(name,(HERE/name).read_bytes(),expected)
    base=controlled_edition.build(work,levels)
    verify_bundle(base,base.name)
    with tempfile.TemporaryDirectory(dir=work) as tmp:
        dest=Path(tmp)/'controlled-recheck'
        shutil.copytree(base,dest)
        (dest/'manifest.json').unlink()
        adv=dest/'adventure'
        data=json.loads((adv/'controlled.json').read_bytes())
        data.update(edition='controlled-recheck-v1',controlledParent=base.name,
                    recheckProducer=sha(Path(__file__).read_bytes()),extensions={})
        for code in selected:
            name=EXTENSIONS[code]
            mod=importlib.import_module('.'+name,__package__)
            data['extensions'][code]=dict(name=name,producer=sha((HERE/(name+'.py')).read_bytes()))
            if any(EXTENSIONS[other]==name for other in selected[:selected.index(code)]):
                continue
            register(data,name,mod.PINS)
            for file in [name+'.mjs',name+'_policy.mjs']:
                if not (HERE/file).exists() and file.endswith('_policy.mjs'):
                    continue
                with (adv/file).open('xb') as f:
                    f.write((HERE/file).read_bytes())
        (adv/'controlled.json').write_bytes(encode(data))
        entry=adv/'controlled.mjs'
        entry.write_bytes(mount(entry.read_bytes(),selected))
        refresh_runtime_manifests(dest)
        manifest=encode(tree(dest))
        (dest/'manifest.json').write_bytes(manifest)
        out=work/sha(manifest)
        if not out.exists():
            dest.rename(out)
        verify_bundle(out,out.name)
        verify_bundle(base,base.name)
        return out


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--work',type=Path,required=True)
    parser.add_argument('--scenario',action='append',choices=EXTENSIONS)
    args=parser.parse_args()
    print(build(args.work,selected=args.scenario))
