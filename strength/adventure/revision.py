"""Explicit next-edition corrections; never change the frozen/current replay cache.

This overlay fixes demonstrated execution defects. It does NOT claim that the
legacy four-policy controller or all scene abstractions have been replaced.
"""
from __future__ import annotations

import hashlib
import json
from pathlib import Path
import tempfile

from .skill_check_rules import transform as skill_checks

HERE = Path(__file__).resolve().parent
EDITION = 'adventure-policy-development-v3'


def install(original: dict[str, str]) -> dict[str, str]:
    files = dict(original)
    actions = 'tier-adventure-days/trial/actions.mjs'
    from ..function import career_rules
    if career_rules.MODULE in files:
        # Named programs apply their class-owner check when materialized.
        for guard in ('if(career.canUseMind(a))chance+=.16;', 'else if(total<dc&&career.canUseMind(a)){'):
            if files[actions].count(guard)!=1:
                raise ValueError('unverified named skill rule')
        evidence = dict(edition='career-turn', module=career_rules.MODULE)
    else:
        patched, evidence = skill_checks(files[actions].encode('utf8'))
        files[actions] = patched.decode('utf8')
        if 'tier-adventure-days/trial/combat.mjs' in files:
            career_rules.install(files, named=False)
    files['adventure/skill-check-rules.json'] = json.dumps(evidence, ensure_ascii=False, sort_keys=True)

    def edit(path, old, new, count=1):
        actual = files[path].count(old)
        if actual != count:
            raise ValueError(('unreviewed adventure revision seam', path, old[:80], actual, count))
        files[path] = files[path].replace(old, new)

    scenes = 'tier-adventure-days/trial/scenes.mjs'
    edit(scenes,
         'if(!found&&d.policy>=2){d.overnight();found=routeExists(d,all,10);}',
         'if(!found&&d.policy>=2&&d.overnight()!==false){found=routeExists(d,all,10);}')
    driver = 'function_vector_driver.mjs'
    files['adventure/companion_skills.mjs'] = (HERE/'companion_skills.mjs').read_text('utf8')
    files[driver] = "import {companionSkills} from './adventure/companion_skills.mjs';\n" + files[driver]
    edit(driver,"const helpers=['Guard','Guide'].map(j=>commoner(ref,j));",
         """const helpers=['Guard','Guide'].map(j=>{
    const helper=commoner(ref,j);
    return spec.helperMode==='legacy'?helper:companionSkills(helper);
  });""")
    files['adventure/metrics.mjs'] = (HERE / 'metrics.mjs').read_text('utf8')
    files[driver] = "import {appendDay,episodeValue,metricLayout} from './adventure/metrics.mjs';\n" + files[driver]
    edit(driver, 'values.push(...metrics);previous=d;', 'appendDay(values,metrics,di);previous=d;')
    edit(driver, 'sum+=run(strategy,seat,ix,spec.train)[0];',
         'sum+=episodeValue(run(strategy,seat,ix,spec.train),spec.kind,spec.days);')
    edit(driver, 'score+=run(0,seat,i,spec.train)[0];',
         'score+=episodeValue(run(0,seat,i,spec.train),spec.kind,spec.days);')
    edit(driver, "if(spec.kind==='field'||spec.days.length===1)v+=observed[0];\n        else for(let j=0;j<spec.days.length;j++)v+=observed[13*j]/spec.days.length;",
         'v+=episodeValue(observed,spec.kind,spec.days);')
    edit(driver, 'const sums=[],paths=[],costs={};', 'const sums=[],paths=[],costs={};let layout=null;')
    edit(driver, 'const row=run(policy,seat,i,spec.seed);',
         '''const row=run(policy,seat,i,spec.seed);
      const actualLayout=metricLayout(row,spec.kind);
      if(layout&&JSON.stringify(layout)!==JSON.stringify(actualLayout))throw new Error('variable metric layout');
      layout=actualLayout;''')
    edit(driver, 'all[seat]={policy,mean:', 'all[seat]={metric_layout:layout,policy,mean:')
    edit(driver, 'return {samples:spec.samples,seed:',
         'return {adventure_edition:'+json.dumps(EDITION)+',coverage_complete:false,samples:spec.samples,seed:')
    return files


def materialize(store, label, work):
    from strength.function.kernel import materialize as previous_kernel
    base = previous_kernel(store, label)
    original = {p.relative_to(base).as_posix(): p.read_text('utf8')
                for p in base.rglob('*') if p.is_file() and p.name != 'function-engine.json'}
    files = install(original)
    hashes = {k: hashlib.sha256(v.encode()).hexdigest() for k, v in sorted(files.items())}
    manifest = {'edition': EDITION, 'parent': base.name, 'files': hashes,
                'coverage_complete': False, 'weights_changed': False}
    encoded = json.dumps(manifest, sort_keys=True, separators=(',', ':')).encode()
    work = Path(work).resolve()
    if work == base or work.is_relative_to(base):
        raise ValueError('cannot modify the previous runtime')
    dest = work / hashlib.sha256(encoded).hexdigest()
    if dest.exists():
        if (dest / 'adventure-engine.json').read_bytes() != encoded or any(
                hashlib.sha256((dest / k).read_bytes()).hexdigest() != v for k, v in hashes.items()):
            raise ValueError('changed content-addressed adventure runtime')
        return dest
    work.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=work) as folder:
        tmp = Path(folder) / 'src'
        tmp.mkdir()
        for key, value in files.items():
            path = (tmp / key).resolve()
            if not path.is_relative_to(tmp.resolve()):
                raise ValueError('invalid scenario module path')
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(value.encode())
        (tmp / 'adventure-engine.json').write_bytes(encoded)
        tmp.rename(dest)
    return dest
