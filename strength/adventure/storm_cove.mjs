// Opt-in Storm child. Effects use the parent's live Session and Actor IO.
import {readFileSync} from 'node:fs';
import {fileURLToPath} from 'node:url';
import {isDeepStrictEqual as equal} from 'node:util';
import {openStorm} from './storm.mjs';
import {bindScout,fieldChoices} from './cove_scout.mjs';
import {playCove} from './storm_cove_policy.mjs';

const {rules}=JSON.parse(readFileSync(new URL('storm_cove.json',import.meta.url)));
const REF='project:2D-cove-day-v1', DD='Dimension Door';
const DD_IO_SHA='4f5dc87ee487a9c2efb461bfe392cb5a7f4a47757edd8a87ab58d3821728dcf7';
const check=(ok,msg)=>{if(!ok)throw Error(msg);};
const ref=k=>rules[k].ref;
const crew=['bucket-1','bucket-2'];
const TEST=['tests/adventure_storm_cove.mjs','tests/test_adventure_storm_cove.py'];
const spots={B1:[5,0,0],B2:[10,0,0],'B5-lock':[20,0,0],B4:[10,10,0],
  B7:[30,0,0],B8:[35,0,0],B9:[40,0,0],B10:[45,0,0],B11:[15,10,0],B12:[45,5,0],
  'house-west':[-15,0,0],'house-east':[-20,0,0]};
const passages=[['cove','B1',10],['B1','B2',15],['B2','B5-lock',10],['B5-lock','B6-entry',10],
  ['B2','B4',10],['B5-lock','B7',15],['B7','B8',10],['B8','B9',10],['B9','B10',10],
  ['B2','B11',25],['B9','B12',10],['B12','B13-entry',20],
  ['sea','house-west',5],['house-west','house-east',5]];
const sideStops={B4:'Two Grick Ancients start combat on noticing entrants in the exposed kitchen door',
  B8:'Darkness and the route around twenty yellow mold patches are unbound on this side branch',
  B9:'Shallow acid pool: 2d10 Acid on entering or starting a turn; continuation not bound',
  B10:'Roper initiates combat on entry; six Piercers and one Cloaker',
  B11:'Deep acid lake and tunnel: acid and submerged travel not bound',
  B12:'Two Violet Fungus Necrohulks ambush entrants'};
const hazardStops=new Set(['B8','B9','B11']);
const covered=new Set(['cove','B1','B2','B5-lock']);
const roster=(prefix,kind,n)=>Array.from({length:n},(_,i)=>({id:`${prefix}-${i+1}`,kind}));
const outer={B1:roster('parrot','Raven',3),B2:[...roster('seaside-pirate','Pirate',6),
  ...roster('pirate-captain','Pirate Captain',2),...roster('crocodile','Giant Crocodile',1)]};
const shells=['house-west','house-east'], debris=['front-timber','middle-timber','rear-timber'];
const shore=['fire-safe','sea',...shells];

// Reviewed project points and distances, not new walls attributed to map 7.2.
function map(coords,paths){
  Object.assign(coords,spots);
  for(let i=paths.length-1;i>=0;i--){
    const [from,to]=paths[i];
    if(from==='cove'&&to==='B6-entry'||from==='B6-entry'&&to==='B13-entry')paths.splice(i,1);
  }
  paths.push(...passages);
}

