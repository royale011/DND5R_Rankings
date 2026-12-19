// Reviewed 3E operation registry. No combat handler, condition, action receipt,
// roster or ritual threshold is accepted from the scenario controller.
import {readFileSync} from 'node:fs';
import {enemy,control,offense,reduceHP} from './native-battle.mjs';
import {ordinaryArenaSight} from './visible_arena.mjs';

const {profiles,refs}=JSON.parse(readFileSync(new URL('./ritual-binding.json',import.meta.url)));
export const REF='project:3E-warrens-to-temple-v1';
export const ENTRY=96, CUTOFF=ENTRY+120; // allied breach withdrawal after two minutes; no further battle observation
const testRefs=['tests/adventure_ritual.mjs'];
const corridorLight='5etools-src/data/adventure/adventure-rot.json#/adventureData/0/data/8/entries/5/entries/7/entries/0/entries/1/entries/0';
const requireThat=(v,m)=>{if(!v)throw Error(m);return v;};
const stamp='3e-native-reading';
export const obs=(subject,field,value)=>({kind:'observed',subject,field,value});
export const guardIds=Object.freeze(Array.from({length:5},(_,i)=>`escort-${i+1}`));
const wizard=(number,gap,height=0)=>({id:`wizard-${number}`,number,profile:'Red Wizard',zone:`roost-${number}`,gap,height});
export const stations=Object.freeze([wizard(1,25),wizard(3,30),wizard(4,45),wizard(5,15),
  {id:'rath',number:6,profile:'Rath Modar',zone:'red-chapel',gap:40,height:0},
  ...[8,9,10,11,12].map((n,i)=>wizard(n,[55,62,65,50,72][i],50)),
  {id:'severin',number:13,profile:'Severin',zone:'sanctuary',gap:105,height:100}].map(Object.freeze));
export const officiants=Object.freeze(stations.filter(s=>s.number!==13).map(s=>s.id));
export const variants=Object.freeze(['assault','chant','divert','restart','halt']);

