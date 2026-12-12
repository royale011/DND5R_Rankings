// Level 18 only. All lengths/placements beyond the original floor sample are
// project scene geometry. No route, die result or destination is taken on trust.
import {readFileSync} from 'node:fs';
import {openOutlook} from './outlook.mjs';
import {room,shelf,threshold,same} from './outlook_geometry.mjs';

const {rules}=JSON.parse(readFileSync(new URL('./outlook-ridge-rules.json',import.meta.url)));
const project='P2:4E18-ridge-observation', ridge='Carapace-Ridge';
const nodes={
  'West Bench':[-15,5,100], 'East Bench':[5,5,100],
  'Cliff Foot':[-15,5,0], 'Open Foot':[5,5,0],
  'West Sign':[-25,15,0], 'East Sign':[5,15,0],
  'Vent Approach':[-20,45,0], 'Vent Mouth':[-20,70,0], 'North Bank':[-20,125,0], 'Stone Bypass':[-60,55,0],
  'North Trail':[-55,130,0], 'Blind Cleft':[5,190,0], 'Fork':[-215,290,0],
  'Screened Spur':[-430,510,0], 'Open Spur':[-420,460,0],
  [ridge]:[-515,595,0],
};
const bunker=[-480,530,0], openRidge=[-485,525,0];
const vents=[[-20,75,0],[-10,80,0],[-10,90,0],[-20,95,0],[-30,85,0]];
const dist=(a,b)=>Math.hypot(...a.map((x,i)=>x-b[i]));
const mix=(a,b,t)=>a.map((x,i)=>x+(b[i]-x)*t);
const roads=[];
// The long routes are screened until their marked sightline at the endpoint.
function pair(from,to,{mode='walk',lip=null,source='47d',dc=null,end=null}={}){
  const origin=lip?[lip[0]*5,lip[1]*5,150]:nodes[from], dest=end??nodes[to];
  roads.push({from,to,mode,lip,source,dc,origin,dest});
  if(to!==ridge)roads.push({from:to,to:from,mode,lip,source,dc,origin:dest,dest:origin});
}
pair(shelf,'West Bench',{mode:'climb',lip:[-3,1],source:'47a'});
pair(shelf,'East Bench',{mode:'climb',lip:[1,1],source:'47a',dc:15});
pair('West Bench','Cliff Foot',{mode:'climb',source:'47a'});
pair('East Bench','Open Foot',{mode:'climb',source:'47a',dc:15});
pair('Cliff Foot','Open Foot');
pair('Cliff Foot','West Sign');
pair('Open Foot','East Sign');
pair('West Sign','Vent Approach',{source:'47b'});
pair('Vent Approach','Vent Mouth',{source:'47b'});
pair('Vent Mouth','North Bank',{source:'47b'});
pair('North Bank','North Trail',{source:'47b'});
pair('West Sign','Stone Bypass');
pair('East Sign','Vent Approach');
pair('Stone Bypass','North Trail');
pair('North Trail','Blind Cleft',{mode:'road'});
pair('North Trail','Fork',{mode:'road'});
pair('Fork','Screened Spur',{mode:'road'});
pair('Fork','Open Spur',{mode:'road'});
pair('Screened Spur',ridge,{mode:'road',source:'480'});
pair('Open Spur',ridge,{mode:'road',source:'480',end:openRidge});

const SKILL={Athletics:0,Stealth:1,Investigation:3,Perception:5,Survival:6}; // native p.skills order
const clue={
  listen:{skill:'Perception',dc:20,source:'47d',sense:'hearing',value:'Sounds of battle to the northwest'},
  tracks:{skill:'Survival',dc:16,source:'47f',sense:'sight',value:'A trail of bootprints leading northwest'},
  bodies:{skill:'Investigation',dc:14,source:'47f',sense:'sight',value:'Three mangled glabrezus and a trail of blood northwest'},
};
const battleSites=new Set(['West Sign','East Sign']);
const listeningPosts=new Set(['West Sign','East Sign','Vent Approach','North Trail','Fork']);
const nearDemons=new Set(['Open Foot','East Sign']); // rock blocks sight in the west descent and bypass
const outlookFoes=[['degloth',[0,10,0]],['degloth',[-5,5,0]],['vlazok',[0,5,0]],['vlazok',[5,10,0]]];
const ridgeFoes=[['quavilithku',bunker],['kakkuu',[-480,535,0]],['kakkuu',[-475,530,0]],['kakkuu',[-475,535,0]]];
const ridgeSight=['A cliff above a beach and a multicolored sea of clouds.',
  'A tower and a half-submerged stone fort are visible through blowing fog.',
  'A huge dead spider and banners depicting a woman-headed spider and snarling wolf heads flank an ongoing battle.'];
