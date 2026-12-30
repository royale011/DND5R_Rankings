"""Build the addressed 1C watch edition without rewriting the museum ancestor."""
from __future__ import annotations

import argparse
import json
from pathlib import Path
import tempfile

from . import museum_edition as parent
from .museum_watch_rules import sources

PARENT_RUNTIME = '753dd5c289f2415f0f498d75591be4916eda8e3c7fc3d65f13daf557376587ed'


def bind_runtime(raw):
    # Opt-in seam in a derived copy only. The full digest and unique anchors
    # fail closed instead of applying this binding to a different museum.
    if parent.digest(raw) != PARENT_RUNTIME:
        raise ValueError('museum watch requires the reviewed museum runtime')
    text = raw.decode()

    def once(old, new):
        nonlocal text
        if text.count(old) != 1:
            raise ValueError('changed museum seam: ' + old)
        text = text.replace(old, new, 1)

    once("import {play} from './museum_script.mjs';", "import {installWatch} from './museum_watch.mjs';")
    once('isDeepStrictEqual, parseArgs', 'isDeepStrictEqual')
    once('project:museum-bounded-pursuit-v2', 'project:1C-museum-watch')
    once("const TEST=[", "const TEST=['tests/adventure_museum_watch.mjs','tests/test_adventure_museum_watch.py',")
    # Forward distinct disturbances and actual player movement/door state.
    once("locked=true;trip();alert('wing-guard');", "locked=true;alarm=true;watchRules.noise('gallery','pedestal');")
    once("windowBroken=true;trip();alert('wing-guard');", "windowBroken=true;alarm=true;watchRules.noise('gallery','window');")
    once("caseBroken=true;alert('ore-guard');", "caseBroken=true;watchRules.noise('ore','glass');")
    once('const onMove=(ctx,d)=>traveled(', 'const onMove=(ctx,d)=>watchRules.traveled(')
    once("if(locked&&[edge('bay','gallery')", "if(watchRules.bayBarred()&&[edge('bay','gallery')")
    once("barred:['gallery','bay'].includes(z)&&locked", "barred:['gallery','bay'].includes(z)&&watchRules.bayBarred()")
    once("  timed(0,'admission',CARD);timed(close,'closing',REF);\n  if(schedule.at!=null&&schedule.at<end)timed(schedule.at,'recipient-walk',REF);", '''  const sceneEdges=[...edges];
  const forget=(...names)=>{for(const n of names){const i=spec.findIndex(a=>a.id===n);need(i>=0,'absent museum adapter '+n);spec.splice(i,1);}};
  const watchRules=installWatch({card,condition,ids,egg,receiver,close,end,clock,at,pos,able,available,
    stages,surrendered,detained,action,world,later,timed,forget,sceneEdges,transfer,custody,reading,
    checked,checkedMove,walkOptions,move,onMove,offered,yes,no,apply,identity,dice,
    setAlarm:()=>{alarm=true;}, locked:()=>locked,
    stop:(actors,status,reason,sourceRef)=>{encounter??={at:clock(),actors,status,reason,sourceRef};}});
  timed(0,'admission',CARD);watchRules.schedule();''')
    once("{kind:'passenger',id:receiver,zone:schedule.start},...Object.keys(stations).map(id=>({kind:'passenger',id,zone:id+'-post'}))", '...watchRules.entities')
    once("[...edges.flat(),'approach']", 'sceneEdges.flat()')
    once('edges:edges.map', 'edges:sceneEdges.map')
    once("possibleBerths:['quay','annex']", 'possibleBerths:watchRules.berths')
    once('return {at:z,people:', 'return {...watchRules.sense(z),at:z,people:')
    once('able(id)&&outside.includes(at(id))', 'able(id)&&watchRules.outside.includes(at(id))')
    start = text.index('    coverageGaps.push(...[')
    end = text.index('if(encounter)coverageGaps.push(encounter);', start)
    text = text[:start] + '    coverageGaps.push(...watchRules.gaps);' + text[end:]
    once('assumptions,authoritySchedule:schedule', 'assumptions:watchRules.assumptions,authoritySchedule:watchRules.condition,ancestor:card.watch.ancestor,watch:watchRules.result()')
    # The parent CLI intentionally keeps its original outdoor map and script.
    return text[:text.index('if(process.argv[1]&&pathToFileURL')].encode()


def build(work, picks=None):
    work = Path(work).resolve()
    evidence = sources()
    ancestor = parent.build(work, picks)
    frozen = {p.name: p.read_bytes() for p in ancestor.iterdir()}
    files = {name: raw for name, raw in frozen.items() if name != 'manifest.json'}
    files['museum.mjs'] = bind_runtime(files['museum.mjs'])
    card = json.loads(files['card.json'])
    card['watch'] = dict(ancestor=ancestor.name, ancestorRuntime=PARENT_RUNTIME,
                         rules=evidence, producer=parent.digest(Path(__file__).read_bytes()))
    files['card.json'] = parent.encode(card)
    for name in ('museum_watch.mjs', 'museum_watch_policy.mjs'):
        files[name] = (parent.HERE / name).read_bytes()
    manifest = parent.encode({name: parent.digest(raw) for name, raw in files.items()})
    dest = work / parent.digest(manifest)
    files['manifest.json'] = manifest
    if not dest.exists():
        with tempfile.TemporaryDirectory(dir=work) as tmp:
            stage = Path(tmp) / 'edition'
            stage.mkdir()
            for name, raw in files.items():
                (stage / name).write_bytes(raw)
            stage.rename(dest)
    if {p.name: p.read_bytes() for p in dest.iterdir()} != files:
        raise ValueError('damaged museum watch edition')
    if {p.name: p.read_bytes() for p in ancestor.iterdir()} != frozen:
        raise ValueError('changed museum ancestor')
    return dest


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--work', required=True, type=Path)
    parser.add_argument('--pick', action='append', help='repeat four times; same selection format as museum_edition')
    args = parser.parse_args()
    print(build(args.work, args.pick))