export function ritualRegistry(day,roster,{variant,edition,...rest}){
  requireThat(!Object.keys(rest).length&&variants.includes(variant)&&day.lv>=11&&day.lv<=16,'unreviewed 3E operation registry');
  let frame=null, started=false, escortStarted=false, summoned=false, lost=false, progress=0, inadequate=0, everUnknown=false;
  const history=[], rows=new Map(), byFoe=new WeakMap(), paidTurns=new WeakSet();
  function enroll(data){
    const {id,profile,height=0}=data;
    const e=enemy(day,profile,{},profiles), slots={...e.m.slots};
    // Named source variant: the printed spire wizards have each cast one Fly
    // immediately before temple entry. The spell is NOT concentration on the rite.
    const flying=profile==='Red Wizard'&&height>0;
    if(flying)slots[3]--;
    const r={...data,e,slots,altitude:height,flying,down:false,rev:0,opportunity:null};
    function snapshot(){return {version:JSON.stringify([r.rev,e.hp,e.lr,e.order??null,e.stopped,e.spell??null,r.flying,r.altitude]),
      state:{hp:e.hp,dead:e.hp<=0,sourceRef:e.m.sourceRef,initiative:e.order??null,slots:{...slots},position:r.down?'floor-'+r.number:r.zone,
        concentratedOn:r.flying?'Fly':null,altitude:r.altitude,lastMain:r.opportunity?.paid??null,
        stopped:e.stopped,control:e.stopped?e.spell??null:null,legendaryResistance:e.lr}};}
    const io={snapshot,enumerate:()=>[],commit:()=>false}; // native writes use the owner-turn quote below, never Session controller IO
    if(flying)e.sceneDamage=damage=>{
      if(!r.flying)return;
      const dc=Math.min(30,Math.max(10,Math.floor(damage/2))),face=e.hp>0?day.r.die(20):null;
      frame.events.push(world([obs(id,'flight',face!==null&&face+e.m.save[2]>=dc?'maintained':'ended')],{damage,dc,face,sourceRef:refs.fly.ref,saveRuleRef:refs.concentration.ref}));
      if(face!==null&&face+e.m.save[2]>=dc)return;
      r.flying=false;r.altitude=0;r.down=true;e.prone=true;r.rev++;
      const from=r.zone,to='floor-'+r.number;
      const fall=day.r.sum(height/10,6);
      reduceHP(e,fall,'bludgeoning');
      frame.events.push(world([{kind:'transfer',mode:'movement',from,to,edgeId:`${from}>${to}`,ids:[id],capacity:1,loads:[{id,units:1}]}],{fall}));
    };
    rows.set(id,r);byFoe.set(e,r);
    return Object.freeze({id,role:'npc',identity:profile,zone:data.zone,io});
  }
  const actors=Object.freeze([...stations,...guardIds.map(id=>({id,profile:'Dragonclaw',zone:'pens',gap:5}))].map(enroll));
  const adapter=Object.freeze({id:stamp,edition,sourceRef:refs.ritual.ref,testRefs,
    observes:['ritual-action','initiative','site','flight','guide','control'],propose:()=>[]});
  const world=(effects,detail)=>({adapterId:stamp,effects,detail});
  const position=id=>frame.positions.find(p=>p.id===id)?.at;
  const gap=r=>r.down?Math.ceil(Math.sqrt(r.gap*r.gap-r.height*r.height)):r.gap;
  const foothold=r=>r.down?'floor-'+r.number:r.zone;
  function availability(r,s){
    const e=r.e;
    if(e.hp<=0)return 'dead';
    if(s.shifted||e.shifted||e.sealed||e.stingSleep||e.stunnedBy!==undefined||e.sorrowBy||e.parityScream||e.barrier||
      e.incapacitated||e.fearFrom||e.restrained||position(r.id)!==foothold(r))return 'unresolved';
    if(!e.stopped)return 'able';
    // This counter is not a condition. Here only a paid Halt can establish an
    // unavailable action. Web/Entangle restraint is not Incapacitated; wall
    // isolation needs a line/site model. Their generic counters prove neither.
    if(e.spell==='Command'&&r.haltFrom===e.owner&&e.stopped===1){e.stopped=0;r.haltFrom=null;return 'command-halt';}
    return 'unresolved';
  }
  function main(r,kind,sourceRef,effect,reading){
    const turn=r.opportunity;
    requireThat(turn?.frame===frame&&turn.r===frame.boundary.round&&frame.boundary.kind==='turn'&&byFoe.get(r.e)===r,
      'wrong NPC own-turn lease');
    const io=actors.find(a=>a.id===r.id).io;
    const version=io.snapshot().version;
    // Quote the single main action on this exact native turn; no payment may
    // be carried to the next slot or charged twice in the same slot.
    const q=Object.freeze({turn,version,kind});
    requireThat(q.turn===r.opportunity && q.version===io.snapshot().version&&!paidTurns.has(q.turn),'stale or spent NPC main action');
    paidTurns.add(q.turn);turn.paid=kind;r.rev++;
    const detail=effect();
    frame.events.push({adapterId:stamp,actorId:r.id,payment:{paid:true,claim:kind,path:sourceRef,timing:'native-own-turn',cost:{main:1}},
      effects:reading?[obs(r.id,'ritual-action',reading)]:[],detail:{action:kind,sourceRef,...detail}});
  }
  function command(i,r){
    const actor=day.party[i];
    if(actor.p.cls!=='Cleric'||r!==2)return;
    const target=rows.get('wizard-11');
    requireThat(target.e.hp>0&&gap(target)<=60&&position(target.id)===foothold(target),'unbound Command target');
    const old=day.combatReach;day.combatReach=gap(target);
    let used;
    try{used=control(day,i,[target.e],{onlyControl:'Command'});}finally{day.combatReach=old;}
    requireThat(used,'Halt requires a real prepared and payable Command');
    if(target.e.spell==='Command'&&target.e.stopped===1)target.haltFrom=i;
    frame.events.push(world([obs(target.id,'control',target.haltFrom===i?'Halt':'saved')],{sourceRef:refs.command.ref,caster:roster[i].id}));
  }
  function open(id,zone,now,positions){
    const temple=id==='3e-temple'&&zone==='temple', escort=id==='3e-escort'&&zone==='pens';
    requireThat((temple&&!started&&now===ENTRY||escort&&!escortStarted&&now<ENTRY-12)
      && roster.every(m=>positions.some(p=>p.id===m.id&&p.at===zone)),'unbound/reopened 3E initiative');
    if(temple)started=true;else escortStarted=true;
    const group=(temple?stations.map(s=>s.id):guardIds).map(id=>rows.get(id));
    const foes=group.map(r=>r.e);
    let chants=new Set(), unknown=false;
    // The "pens" escort contact is the 5-ft approach to the *departing*
    // escort at the lit lava-tube corridor mouth, not combat in dark cells.
    // In the temple only the declared floor-level black-to-red chapel line
    // has incoming attacks here: open interior, visible figures in dim light.
    // No sight ruling through the central whorl or up to the sanctuary/spires.
    const sight=ordinaryArenaSight(temple?refs.layout.ref:corridorLight,({attacker,defenderId,positions:p})=>{
      const r=byFoe.get(attacker);
      return group.includes(r)&&p.some(x=>x.id===defenderId&&x.at===zone)&&
        p.some(x=>x.id===r.id&&x.at===foothold(r))&&
        (temple?r.id==='rath'&&r.altitude===0&&gap(r)===40:guardIds.includes(r.id)&&gap(r)===5);
    });
    const arena={sourceRef:temple?refs.layout.ref:refs.pens.ref,testRefs,...sight,turnOffset:b=>Math.floor(6*b.ordinal/b.count),
      // The existing single-target PC lane below already adjudicates this
      // visible approach. Project only that actual target's handle/distance;
      // never its printed identity, HP, defenses, slots or hidden ritual role.
      observeDamage({actor,actorId,foes:targets,positions:p}){
        requireThat(p.some(x=>x.id===actorId&&x.at===zone),'PC observation outside its source lane');
        return {sourceRef:temple?refs.layout.ref:refs.pens.ref,targets:targets.flatMap(e=>{
          const r=byFoe.get(e);
          requireThat(group.includes(r)&&r.id!=='severin'&&p.some(x=>x.id===r.id&&x.at===foothold(r)), 'unbound PC target observation');
          return e.sight!==false&&gap(r)<=(actor.p.cls==='Cleric'?60:80)?[{target:e,handle:r.id,distanceFt:gap(r)}]:[];
        })};
      },
      certify:({positions:p})=>group.every(r=>p.some(x=>x.id===r.id&&x.at===foothold(r)))};
    function playerTurn(_,i,r){
      const a=day.party[i];
      if(a.incapacitated||a.special.incapacitated)return true;
      if(temple&&variant==='halt')command(i,r);
      if(temple&&variant!=='assault')return true;
      // Only one legal visible target per ordinary legacy dispatch; do not let
      // pooled native reach, splash, or a downed/off-board figure stand in for geometry.
      const rr=group.find(x=>x.e.hp>0 && x.id!=='severin' && gap(x)<=(a.p.cls==='Cleric'?60:80));
      if(!rr)return true;
      const distance=gap(rr),old=day.combatReach;
      try{day.combatReach=distance;offense(day,i,[rr.e],false,{round:r,urgent:true,ally:!temple});}
      finally{day.combatReach=old;}
      return true;
    }
    function npc(_,e,round,attack,status){
      const r=group[frame.boundary.index-16];
      requireThat(r?.e===e&&byFoe.get(e)===r&&frame.boundary.round===round&&r.opportunity?.r!==round,'NPC initiative identity changed');
      r.opportunity={r:round,frame,paid:null};
      const available=availability(r,status),officiant=temple&&r.id!=='severin';
      if(available!=='able'){
        if(officiant){
          unknown||=available==='unresolved';
          frame.events.push(world([obs(r.id,'ritual-action',available==='unresolved'?'unresolved':'lost-turn')],{reason:available}));
        }
        return true;
      }
      const upper=r.number>=8&&r.number<=12;
      // Rath hands guidance to a Red Wizard and attacks. He is not a free
      // sixth participant. Severin's mask/body maintains the site, not a chant.
      const useRite=officiant&&r.id!=='rath'&&(variant==='assault'||upper&&variant!=='divert'&&
        !(variant==='restart'&&[3,4].includes(round)&&r.number===8));
      if(useRite){
        main(r,'ritual-own-turn',refs.ritual.ref,()=>{chants.add(r.id);return {area:position(r.id),guidance:r.number===8};},'chant');
      }else if((!temple||r.id==='rath'||r.id==='severin') && gap(r)<=e.m.reach&&day.choices(roster.map((_,i)=>i)).length){
        main(r,e.m.attack,e.m.sourceRef,()=>{
          const old=day.combatReach;try{day.combatReach=gap(r);attack();}finally{day.combatReach=old;}
          return {range:gap(r)};
        },officiant?'other-action':null);
      }else if(officiant){
        main(r,'Dash',refs.dash.ref,()=>({extraMovement:r.flying?60:e.m.speed,moved:0}), 'other-action');
      }
      return true;
    }
    return {arena,foes,options:{rounds:temple?(CUTOFF-ENTRY)/6:(ENTRY-now)/6|0,reach:escort?5:30},dispatch:{sceneInitiative:true,
      onTurn:playerTurn,enemyAction:npc,finished:()=>temple?summoned:foes.every(e=>e.hp<=0)},
      before(boundary,now,positions){frame={boundary,now,positions,events:[]};
        if(!temple)return;
        if(boundary.kind==='encounter'||boundary.kind==='round-end'){
          const mask=positions.find(p=>p.id==='dragon-mask');
          requireThat(mask?.holder==='severin'&&mask.at==='sanctuary','mask removal or displaced Severin needs a source binding');
        }
        if(boundary.kind==='encounter')frame.events.push(world([obs('summoning','site','mask-in-sanctuary'),obs('wizard-8','guide','Rath-handoff')]));
        if(boundary.kind==='round-end'){
          everUnknown||=unknown;
          if(chants.size>=5){progress++;inadequate=0;}else if(++inadequate>=2)progress=0;
          // Do not allow unresolved turns to shut off the loop or certify a finish.
          if(!everUnknown)summoned=progress>=10;
          const potential=group.filter(r=>r.id!=='severin'&&r.e.hp>0).length;
          const permanent=!summoned&&!lost&&potential<5&&!everUnknown;
          if(permanent)lost=true;
          const sample={round:boundary.round,at:now,chants:[...chants],progress,inadequate,potential,summoned,lost,unknown};
          history.push(sample);
          frame.events.push(world([obs('summoning','initiative','round-ended'),...(permanent?[obs('summoning','site','irrecoverable')]:[])],sample));
          chants=new Set();unknown=false;
        }
      },after(){const events=frame.events;frame=null;return events;}};
  }
  return Object.freeze({actors,adapter,open,history:()=>structuredClone(history),
    state:()=>({started,escortStarted,escortDefeated:guardIds.every(id=>rows.get(id).e.hp<=0),summoned,lost,everUnknown}),
    nativeFoes:()=>[...rows.values()].map(r=>r.e)});
}