const gaps=[
  'Spell and item routes (Fly, Spider Climb, Feather Fall, Dimension Door, Teleport), falls and rescue; no slot or item is charged for an unbound effect.',
  'Battle at combat contact (including demon mercy/interrogation), additional skill aids and exchange of trail clues, and chapter 10 play after the arrival post.',
  'Ridge bunker fight, Vaeve’s later offer, the armies, advancement and finding/banishing Kas are separate chapter 10 play, not level-18 accomplishments.',
];

export function openOutlookRidge({observationSeconds=4800,...options}={}){
  if(!Number.isSafeInteger(observationSeconds)||observationSeconds<3601||observationSeconds>14400)
    throw Error('choose an observation horizon of 3601–14400 seconds; not an in-world chase deadline');
  return openOutlook(options, world=>continuation(world,observationSeconds));
}

function continuation(w,end){
  const {ids,clock,pos,coords,member,dice,observe,note,need,keys,plan,transfer,observed,able,canHear,placeCell,schedule,flames}=w;
  const ref=k=>rules[k]?.ref.sourceId??w.ref(k), body=id=>member(id).actor;
  const foot=new Map(), moving=new Map(), trials=new Set(), encounters=new Map(), arrivals=new Map();
  const blocked=new Map(), adapters=[], paceByActor=new Map(), down=new Set();
  let geyserStart=null, geyserRound=0;
  const outside=id=>pos(id)!==room&&pos(id)!==threshold;
  function atFeet(id){
    const trip=moving.get(id);
    if(trip)return trip.roll&&trip.roll.total<trip.dc?trip.origin:
      mix(trip.origin,trip.dest,Math.max(0,Math.min(1,(clock()-trip.at)/trip.duration)));
    if(pos(id)===shelf){const p=coords(id);return p?[p[0]*5,p[1]*5,150]:null;}
    return foot.get(id)??null;
  }
  function add(id,source,methods){adapters.push({id,sourceRef:ref(source),testRefs:['tests/adventure_outlook_ridge.mjs'],
    edition:'outlook-ridge-18-v1',propose:()=>[],begin:()=>({ok:true}),...methods});}
  const use=()=>({ok:true,apply:true});
  function skill(id,name,{adv=false,dis=false}={}){
    const a=body(id), bonus=a.p.skills[SKILL[name]]-2*a.exhaust;
    need(Number.isSafeInteger(bonus),'skill not present on this actual selection');
    const faces=[dice.die(20)];if(adv!==dis)faces.push(dice.die(20));
    let face=adv&&!dis?Math.max(...faces):dis&&!adv?Math.min(...faces):faces[0];
    if(id==='Rogue'&&a.p.trained.has(name))face=Math.max(10,face);
    return {skill:name,bonus,faces,face,total:face+bonus};
  }
  const routes=id=>roads.filter(r=>r.from===pos(id)&&(!r.lip||r.from!==shelf||same(coords(id),r.lip)));
  const distanceFt=r=>Math.ceil(dist(r.origin,r.dest));
  const lightAt=(p,id)=>{
    const holder=flames().find(([item,lit])=>item.startsWith('pouch:')&&lit)?.[0].split(':')[1];
    const lamp=holder&&pos(holder)===pos(id)?atFeet(holder):null;
    return lamp&&p&&dist(lamp,p)<=20?'bright':'dim'; // no light carried through a bend
  };
  function foePack(foes){return foes.map(([kind,feet],i)=>({id:`${kind}-${i+1}`,sourceRef:ref(kind),feet,...rules[kind].stats}));}
  function initiative(members,foes=[]){
    const actors=members.map(id=>({id,total:dice.die(20)+body(id).p.stat[1]-2*body(id).exhaust}));
    const groups=new Map();for(const f of foes){
      if(!groups.has(f.name))groups.set(f.name,dice.die(20)+Math.floor((f.dex-10)/2));
      actors.push({id:f.id,total:groups.get(f.name)});
    }
    // Static order for ties is a stated project pre-choice. Count 20 loses a tie.
    return actors.sort((a,b)=>b.total-a.total);
  }
  function contact(id,to,key,r){
    const isRidge=to===ridge, open=isRidge?r.from==='Open Spur':nearDemons.has(to);
    if(!open)return null;
    const point=atFeet(id), pack=foePack(isRidge?ridgeFoes:outlookFoes);
    const p=paceByActor.get(id), roll=p==='slow'||p==='normal'?skill(id,'Stealth',{dis:p==='normal'}):null;
    const light=lightAt(point,id), notices=pack.filter(f=>{
      const range=Number(f.senses[0].match(/ (\d+) ft\./)[1]);
      return dist(f.feet,point)<=range&&(!roll||roll.total<f.passive);
    });
    const scene=isRidge?'carapace-bunker':'cliff-demons', sourceRef=ref(isRidge?'486':'478');
    note('hostile-sightline',{id,scene,sourceRef,atFeet:point,light,roll,notices:notices.map(f=>f.id)});
    observe(id,[{subject:scene,predicate:'visible-creatures',value:isRidge?'Four spider-fiends working in the carapace':'Four demons at the bottom of the cliff',sense:'sight'}],key);
    if(!notices.length&&!encounters.has(scene))return null;
    const previous=encounters.get(scene);
    const witnesses=previous?[...new Set([...previous.witnesses,id])]:[id];
    const pcOrder=previous?previous.order.some(x=>x.id===id)?previous.order:
      [...previous.order,...initiative([id])].sort((a,b)=>b.total-a.total):initiative([id],pack);
    const encounter={sourceRef,scene,openedAt:previous?.openedAt??clock(),witnesses,order:pcOrder,opponents:pack,
      noticedBy:notices.map(f=>f.id),intent:isRidge?'emerge from the carapace and attack':'attack and draw in demons that see the fight',
      boundary:'initiative rolled; the tactical exchange must be played next'};
    encounters.set(scene,encounter);blocked.set(id,scene);
    note('initiative-at-contact',{id,scene,sourceRef});
    return scene;
  }

  const occupiedLip=(id,lip)=>ids.some(k=>k!==id&&(pos(k)===shelf&&same(coords(k),lip)||moving.get(k)?.to===shelf&&same(moving.get(k).lip,lip)));
  add('travel','47a',{
    precheck(o,d){const id=o.actorId;need(able(id)&&!moving.has(id),'actor is not free to travel');keys(d,['adapterId','to','pace']);
      const r=routes(id).find(r=>r.to===d.to);need(r,'no such adjacent route from your current position');
      need(r.mode==='climb'?d.pace===undefined:['normal','slow'].includes(d.pace),'choose a bound travel pace (no pace modifier on a climb)');
      const a=body(id), speed=a.p.speed-5*a.exhaust,length=distanceFt(r);
      need(speed>0,'no movement available');
      if(r.to===shelf)need(!occupiedLip(id,r.lip),'upper landing occupied');
      const rate=r.mode==='road'?Math.min(speed,d.pace==='slow'?20:30):speed/(r.mode==='climb'||d.pace==='slow'?2:1);
      return plan(Math.ceil(6*length/rate),{...r,length,pace:d.pace??null,onInterrupt:true});
    },
    begin:use,interrupt:use,
    resolve(ctx){const {actorId:id,plan:p}=ctx;
      const {roll}=moving.get(id);
      const arrived=!(roll&&roll.total<p.dc||p.to===shelf&&occupiedLip(id,p.lip));
      return {ok:true,apply:true,payload:{roll,arrived},effects:arrived?[transfer(id,p.from,p.to)]:[],
        information:[{sourceRef:ref(p.source),feet:arrived?p.length:0,mode:p.mode}]};
    },
    apply(ctx,d){const {actorId:id,plan:p,phase}=ctx;
      if(phase==='begin'){moving.set(id,{...p,at:clock(),roll:p.dc?skill(id,'Athletics'):null});return;}
      moving.delete(id);
      if(phase==='interrupt'){note('travel-interrupted',{id,from:p.from,to:p.to,sourceRef:ref(p.source)});return;}
      const {roll,arrived}=d.payload;note('traversal',{id,from:p.from,to:p.to,feet:arrived?p.length:0,mode:p.mode,pace:p.pace,roll,arrived,sourceRef:ref(p.source)});
      if(!arrived)return;
      foot.set(id,p.dest);paceByActor.set(id,p.pace);
      if(p.to===shelf)placeCell(id,p.lip);
    },
  });
  function clueHere(id,kind){return kind==='listen'?canHear(id)&&(listeningPosts.has(pos(id))||pos(id)===shelf&&same(coords(id),[-3,1])):
    battleSites.has(pos(id));}
  add('seek-trail','47d',{
    precheck(o,d){const id=o.actorId;keys(d,['adapterId','method']);
      need(Object.hasOwn(clue,d.method)&&clueHere(id,d.method),'no accessible trail evidence with that sense here');
      need(!trials.has(JSON.stringify([id,d.method,pos(id)])),'the same actor already examined this source at this post');
      return plan(6);
    },
    resolve(ctx){const id=ctx.actorId,method=ctx.attempt.method,c=clue[method];
      const roll=skill(id,c.skill,{adv:paceByActor.get(id)==='slow'&&method==='listen'&&roads.some(r=>r.mode==='road'&&r.to===pos(id))});
      return {ok:true,apply:true,payload:{...c,roll},information:[{sourceRef:ref(c.source),method}]};
    },
    apply(ctx,{payload:p}){const id=ctx.actorId;trials.add(JSON.stringify([id,ctx.attempt.method,pos(id)]));
      note('trail-check',{id,location:pos(id),sourceRef:ref(p.source),roll:p.roll,dc:p.dc});
      if(p.roll.total>=p.dc)observe(id,[{subject:'Kas-trail',predicate:'heading',value:p.value,sense:p.sense}],ctx.actionId);
    },
  });

  // Count 20 recurs on this same clock. Only the one selected vent erupts.
  add('vent-count-20','47b',{
    world(){need(geyserStart!==null&&clock()===geyserStart+6*(geyserRound+1),'not count 20');
      const index=geyserRound%vents.length, point=vents[index];
      const inRange=ids.filter(id=>outside(id)&&atFeet(id)&&dist(point,atFeet(id))<=5&&!body(id).dead);
      const raw=inRange.length?dice.sum(8,10):null;
      const hits=inRange.map(id=>{
        const a=body(id), roll=able(id)?dice.die(20)+a.p.save[1]-2*a.exhaust:null, pass=roll!==null&&roll>=18;
        const amount=id==='Rogue'&&able(id)?pass?0:Math.floor(raw/2):pass?Math.floor(raw/2):raw;
        return {id,roll,amount};
      });
      return {ok:true,apply:true,payload:{vent:index+1,point,raw,hits},interruptActors:hits.filter(h=>h.amount>0&&h.amount>=body(h.id).hp+body(h.id).temp).map(h=>h.id)};
    },
    apply(ctx,{payload:p}){
      geyserRound++;
      for(const {id,amount} of p.hits){
        const a=body(id);if(amount&&a.hp>0)a.hit(amount,dice,true);
        else if(amount&&a.hp===0&&!a.dead){
          const taken=Math.max(0,amount-a.temp);a.temp=Math.max(0,a.temp-amount);
          if(taken){if(a.stable){a.stable=false;a.successes=0;a.failures=0;}a.failures++;a.dead=taken>=a.p.hp||a.failures>=3;}
        }
        if(a.hp===0&&!a.dead&&!a.stable&&!down.has(id)){
          down.add(id);schedule({at:clock()+6,adapterId:'vent-death-save',id,sourceRef:ref('death-save')});
        }
      }
      note('eruption',{...p,dc:18,sourceRef:ref('47b')});
      schedule({at:clock()+6,adapterId:'vent-count-20',sourceRef:ref('47b')});
    },
  });
  add('vent-death-save','death-save',{
    world(ctx){return {ok:true,apply:true,payload:ctx.attempt.id};},
    apply(ctx,{payload:id}){const a=body(id);a.deathSave(dice);note('death-save',{id,hp:a.hp,dead:a.dead,stable:a.stable,sourceRef:ref('death-save')});
      if(!a.hp&&!a.dead&&!a.stable)schedule({at:clock()+6,adapterId:'vent-death-save',id,sourceRef:ref('death-save')});
      else down.delete(id);},
  });
  add('pursuit-entry','474',{observes:['knowledge'],world:()=>({ok:true,effects:[observed('Malaina-secret','knowledge','not-yet-learned')]})});

  function committed(e){
    if(e.type!=='completion'||e.adapterId!=='travel'||!e.changes?.length)return;
    const id=e.actorId,{at:to,from}=e.changes[0];
    const r=roads.find(r=>r.from===from&&r.to===to);
    const point=foot.get(id);
    if(geyserStart===null&&vents.some(v=>dist(point,v)<=30)){
      geyserStart=clock();
      schedule({at:clock()+6,adapterId:'vent-count-20',sourceRef:ref('47b')});
      note('geyser-initiative',{id,sourceRef:ref('47b'),order:initiative(ids.filter(outside)),count:20,firstAt:clock()+6});
    }
    const encounter=contact(id,to,e.actionId,r);
    if(to===ridge){
      observe(id,[{subject:ridge,predicate:'battlefield',value:ridgeSight.join(' '),sense:'sight'}],e.actionId);
      arrivals.set(id,{id,at:e.at,eventId:e.id,sourceRef:ref('480'),nextSourceRef:ref('486'),feet:point,from,encounter,
        entryConditions:member(id).io.snapshot().state,flames:flames()});
    }
  }
  const terminal=id=>arrivals.has(id);
  return {
    adapters,deadline:{at:end,sourceRef:project},worldEvents:[{at:0,adapterId:'pursuit-entry',sourceRef:ref('474')}],
    zones:Object.keys(nodes).map(id=>({id,sourceRef:id===ridge?ref('480'):project})),
    edges:roads.map(r=>({id:r.from+'>'+r.to,from:r.from,to:r.to,sourceRef:ref(r.source)})),
    canDeclare:op=>op==='travel'||op==='seek-trail',committed,
    guard(id){need(!blocked.has(id),'gap: tactical handoff, '+blocked.get(id));need(!terminal(id),'at the chapter 10 handoff');
      need(!moving.has(id),'actor is already travelling');},
    reserves:(z,p,except)=>z===shelf&&ids.some(id=>id!==except&&moving.get(id)?.to===shelf&&same(moving.get(id).lip,p)),
    position(id){const trip=moving.get(id),z=pos(id),feet=atFeet(id);
      if(trip||nodes[z])return {zone:z,feet,elevationFt:feet[2],...(trip?{toward:trip.to}: {})};},
    visible(id){
      if(!outside(id))return {};
      const z=pos(id),feet=atFeet(id),inTransit=moving.has(id);
      return {light:lightAt(feet,id),trails:inTransit||terminal(id)||blocked.has(id)?[]:routes(id).map(r=>({
        // Only at either last spur is the low dip visible.
        to:r.to,mode:r.mode,feet:distanceFt(r)})),
        trailSearch:inTransit||terminal(id)||blocked.has(id)?[]:Object.keys(clue).filter(k=>clueHere(id,k)&&!trials.has(JSON.stringify([id,k,z]))),
        ...(feet&&vents.some(v=>dist(v,feet)<=30)?{vents:vents.filter(v=>dist(v,feet)<=30).map(p=>[...p])}:{}),
        ...(terminal(id)?{scene:ridgeSight,contact:blocked.has(id)?'The bunker detail has spotted you.':'You have reached the ridge.'}:{}),
        ...(blocked.has(id)?{hostiles:encounters.get(blocked.get(id)).opponents.map(({name,feet})=>({name,feet}))}:{})};
    },
    missing(){return encounters.has('cliff-demons')?[{part:'pursuit',sourceRef:ref('478'),
      reason:'An alerted Outlook encounter is waiting for tactical resolution'}]:[];},
    unbound:gaps,
    report:()=>({ridge:{sourceRef:ref('480'),chapter10SourceRef:ref('486'),observationSeconds:end,
      arrivals:[...arrivals.values()],encounters:[...encounters.values()],geyserStart,geyserRound,
      next:arrivals.size?{site:ridge,scene:'carapace-bunker',opponents:foePack(ridgeFoes),
        sourceRef:ref('486'),vaeve:{sourceRef:ref('488'),initialPosition:'out of sight',hasSpoken:false}}:null}}),
  };
}
