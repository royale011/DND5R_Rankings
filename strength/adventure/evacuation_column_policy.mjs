// Reproducible example, not a search over all lawful actors/spells. Decisions
// use local views/handles. The driver only polls the common Session clock.
import {pathToFileURL} from 'node:url';
import {openColumn} from './evacuation_column.mjs';

const entry={rogue:0,cleric:1}, exit={wizard:0,warlock:1};
export function chooseColumn(view,handles,{terms='promise-dragon',screen=true}={}){
  const track=entry[view.actorId]??exit[view.actorId];
  const pick=(kind,i=track,test=()=>true)=>handles.find(h=>h.kind===kind&&(h.track??i)===i&&test(h));
  const heard=(s,p)=>view.facts.findLast(f=>f.subject===s&&f.predicate===p)?.value;
  if(view.visible.zone==='bridge-abutment'){
    if(view.actorId===view.briefing.authorizer){
      if(pick('hail'))return pick('hail');
      if(terms==='bargain'&&pick('bargain'))return pick('bargain');
      if(terms==='promise-dragon'&&heard('Gzemnid','promise')==='refused'&&pick('decline'))return pick('decline');
      const offer=terms==='bargain'?'accept-price':terms;
      if(pick(offer))return pick(offer);
    }
    if(screen&&pick('screen-approach',view.visible.contested[0]))return pick('screen-approach',view.visible.contested[0]);
    if(view.actorId in exit)return pick('deploy-exit');
    return pick('dispatch-vanguard')??pick('dispatch-main')??(view.visible.waitingMain===0?pick('dispatch-rearguard'):null);
  }
  const desk=view.visible.desks?.find(d=>d.track===track);
  if(!desk)return pick('cross-crew')??pick('walk-exit');
  const request=(kind,dest)=>{
    const prior=desk.report;
    const willing=h=>!((prior?.receiver===dest||prior?.receiver===null)&&prior.method===h.method&&
      h.applicants.every(id=>prior.denied.includes(id)));
    // A visible speech refusal due to full capacity is not fixed by gesturing.
    const room=h=>!((prior?.receiver===dest)&&h.applicants.every(id=>prior.denied.includes(id)));
    return pick(kind,track,h=>h.method==='speech'&&willing(h)&&room(h))??pick(kind,track,h=>willing(h)&&room(h));
  };
  return pick('detour-shelf')??request('request-guard-safety','safe-destination')??request('request-entry','reception')??
    request('request-alternate','alternate-reception');
}

// A polling interval is only a decision policy, not a throughput or trip cap.
// Pending world events still execute at their individual authoritative times.
export function driveColumn(episode,{until=16000,poll=18,...policy}={}){
  const {authority:a,control}=episode;
  if(!Number.isSafeInteger(poll)||poll<6||!Number.isSafeInteger(until)||until<a.session.now)throw Error('invalid replay horizon');
  const ids=['rogue','cleric','wizard','warlock'],busy=new Map(),controllers=ids.map(control);
  const end=Math.min(until,a.session.verificationHeader().deadline.at);
  for(let t=a.session.now;t<end;t=Math.min(t+poll,end)){
    a.advance(t);
    let window=false;
    for(let i=0;i<ids.length;i++){
      const id=ids[i];
      if((busy.get(id)??0)>t)continue;
      // Check visible declarations before allocating an exploration turn.
      const {observation,attempts}=a.session.view(id);
      if(!chooseColumn(observation,attempts,policy))continue;
      if(!window){a.window();window=true;}
      const c=controllers[i],h=chooseColumn(c.view(),c.candidates(),policy);
      if(h)busy.set(id,c.execute(h).due);
    }
  }
  a.advance(end);
  return a.inspect();
}

if(process.argv[1]&&pathToFileURL(process.argv[1]).href===import.meta.url){
  const name=process.argv[2]??'full';
  const cases={full:[{},{until:9500}],priced:[{mealPolicy:'none'},{terms:'accept-price',until:9000}],
    partial:[{capacity:5,alternateCapacity:12,blockedLandings:['column-0001'],doorSeconds:1300},{until:1800}],
    pursuit:[{pursuit:{track:0,at:250,until:1100}},{until:11000}]};
  if(!Object.hasOwn(cases,name))throw Error('use full, priced, partial or pursuit');
  const [options,policy]=cases[name],e=openColumn(options),a=e.authority;
  driveColumn(e,policy);a.advance(a.session.verificationHeader().deadline.at);
  const r=a.inspect();
  console.log(JSON.stringify({case:name,byDeadline:r.accepted.delivered.length,viaT5:r.viaT5.length,viaSpells:r.viaSpells.length,
    eaten:r.eaten.length,guards:r.guards.map(g=>[g.group,g.safe]),debt:r.debt,contract:a.contract(),events:a.session.totals().events},null,2));
}