function extension({entrance,survey,landing,declines,field,sideDoor}){
  function bind(h){
    const {action,operation,observed,clean,clock,at,member,leaseFor,channelFree,objectChannels,physicalChecks,
      physical,held,load,strength,holder,able,known,hidden,pcIds,moveEffect,dice,flames,fireState,
      ownTurn,nightAt,contactLog,missing,halt,refreshInventory,acoustics}=h;
    const source=k=>rules[k]?.ref??h.ref(k);
    const targets=new Map([...shells.map(id=>[id,id]),...debris.map(id=>[id,'fire-safe'])]
      .map(([id,zone])=>[id,{id,zone,delivered:0}]));
    const briefings=new Map(), agreements=new Map();
    let mayorBusy=false,padlockPicked=false,passageOpen=false,watchAt=null,b2Alert=null;
    const received=id=>briefings.has(id);
    const scout=bindScout(h,field,{
      source,survey:id=>briefings.get(id)?.itinerary,
      engaged:which=>which==='B5'?!padlockPicked:h.sideLocked(),
      unlock(which){if(which==='B5')padlockPicked=true;else h.unlockSide();}
    });
    const remaining=t=>flames.isOut(t.id)?0:Math.max(0,1-t.delivered);
    const inaccessible=()=>flames.all().filter(p=>!p.out&&!targets.has(p.id));
    const ready=()=>fireState().fireDone&&inaccessible().length===0&&[...targets.values()].every(t=>remaining(t)===0);
    const canLoad=id=>able(id)&&load(id)+1<=strength(id)*15;
    const canTake=(id,item)=>canLoad(id)&&((item==='B6-gem'&&at(id)==='B6-room')||(item==='B13-gem'&&at(id)==='B13-hoard'));
    const edge=e=>!['B5-lock>B6-entry','B6-entry>B5-lock','B5-lock>B7','B7>B5-lock'].includes(e.id)||passageOpen;
    const walk=(id,e)=>{
      if([e.from,e.to].some(z=>z.startsWith('house-')))return fireState().fireDone;
      if(e.to==='vane'||e.from==='vane'||e.from==='square')return ready();
      if([e.from,e.to].some(z=>z==='cove'||/^B\d/.test(z)))return received(id);
      return true;
    };
    function journey(id,e){
      if(e.from==='lodging')return e.to==='fire-safe';
      if(e.from==='fire-safe')return ready()&&e.to==='square';
      if(e.from==='square')return received(id)&&['cove','rest-stop'].includes(e.to);
      if(e.from==='rest-stop')return received(id)&&['square','cove'].includes(e.to);
      return e.from==='cove'&&e.to==='square'&&received(id);
    }
    function moved(id){
      agreements.delete(id);
      for(const [p,a] of agreements)if(a.to===id)agreements.delete(p);
    }

    // The ledge is visible from the protected approach; its corner blocks
    // sight but not hearing. In B2 the dry lane is screened by a granite bend,
    // surf masks local footsteps, and the alerted group comes around the bend.
    function notice(id,zone){
      if(!pcIds.includes(id))return false;
      if(Object.hasOwn(sideStops,zone)){
        if(hazardStops.has(zone))h.unbound();else halt();
        missing(`${zone}: ${sideStops[zone]}`);
        if(!contactLog.some(r=>r.actorId===id&&r.zone===zone&&r.at===clock()))
          contactLog.push({actorId:id,zone,at:clock(),trigger:sideStops[zone],sourceRef:source(zone),contacts:[]});
        return true;
      }
      if(!outer[zone])return false;
      if(contactLog.some(r=>r.actorId===id&&r.zone===zone&&r.at===clock()))return true;
      const sight=zone==='B1'?entrance==='exposed':b2Alert!==null, stealthDC=hidden.get(id)?.dc??null;
      const contacts=outer[zone].map(g=>{
        const p=rules[g.kind]?.row??h.rule(g.kind), hearing=acoustics==='audible'||zone==='B1';
        const channels=[...(sight?['ordinary-sight']:[]),...(hearing?['hearing']:[])];
        const found=sight||hearing&&(stealthDC===null||p.passive>=stealthDC);
        return {...g,sourceRef:source(g.kind),cover:sight?'none':'total',passive:p.passive,channels,stealthDC,found};
      });
      const seen=contacts.some(g=>g.found),uncertain=!seen&&zone==='B2'&&acoustics==='unbound';
      const trigger=seen?(zone==='B1'?'Parrot squawks; B2 Corsairs alerted':'Corsairs shout for nearby allies and start combat'):null;
      contactLog.push({actorId:id,zone,at:clock(),sourceRef:source(zone),contacts,seen,uncertain,trigger});
      if(seen){
        hidden.delete(id);
        if(zone==='B1')b2Alert??={at:clock(),observedBy:contacts.find(g=>g.found).id,sourceRef:source(zone)};
        else{halt();missing(`B2: ${trigger}; combat continuation not bound`);}
      }
      if(uncertain){h.unbound();missing('B2: no qualified acoustic ruling; detection and further transit not bound');}
      return true;
    }

    const available=(id,zone)=>ready()&&at(id)===zone&&at('mayor')==='square'&&able('mayor')&&able(id);
    const meet=operation('mayor',source('mayor'),{
      testRefs:TEST,
      propose:o=>pcIds.includes(o.actorId)&&available(o.actorId,'square')&&!mayorBusy&&!received(o.actorId)?[{}]:[],
      precheck(o,d){check(this.propose(o).some(x=>equal(x,clean(d))),'no current Mayor audience');
        return {channel:'exclusive',duration:6,payment:null,onInterrupt:true};},
      begin:()=>({ok:true,apply:true}),interrupt:()=>({ok:true,apply:true}),
      resolve(ctx){
        const id=ctx.actorId;
        if(!available(id,'square'))return {ok:true,apply:true};
        const facts=['two blue sapphire eyes stolen','six-mile coastal trail','restore both eyes before nightfall'];
        const itinerary=survey?{from:'cove',to:'B13-entry',offset:[-45,70,0],returnOffset:[45,-70,0],sourceRef:REF}:null;
        return {ok:true,apply:true,payload:{facts,itinerary},effects:[observed(id,'briefing','mayor-request')],
          information:[{sourceRef:source('mayor'),reportedBy:'Mayor Gale Whittenby',facts},...(itinerary?[itinerary]:[])]};
      },
      apply(ctx,result){
        mayorBusy=ctx.phase==='begin';
        if(result.payload){briefings.set(ctx.actorId,{id:ctx.actorId,at:clock(),actionId:ctx.actionId,...result.payload});
          known.set(ctx.actorId,['mayor-request']);}
      }
    });
    const quench=action('quench',source('fire'),o=>{
      const id=o.actorId,item=id+'-pail';
      return fireState().fireDone&&fireState().waterActive&&crew.includes(id)&&channelFree(id,'main')&&
        holder(item)===id&&held.get(id).includes(item)&&physical[item].water===0.5?
        [...targets.values()].filter(t=>t.zone===o.visible.at&&remaining(t)>0).map(t=>({item,target:t.id})):[];
    },ctx=>{
      const {target,item}=ctx.attempt,t=targets.get(target),volume=physical[item].water;
      return {ok:true,apply:true,payload:{target,item,volume},
        effects:[observed(item,'bucket','thrown'),observed(target,'fire',remaining(t)<=volume?'doused':'water-applied')],
        information:[{sourceRef:source('Bucket'),conditionRef:REF,target,volume,remaining:Math.max(0,remaining(t)-volume)}]};
    },(_ctx,{payload:p})=>{targets.get(p.target).delivered+=p.volume;physical[p.item].water=0;refreshInventory();});

    function work(){
      if(!fireState().fireDone||!fireState().waterActive||ready()||clock()>=nightAt)return;
      const policy=v=>{
        const o=v.observation,id=o.actorId,from=o.visible.at,a=v.attempts;
        const next=[...targets.values()].find(t=>remaining(t)>0);
        if(!next)return null;
        const full=physical[id+'-pail'].water>0,dest=full?next.zone:'sea';
        if(from===dest)return full?a.find(d=>d.adapterId==='quench'&&d.target===next.id):a.find(d=>d.adapterId==='bucket'&&d.method==='fill');
        const to=shore[shore.indexOf(from)+Math.sign(shore.indexOf(dest)-shore.indexOf(from))];
        return a.find(d=>d.adapterId==='move'&&d.to===to);
      };
      // At most a fill and a delivery turn per outstanding half-ft³ load.
      const loads=[...targets.values()].reduce((n,t)=>n+remaining(t)*2,0);
      for(let round=0;round<2*loads&&[...targets.values()].some(t=>remaining(t)>0);round++){
        const next=Math.max(clock()+6,(watchAt??clock())+6);if(next>=nightAt)break;
        for(const id of crew)ownTurn(id,next,policy);
        watchAt=next;
      }
    }

    const pickPassage=action('pick-passage',source('B5'),o=>o.visible.at==='B5-lock'&&received(o.actorId)&&
      channelFree(o.actorId,'main')&&!padlockPicked&&held.get(o.actorId)?.includes('rogue-tools')?[{}]:[],ctx=>{
      const g=h.toolSkills(ctx.actorId);
      const roll=physicalChecks(ctx.actorId,'Tools',20,g.toolsProficient&&g.sleightProficient);
      return {ok:true,apply:true,payload:{passed:roll.passed},information:[{sourceRef:source('B5'),roll}]};
    },(_ctx,{payload})=>{if(payload.passed)padlockPicked=true;});
    const openPassage=action('open-passage',source('B5'),o=>o.visible.at==='B5-lock'&&received(o.actorId)&&padlockPicked&&!passageOpen?
      objectChannels(o).map(channel=>({channel})):[],()=>({ok:true,apply:true}),()=>{passageOpen=true;});
    const doorZone=z=>z==='cove'||z==='B13-entry';
    const pair=operation('offer-passage',ref(DD),{
      testRefs:TEST,
      propose:o=>!leaseFor(o.actorId)&&received(o.actorId)&&doorZone(o.visible.at)&&able(o.actorId)&&o.actorId!==declines?
        ['wizard','warlock'].filter(to=>o.actorId!==to&&received(to)&&at(to)===o.visible.at&&able(to)&&
          agreements.get(o.actorId)?.to!==to).map(to=>({to})):[],
      precheck(o,d){check(this.propose(o).some(x=>equal(x,clean(d))),'no current companion agreement');return {channel:'exclusive',duration:6,payment:null};},
      resolve(ctx){return {ok:true,apply:true,payload:{to:ctx.attempt.to,zone:at(ctx.actorId)}};},
      apply(ctx,{payload:p}){if(at(p.to)===p.zone&&able(p.to))agreements.set(ctx.actorId,p);}
    });
    function doorOptions(o){
      const id=o.actorId,here=o.visible.at,itinerary=briefings.get(id)?.itinerary,m=member(id);
      if(!doorZone(here)||!itinerary||!channelFree(id,'main')||load(id)>strength(id)*15)return [];
      const to=here==='cove'?itinerary.to:itinerary.from;
      const companions=[null,...pcIds.filter(p=>{
        const agreement=agreements.get(p);
        return p!==id&&agreement?.to===id&&agreement.zone===here&&at(p)===here&&able(p)&&load(p)<=strength(p)*15;
      })];
      return m.sourceInventory.filter(g=>g.resource===DD&&g.families.includes('slot')&&g.printRef?.sha256===DD_IO_SHA&&
        `${g.printRef.path}#${g.printRef.pointer}`===ref(DD))
        .flatMap(g=>m.io.enumerate({actorId:id,claim:{spell:DD,grantId:g.grantId,route:'slot'}},m.io.snapshot()))
        .filter(q=>q.cost.channel==='main'&&q.cost.duration===6)
        .flatMap(({cost:{grantId,rank,route}})=>companions.map(companion=>({grantId,rank,route,to,companion})));
    }
    const door=operation('cast:'+DD,ref(DD),{
      testRefs:TEST,propose:doorOptions,
      precheck(o,d){check(doorOptions(o).some(x=>equal(x,clean(d))),'no current paid Dimension Door');
        const {grantId,rank,route}=d;
        return {channel:'main',duration:0,occupancy:0,turn:leaseFor(o.actorId).token,payment:{timing:'start',claim:{spell:DD,grantId,rank,route}}};},
      resolve(ctx){
        check(ctx.paid,'unpaid Dimension Door');
        const id=ctx.actorId,{to,companion}=ctx.attempt,from=at(id),ids=[id];
        const agreement=agreements.get(companion);
        // Marked pairs of spots share a node, within 5 ft and with a clear
        // path. No other companion or separately targeted object gets a seat.
        if(companion&&agreement?.to===id&&agreement.zone===from&&at(companion)===from&&able(companion))ids.push(companion);
        const route=briefings.get(id).itinerary,offset=from===route.from?route.offset:route.returnOffset;
        const feet=Math.hypot(...offset);
        check(feet<=rules[DD].row.range.distance.amount,'invalid surveyed offset');
        const occupied=to==='B13-entry'&&(landing==='rockfall'||pcIds.some(p=>at(p)===to));
        const faces=occupied?Array.from({length:4},()=>dice.die(6)):[];
        return {ok:true,apply:true,payload:{ids,to,occupied,faces},effects:occupied?[]:[{...moveEffect(ids,from,to),mode:'teleport'}],
          information:[{sourceRef:ref(DD),offset,feet,ids,from,to,outcome:occupied?'blocked':'arrival',faces}]};
      },
      apply(ctx,{payload:{ids,to,occupied,faces}}){
        hidden.delete(ctx.actorId); // The spell's verbal component ends Hide.
        for(const id of ids)moved(id);
        if(occupied){
          const amount=faces.reduce((n,v)=>n+v,0);
          for(const id of ids){
            const a=member(id).actor;a.hit(amount,dice);
            if(a.hp===0){h.unbound();missing('Dimension Door Force damage reduced a PC to zero; continuation and death saves not bound');}
          }
        }else for(const id of ids)h.arrivalNotice(id,to);
      }
    });
    return {
      adapters:[meet,quench,pickPassage,openPassage,pair,door,...scout.adapters],study:scout.study,moved,work,ready,edge,walk,journey,notice,canTake,canLoad,
      cover:z=>covered.has(z)&&!(z==='B1'&&entrance==='exposed'||z==='B2'&&b2Alert!==null)?'total':undefined,
      view:id=>({scout:scout.view(id),waterWork:fireState().fireDone&&shore.includes(at(id))?
        [...targets.values()].filter(t=>t.zone===at(id)).map(t=>({id:t.id,remaining:remaining(t)})):[],
      pathReceived:received(id),survey:briefings.get(id)?.itinerary??null}),
      report:()=>structuredClone({scout:scout.report(),ready:ready(),briefings:[...briefings.values()],water:[...targets.values()].map(t=>({...t,remaining:remaining(t)})),
        sideLock:h.sideLocked(),inaccessible:inaccessible().map(t=>t.id),passage:passageOpen?'open':padlockPicked?'unlocked':'locked',b2Alert}),
      gaps:()=>fireState().fireDone&&!ready()?[{part:'vane',sourceRef:source('ashes'),reason:'Remaining houses/tavern fire has not been put out by accessible, completed work'}]:[]
    };
  }
  return {map,bind,book:field.book,sideDoor};
}

export function openStormCove({entrance='ledge',survey=true,landing='clear',declines=null,field={},sideDoor='screened',...opts}={}){
  check(['ledge','exposed'].includes(entrance)&&typeof survey==='boolean'&&['clear','rockfall'].includes(landing)&&
    ['screened','exposed'].includes(sideDoor)&&[null,'wizard','cleric','warlock','rogue'].includes(declines)&&!Object.hasOwn(opts,'extension')&&!Object.hasOwn(opts,'layout'),
    'unsupported Cove day condition');
  return openStorm({...opts,extension:extension({entrance,survey,landing,declines,sideDoor,field:fieldChoices(field)})});
}

export {playCove};
if(process.argv[1]&&fileURLToPath(import.meta.url)===process.argv[1]){
  const s=openStormCove(),r=playCove(s);
  console.log(JSON.stringify({at:r.at,nightAt:r.nightAt,party:s.party.actors.map(m=>s.session.position(m.id)),
    coveDay:r.coveDay,gems:r.gems,parts:r.localScore.parts,gaps:r.coverage.gaps},null,2));
}
