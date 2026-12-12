// Referee entry. Actual movement, actions and custody changes use Session time.
import {readFileSync} from 'node:fs';
import {openIcecrown} from './icecrown.mjs';
import {bindQuantityInventory} from './casting_inventory.mjs';
import {singleSpellHealing} from './f2-original.mjs';
import {D,real,ids} from './icecrown_geometry.mjs';
import {finishPolicy,gauntlet,F1,retreatEdge} from './icecrown_finish_policy.mjs';

function freeze(value){
  if(value&&typeof value==='object'){Object.values(value).forEach(freeze);Object.freeze(value);}
  return value;
}
export const finishSources=freeze(JSON.parse(readFileSync(new URL('./icecrown-finish-binding.json',import.meta.url))));
export const crystals=Object.freeze(Array.from({length:4},(_,i)=>`life-crystal-${i+1}`));
export const nextExecutor='Rogue';
const {refs}=finishSources;

// Spend the same Cleric's actual main action and slot on the F1 approach;
// do not replenish any of this treatment when the party crosses the sill.
function treatInF1(api,id,{main,spendMain}){
  if(id!=='Cleric'||api.space.zone(id)!==F1||!main()||!api.able(id))return false;
  const patient=ids.filter(p=>!api.unit(p).dead&&api.visible(id,p,60)&&api.unit(p).p.hp-api.unit(p).hp>=65)
    .sort((a,b)=>api.unit(a).hp-api.unit(b).hp)[0];
  if(!patient)return false;
  const q=api.ticket(id,'Heal');if(!q)return false;
  spendMain('Heal');
  if(api.stopped(id)){api.log('cast-interrupted',{id,spell:'Heal'});return true;}
  api.pay(id,q);
  const a=api.unit(id),t=api.unit(patient),r=q.t.cost.rank;
  const healed=singleSpellHealing(a,t,['slot',r],70+10*(r-6));
  for(const k of ['blinded','deafened','poisoned'])if(t[k])t[k]=false;
  api.log('pc-heal',{id,target:patient,spell:'Heal',rank:r,healed,sourceRef:refs.heal.ref});
  return true;
}

export function openFrostwing({seed=1,rounds=8,pursuit=false,offense=true,delivery='handoff',plan='mass',...unknown}={}){
  if(Object.keys(unknown).length||typeof pursuit!=='boolean'||typeof offense!=='boolean'||
      !['handoff','hold'].includes(delivery)||!['mass','heal','dream','word','cure','none'].includes(plan))throw Error('unsupported 4A input');
  const geometry=pursuit?gauntlet():null;
  if(geometry){
    // Project formation in the western arm, not printed positions. Do not
    // offer Svalna four targets in a single 20-ft sphere at the opening.
    Object.assign(geometry.seats,{Cleric:{x:-14,y:-11,w:1,zone:F1},Warlock:{x:-12,y:-9,w:1,zone:F1},
      Rogue:{x:-19,y:-9,w:1,zone:F1}});
  }
  const entities=crystals.map(id=>({id,kind:'item',holder:D}));
  let host,stock,arrow;
  const h=openIcecrown({seed,rounds,plan:plan==='none'?'mass':plan,continuation:{
    geometry,entry:geometry?.entry??real,zones:pursuit?[F1]:[],groups:{crystals,...(pursuit?{pursuers:Object.keys(geometry.foes)}:{})},
    scene:{entities,edges:pursuit?[{id:retreatEdge,from:F1,to:real,sourceRef:refs.f1.ref}]:[],
      predicates:crystals.map(entityId=>({id:`deliver:${entityId}`,kind:'delivery',entityId,recipient:nextExecutor,
        sourceRef:refs['f2-development'].ref})),
      objectives:[{id:'life-crystal-handoff',kind:'all',predicates:crystals.map(id=>`deliver:${id}`),sourceRef:refs['f2-development'].ref}]},
    briefing:pursuit?'F1 approach; pursue Svalna into F2 without resting.':'Conditioned F2 entry without Svalna; no F1 victory is credited.',
    // Mundane project loadout, not loot. The bow occupies one hand while
    // carried; the other is required to shoot it.
    stock:[{id:'shortbow',kind:'plain',uid:'Shortbow|XPHB',holder:'Rogue',held:true,hands:1,sourceRef:refs.bow.ref},
      {id:'arrows',kind:'plain',uid:'Arrow|XPHB',quantity:40,quantityUnit:'arrow',holder:'Rogue',sourceRef:refs.arrow.ref}],
    bind(h,s){host=h;stock=s;const {id,actor}=h.party.actors.find(m=>m.id==='Rogue');
      arrow=bindQuantityInventory({inventory:s.forActor(id),actor,session:h.session,
        definition:{unit:'arrow',uids:['Arrow|XPHB'],sourceRefs:[refs.arrow.ref]}});},
    install(api){
      const route=finishPolicy(api,{pursuit,offense,delivery,plan,crystals,nextExecutor,
        session:()=>host.session,stock:()=>stock,arrow:()=>arrow,source:finishSources});
      return {...route,pc(id,ctx){if(plan==='none'||!pursuit||!treatInF1(api,id,ctx))route.pc(id,ctx);}};
    }
  }});
  return Object.freeze({...h,resolution:()=>h.frost.extra.resolution()});
}
