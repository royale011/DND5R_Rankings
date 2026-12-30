// Referee-only roster before play and at the original return, with no extra briefing.
import {pathToFileURL} from 'node:url';
import {resolve} from 'node:path';
const {openStormCove, playCove}=await import(pathToFileURL(resolve(process.argv[2],'storm_cove.mjs')));
for (const {world,policy} of JSON.parse(process.argv[3])) {
  const game=openStormCove(world);
  const roster=()=>game.party.actors.map(({id,actor})=>({
    id,role:actor.p.cls,prepared:[...actor.prepared],slots:actor.slots.slice(),
  }));
  const begin=roster();
  const end=playCove(game,{...policy,finish:false});
  console.log(JSON.stringify({begin,after:roster(),when:end.at,status:game.league.report().status}));
}
