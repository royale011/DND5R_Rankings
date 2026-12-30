// Project geometry and shift orders, not printed sailing routes or dates.
import {check} from './live_actor.mjs';
import {transfer} from './allies_transit.mjs';
export const SET='project:3C-Alaor-fleet';
export const HOUR=3600;
export const B4='B4 private audience', B5='B5 berth';
export const CAPTAIN='Sharlei', CREW=['Landor','Bitterstem',...Array.from({length:18},(_,i)=>`Blade sailor ${i+1}`)];
export const TARGETS=['Crimson Wing','Lightning Bolt'];
export const observed=(subject,field,value)=>({kind:'observed',subject,field,value});
export const passage=value=>observed('allied-transit','passage',value);
const vessel=(ship,value)=>observed(ship,'voyage',value);
export const tr=(ids,from,to,loads=[],capacity=ids.length+loads.length)=>({...transfer(ids,from,to,`${from} > ${to}`),capacity,
  loads:[...ids,...loads].map(id=>({id,units:1}))});
const shipZone=(where,i)=>`${where} ${i+1}`;
const captainId=i=>`Transport master ${i+1}`;
const transportId=i=>`transport${i+1}`;
const focusId=i=>`focus cargo ${i+1}`;
export const orderId=i=>`sealed order ${i+1}`;
const BLADE='Sharpened Blade';
const geometry={outboundFt:3520,escortFt:1760,returnFt:3520,contactFt:150};

export function conditions({open=[114000,236000],close=open.map(t=>t+1800),crewUntil=null}={}){
  check(Array.isArray(open)&&Array.isArray(close)&&open.length===2&&close.length===2&&
    [...open,...close].every(t=>Number.isSafeInteger(t)&&t>1200&&t<10*24*HOUR)&&
    open[0]<close[0]&&close[0]<open[1]&&open[1]<close[1],'invalid individual windows');
  const deadline=Math.max(close[1]+1,open[1]+1801)+36*HOUR;
  crewUntil??=deadline;
  check(Number.isSafeInteger(crewUntil)&&crewUntil>=0,'invalid end of crew commitment');
  return {open:[...open],close:[...close],crewUntil,deadline};
}

