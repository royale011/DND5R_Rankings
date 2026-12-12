// A runnable example choosing from actual current declarations.
import {pathToFileURL} from 'node:url';
import {openMemoryHearing, times} from './memory_hearing.mjs';

export function has(scene,id,match=()=>true){
  return scene.view().attempts.some(d=>d.adapterId===id&&match(d));
}
export function walk(scene,...places){
  for(const to of places) scene.execute('walk',d=>d.to===to);
}
export function investigatePhoenix(scene){
  walk(scene,'tea','baduk');
  scene.execute('wait-for-baduk');
  scene.execute('ask-nobles');
  walk(scene,'tea');
  scene.execute('ask-proprietor');
  scene.execute('borrow-cup');
  walk(scene,'seat');
}
export function pursueAtDusk(scene){
  walk(scene,'worksite');
  scene.session.advanceTo(times.retreat);
  if(!has(scene,'follow-tiger')) return false;
  scene.execute('follow-tiger');
  walk(scene,'shrine');
  scene.execute('read-shrine');
  scene.execute('lift-lantern');
  walk(scene,'trailhead','worksite','seat');
  return true;
}
export function ceremony(scene){
  const {session}=scene;
  walk(scene,'park');
  session.advanceTo(Math.max(session.now,times.midnight));
  if(has(scene,'present-mementos')){
    const offers=scene.view().attempts.filter(d=>d.adapterId==='present-mementos');
    const max=Math.max(...offers.map(d=>d.items.length));
    scene.execute('present-mementos',d=>d.items.length===max);
    scene.execute('hear-won-ha');
    if(max!==3){
      scene.execute('seek-peace',d=>d.method==='Persuasion');
      if(has(scene,'make-promise')) scene.execute('make-promise');
    }
    if(has(scene,'public-correction')) scene.execute('public-correction');
  }
  session.advanceTo(times.end);
  return scene.result();
}

export function run(seed=1){
  const scene=openMemoryHearing({seed});
  investigatePhoenix(scene);
  scene.execute('write-record',d=>d.item==='folio-a'&&d.origin==='phoenix');
  scene.execute('request-introduction');
  walk(scene,'tea','estate');
  scene.execute('enter-garden');
  scene.execute('show-young-gi');
  scene.execute('borrow-amulet');
  walk(scene,'estate','tea','seat');
  if(!pursueAtDusk(scene)) throw Error('did not observe the fleeing tiger');
  scene.rest('long');
  scene.session.advanceTo(Math.max(scene.session.now,times.dawn));
  walk(scene,'annex');
  scene.execute('hand-in',d=>d.item==='folio-a');
  scene.execute('hand-in',d=>d.item==='record1');
  scene.execute('borrow-back',d=>d.item==='record1');
  const outcome=ceremony(scene);
  return {outcome,state:scene.state(),receipts:scene.known('hearing').facts.filter(f=>f.predicate==='accepted-history')};
}

if(process.argv[1]&&import.meta.url===pathToFileURL(process.argv[1]).href){
  console.log(JSON.stringify(run(Number(process.argv[2]??1)),null,2));
}
