// Trusted entry. Actor, custody, session and resume handles are referee-only.
import {readFileSync} from 'node:fs';
import {createHash} from 'node:crypto';
import {basename} from 'node:path';
import {fileURLToPath} from 'node:url';
import {openPartyBattle} from './party_battle.mjs';
import {createCastingInventory} from './casting_inventory.mjs';
import {ids,D,L,real,dream} from './icecrown_geometry.mjs';
const root=new URL('../',import.meta.url),read=f=>readFileSync(new URL(f,root)),hash=x=>createHash('sha256').update(x).digest('hex');
const manifest=read('manifest.json');if(hash(manifest)!==basename(fileURLToPath(root)))throw Error('wrong F2 edition address');
for(const [f,h] of Object.entries(JSON.parse(manifest)))if(hash(read(f))!==h)throw Error('changed F2 module '+f);
export const binding=JSON.parse(read('adventure/icecrown-binding.json'));
const ref=binding.refs.f2.ref;
export function openIcecrown({seed=1,...f2}={}){
  if(Object.keys(f2).some(k=>!['plan','rounds','counters','resist','hostiles','lichLR'].includes(k)))throw Error('unsupported F2 input');
  let h;
  const stock=createCastingInventory({actors:ids.map(id=>({id,hands:2,canSpeak:true,wearingArmor:['Cleric','Rogue'].includes(id),sourceRef:ref})),
    items:ids.map(id=>({id:id+'-pouch',kind:'component-pouch',holder:id,sourceRef:ref})),clock:()=>h?.session.now??0,
    locate:id=>h?.session.position(id).at??real,withinReach:()=>false,accepts:()=>false});
  const members=binding.picks.map((pick,i)=>({id:ids[i],pick,zone:real,lastLongRestFinished:null,inventory:stock.forActor(ids[i])}));
  h=openPartyBattle({members,seed,f2,scene:{zones:[real,dream].map(id=>({id,sourceRef:ref})),verification:{sourceRef:ref,groups:{guards:L,patient:[D]}},
    briefing:'Conditioned F2 entry; Svalna did not enter. No F1 clearance, rest or item award.',
    geometry:{sense:({actorId})=>({visible:h?.frost.space.targets(actorId,60).filter(id=>h.frost.visible(actorId,id,60))??[]})}}});
  stock.bindSession(h.session);
  if(!h.session.startNative({zone:real,npcOperationId:'4a-f2'}))throw Error(JSON.stringify(h.session.assessment()));
  return h;
}