export function operations({when,make,at,pos,able,speedMph}){
  const seconds=ft=>Math.ceil(ft*HOUR/(5280*speedMph));
  const launch=seconds(geometry.outboundFt), divert=seconds(geometry.escortFt), back=seconds(geometry.returnFt);
  check(launch===1200&&divert===600&&back===1200,'review the scenario clock after any speed change');
  const zones=[],edges=[],actors=[],entities=[],events=[];
  const orders=TARGETS.map(()=>null), jobs=new Map();
  const crewAt=z=>CREW.every(id=>able(id)&&at(id)===z);
  const edge=(from,to)=>edges.push({id:`${from} > ${to}`,from,to,sourceRef:SET});
  const adapter=make('fleet-watch','blade',{
    observes:['voyage','passage'],
    world({now,attempt:{stage,i}}){
      if(stage==='start'&&now===0)return {ok:true,effects:[passage('closed'),...TARGETS.map((_,j)=>vessel(transportId(j),'inbound'))]};
      const master=captainId(i),ship=transportId(i),cargo=focusId(i),order=orderId(i);
      const inbound=shipZone('Inbound',i), narrows=shipZone('Narrows',i),
        station=shipZone('Blade station',i), anchorage=shipZone('Guarded anchorage',i), escaped=shipZone('Escaped',i);
      const enemy=[master], load=[ship,cargo];
      const crewLeg=(a,b)=>tr(CREW,a,b,entities.filter(e=>CREW.includes(pos(e.id).holder)).map(e=>e.id),25);
      const readiness=()=>crewAt(station)&&jobs.get(i)==='station'&&now<when.crewUntil;
      const result=(effects,next,detail={})=>({ok:true,effects,apply:!!next,payload:{i,next},
        information:[{sourceRef:SET,stage,ship,...detail}]});
      const skip=reason=>result([],null,{reason});
      switch(stage){
        case 'launch': {
          const receipt=orders[i];
          if(now!==when.open[i]-launch||!receipt||receipt.at>=now||pos(order).holder!=='Landor'||!crewAt(B5)||now+launch+divert>=when.crewUntil)
            return skip('no timely received order or committed full crew at berth');
          return result([crewLeg(B5,shipZone('Outbound',i))],'outbound',{receipt:receipt.actionId,crew:CREW,feet:geometry.outboundFt});
        }
        case 'contact': {
          if(now!==when.open[i]||at(master)!==inbound)return skip('transport not approaching its narrows');
          const effects=[tr(enemy,inbound,narrows,load),vessel(ship,'at-narrows')];
          const from=shipZone('Outbound',i);
          if(jobs.get(i)==='outbound'&&crewAt(from)&&now<when.crewUntil)
            return result([...effects,crewLeg(from,station)],'station',{crew:CREW});
          return result(effects,null);
        }
        case 'challenge':
          if(now!==when.open[i]+6||now>=when.close[i]||!readiness()||!able(master)||at(master)!==narrows||
            pos(ship).holder!==master||pos(cargo).holder!==master)return skip('no simultaneous live contact');
          // The project narrows are single-file. The designated marks give a
          // clear hail across 150 ft. The transport master has standing orders
          // to heave to when the fully crewed Blade occupies the exit mark.
          return result([vessel(ship,'heaved-to')],'escort',{helm:'Landor',boardingLead:'Bitterstem',master,separationFt:geometry.contactFt});
        case 'divert':
          if(now!==when.open[i]+divert||now>=when.close[i]||jobs.get(i)!=='escort'||
            !crewAt(station)||!able(master)||at(master)!==narrows||now>=when.crewUntil)return skip('no timely escorted diversion');
          return result([crewLeg(station,anchorage),tr(enemy,narrows,anchorage,load),
            {kind:'custody',entityId:cargo,fromHolder:master,toHolder:'Bitterstem',at:anchorage},vessel(ship,'intercepted')],
          'secured',{master,cargo,receiver:'Bitterstem',feet:geometry.escortFt});
        case 'cutoff':
          if(now!==when.close[i]||at(master)!==narrows)return skip('transport no longer in lane');
          return result([tr(enemy,narrows,escaped,load),vessel(ship,'missed')],null);
        case 'return': {
          if(now!==when.open[i]+divert+back)return skip('not return time');
          const from=[anchorage,station,shipZone('Outbound',i)].find(z=>crewAt(z));
          return from?result([crewLeg(from,B5)],'berthed',{feet:geometry.returnFt}):skip('crew never left or could not reassemble');
        }
        default: throw Error('unreviewed fleet watch event');
      }
    },
    apply(_ctx,{payload:{i,next}}){jobs.set(i,next);}
  });
  const schedule=(at,stage,i)=>events.push({at,stage,i,sourceRef:SET,adapterId:adapter.id});
  schedule(0,'start',0);
  for(const i of TARGETS.keys()){
    const z=where=>{const id=shipZone(where,i);zones.push({id,sourceRef:SET});return id;};
    const inbound=z('Inbound'),narrows=z('Narrows'),escaped=z('Escaped'),anchorage=z('Guarded anchorage'),
      out=z('Outbound'),station=z('Blade station');
    for(const [a,b] of [[inbound,narrows],[narrows,escaped],[narrows,anchorage],[B5,out],[out,station],
      [station,anchorage],[station,B5],[anchorage,B5],[out,B5]])edge(a,b);
    actors.push({id:captainId(i),zone:inbound,profile:'pirateCaptain'});
    entities.push({kind:'item',id:transportId(i),holder:captainId(i)},{kind:'item',id:focusId(i),holder:captainId(i)},
      {kind:'item',id:orderId(i),holder:CAPTAIN});
    schedule(when.open[i]-launch,'launch',i);
    schedule(when.open[i],'contact',i);
    schedule(when.open[i]+6,'challenge',i);
    schedule(when.open[i]+divert,'divert',i);
    schedule(when.close[i],'cutoff',i);
    schedule(when.open[i]+divert+back,'return',i);
  }
  entities.push({kind:'item',id:BLADE,holder:'Landor'});
  return {zones,edges,actors,entities,events,adapter,orders,state:()=>orders.map((receipt,i)=>({ship:TARGETS[i],
    receipt:structuredClone(receipt),crewPhase:jobs.get(i)??null,shipZone:at(captainId(i)),cargo:pos(focusId(i))}))};
}
