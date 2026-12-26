// One conditional recon route. Only the wizard sees the surveyed destination.
// The printed adventure doesn't certify this sight line or a safe square.
import {isDeepStrictEqual as same} from 'node:util';
import {readFileSync} from 'node:fs';
const sources=JSON.parse(readFileSync(new URL('./eye-rules.json',import.meta.url)));
const eye='Arcane Eye', actor='wizard', scout='rogue', source=sources[eye].ref;
const require=(ok,message)=>{if(!ok)throw Error(message);};

export function bindEye(h,{corridor,landing,passages,isOpen}){
  require(['screened','exposed','blocked','unmeasured'].includes(corridor),'unknown recon conditions');
  const {clock,at,able,holder,member,action,operation,leaseFor,channelFree,clean}=h;
  const entry=member(actor), caster=entry.actor;
  // The scout reports the way to the door actually opened on the outward
  // walk. Beyond it this probe follows ONE dry branch, one junction at a
  // time. It makes no claim that this is the only or likeliest choice.
  const path=['cove','B1','B2','B5-lock','B7','B8','B9','B12','B13-entry'];
  const segments=path.slice(1).map((to,i)=>{
    const found=passages.find(([from,end])=>from===path[i]&&end===to);
    require(found && found[2]>0 && found[2]<=30,'unknown or oversized recon leg');
    return {from:path[i],to,feet:found[2]};
  });
  let direction=null, sensor=null, picture=null;
  const visited=[];
  function visit(id,zone){
    if(id===scout&&at(id)===zone&&path[visited.length]===zone&&visited.length<4){
      visited.push(zone);
    }
  }
  const log=[];
  const together=()=>[actor,scout].every(id=>able(id)&&at(id)==='cove');
  const allowReport=()=>!direction&&visited.length===4&&together()&&isOpen()&&holder('B6-gem')===scout;
  const report=operation('describe-return-route',sources.B5.ref,{
    propose:o=>o.actorId===scout&&!leaseFor(scout)&&allowReport()?[{recipient:actor}]:[],
    precheck(o,d){
      require(this.propose(o).some(x=>same(x,clean(d))),'no current report');
      return {channel:'exclusive',duration:6,payment:null};
    },
    resolve:()=>allowReport()?{ok:true,apply:true}:{ok:false,reason:'report interrupted'},
    apply(ctx){direction={at:clock(),id:ctx.actionId,from:scout,to:actor,through:'B5-lock',walked:[...visited]};}
  });
  function quotes(o){
    if(o.actorId!==actor||!direction||sensor||at(actor)!=='cove'||!able(actor)||
       !leaseFor(actor)||!channelFree(actor,'main')||caster.con)return [];
    return entry.sourceInventory.filter(g=>g.resource===eye&&g.families?.includes('slot')&&
      g.printRef?.path+'#'+g.printRef?.pointer===source)
      .flatMap(g=>entry.io.enumerate({actorId:actor,claim:{spell:eye,grantId:g.grantId,route:'slot'}},entry.io.snapshot()))
      .filter(q=>q.cost.channel==='main'&&q.cost.duration===6)
      .map(({cost:{grantId,rank,route}})=>({grantId,rank,route}))
      .sort((a,b)=>a.rank-b.rank);
  }
  const cast=operation('cast:'+eye,source,{
    propose:quotes,
    precheck(o,d){
      require(quotes(o).some(x=>same(x,clean(d))),'unavailable sensor');
      const {grantId,rank,route}=d;
      return {channel:'main',duration:0,occupancy:0,turn:leaseFor(actor).token,
        payment:{timing:'start',claim:{spell:eye,grantId,rank,route}}};
    },
    resolve(ctx){
      require(ctx.paid&&direction&&at(actor)==='cove','no paid observation point');
      return {ok:true,apply:true,information:[{place:'cove',range:0,sourceRef:source}]};
    },
    apply(ctx){
      h.hidden.delete(actor);
      caster.con=eye;
      sensor={at:clock(),until:clock()+3600,id:ctx.actionId,index:0,status:'active'};
    }
  });
  const live=()=>sensor?.status==='active'&&clock()<sensor.until&&caster.con===eye&&able(actor);
  function finish(status){
    sensor.status=status;
    if(caster.con===eye)caster.con=null; // voluntary end after this bounded observation
  }
  const advance=action('guide-eye',source,o=>
    o.actorId===actor&&live()&&channelFree(actor,'bonus')?[{channel:'bonus'}]:[],
    ctx=>{
      require(ctx.actorId===actor&&leaseFor(actor)&&live(),'no maintained sensor');
      // No branch or blocker appears in the proposal. Resolve after payment.
      const step=segments[sensor.index];
      const obstructed=(step.from==='B5-lock'&&!isOpen())||(step.to==='B8'&&corridor==='blocked');
      return {ok:true,apply:true,payload:{step,obstructed}};
    },(ctx,{payload:{step,obstructed}})=>{
      const rec={id:ctx.actionId,at:clock(),...step,obstructed};
      log.push(rec);
      if(obstructed){finish('solid-barrier');return;}
      sensor.index++;
      rec.spotting=step.to==='B12'?{
        sense:sources.Blindsight.ref,observer:sources['Violet Fungus Necrohulk'].ref,
        // Conditional placements, not measurements from the printed map.
        radius:60,feet:corridor==='unmeasured'?null:20,totalCover:corridor==='unmeasured'?null:corridor==='screened'
      }:null;
      if(rec.spotting && (rec.spotting.feet===null||
          (rec.spotting.feet<=rec.spotting.radius&&!rec.spotting.totalCover))){
        // Susceptible to Blindsight. Detection is not automatic combat.
        finish(corridor==='exposed'?'in-blindsight':'unknown-cover');
        h.unbound();
        h.missing('B12 sensor visibility and hostile response must be resolved before further progress.');
        return;
      }
      if(step.to!=='B13-entry')return;
      if(landing==='rockfall'){finish('observed-blockage');return;}
      // In this explicit control only, the sheltered arrival square also
      // blocks the dragon's and Darkmantles' Blindsight. The picture supplies
      // a destination, not a measurement or a prediction of future occupancy.
      picture={id:ctx.actionId,at:clock(),from:'cove',to:step.to,basis:'visualized',totalCover:true};
      finish('visualized');
    });
  return {
    visit,adapters:[report,cast,advance],
    itinerary:id=>id===actor&&picture?{from:'cove',to:'B13-entry',sourceRef:source,
      basis:'seen-via-eye',event:picture.id,offset:[-45,70,0],returnOffset:[45,-70,0]}:null,
    view:id=>id===actor?{hasDirections:!!direction,active:!!live(),picture:picture?.id??null}:null,
    report:()=>structuredClone({direction,sensor,picture,log})
  };
}

// No corridor variant, map or referee state enters this policy.
export function scoutByEye(s,{turn,action,find}){
  const own=()=>s.view(actor).observation;
  if(!own().own.state.prepared.includes(eye)||!action(scout,'describe-return-route'))return false;
  for(let i=0;i<10;i++){
    const state=own().visible.coveDay.eye;
    if(state.picture)return true;
    if(!state.hasDirections||i>0&&!state.active)return false;
    if(!turn(actor,v=>find(v,'cast:'+eye)??find(v,'guide-eye')))return false;
  }
  throw Error('unexpected continuation beyond finite route');
}
