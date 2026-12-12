// Read-only native participant binding for the closed Study / delivery control.
// This entry cannot authorize spells, rest, attacks or other character actions.
import {readFileSync} from 'node:fs';
import {createHash} from 'node:crypto';
const recipe=JSON.parse(readFileSync(new URL('./recipe.json',import.meta.url)));
const load=name=>import(new URL('../'+recipe.parent+'/adventure/'+name+'.mjs',import.meta.url));
const [{Actor,prepareProfiles},{bindCastingActor,bindCastingIO}]=await Promise.all([load('native'),load('casting_inventory')]);
const digest=v=>createHash('sha256').update(JSON.stringify(v)).digest('hex');
const require=(ok,message)=>{if(!ok)throw Error(message);};
function seat(member){
  const {id,pick,inventory}=member;
  const sel=Object.hasOwn(recipe.selections,pick)&&recipe.selections[pick];
  require(sel&&sel.pick===pick&&!member.grants&&sel.profile.level===recipe.level,'foreign Study participant');
  const raw=structuredClone(sel.profile);
  const env=recipe.worlds[sel.cohort];
  require(env&&raw.cls===sel.cls&&raw.level===sel.level&&raw.short===sel.short,'unverified profile');
  // A trial never reads an offensive spell or applies a rest. No spelling of
  // "known" or list entries is translated into prepared/casting permissions.
  // Retain the submitted payload separately and bind an empty action set.
  const world={...env,clericSet:new Set(env.clericList),adventurePrepared:Object.create(null)};
  world.adventurePrepared[id]={prepared:[],arcanum:[]};
  const [p]=prepareProfiles([{...raw,adventureActorId:id}],world);
  const actor=new Actor(p,world,0,0,'original');
  require(p.cls===raw.cls&&p.short===raw.short&&p.level===raw.level&&p.speed===raw.speed&&
    Number.isSafeInteger(p.speed)&&p.speed>0&&Number.isSafeInteger(p.mod.Investigation)&&
    actor.hp>0&&!actor.incapacitated&&!actor.dead,'unresolved physical profile');
  bindCastingActor(inventory,actor);
  const snapshot=()=>{
    const {revision:inventoryRevision,...visible}=inventory.read();
    const state=structuredClone({level:p.level,hp:actor.hp,dead:actor.dead,incapacitated:!!actor.incapacitated,
      speed:p.speed,slots:actor.slots,exhaust:actor.exhaust,mod:p.mod,stat:p.stat,advantage:p.adv,
      checkFloor:p.floor,inventory:visible});
    return {inventoryRevision,state,version:digest([id,sel.sourceId,inventoryRevision,state])};
  };
  const io=Object.freeze({snapshot,enumerate:()=>Object.freeze([]),commit:()=>false,
    plan(){throw Error('Study control does not admit other payment families');}});
  bindCastingIO(inventory,actor,io);
  return Object.freeze({id,identity:pick,selection:sel.sourceId,actor,io,sourceInventory:Object.freeze([])});
}

export function openStudy({members}){
  require(members.length===3&&members.map(m=>m.id).join('|')==='focal|keeper|receiver'&&
    members[1].pick==='Fighter'&&members[2].pick==='Rogue','wrong Study roster');
  const actors=members.map(seat);
  return Object.freeze({actors,sourceSnapshot:digest([recipe.version,recipe.parent,...actors.map(m=>[m.id,m.selection])])});
}
