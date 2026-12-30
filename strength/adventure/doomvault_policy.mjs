// An illustrative, conditional route. Only offered declarations and each
// actor's current public view enter its choices. The authority owns dice,
// resources, interruptions and the final (always incomplete) assessment.
const party=['wizard','cleric','warlock','rogue'];
const is=(id,fields={})=>d=>d.adapterId===id&&Object.entries(fields).every(([k,v])=>d[k]===v);
export function chooseOne(p,id,predicate){let chosen=null;
  p.turn(id,v=>{if(chosen)return null;chosen=v.attempts.find(predicate)??null;return chosen;});return chosen;
}
export function walkTo(p,id,to){
  for(let n=0;n<8&&p.view(id).visible.at!==to;n++){
    let moved=false;p.turn(id,v=>{
      if(v.visible.at===to){moved=true;return null;}
      return v.attempts.find(is('walk',{to}))??v.attempts.find(is('dash'))??null;
    });if(moved||p.view(id).visible.at===to)return true;
    if(!p.view(id).visible.exits.some(e=>e.to===to))return false;
  }return p.view(id).visible.at===to;
}
export function reachLaboratory(p,{contact=true,copy=true,heal=true}={}){
  chooseOne(p,'wizard',is('interview',{target:'syranna'}));
  chooseOne(p,'wizard',is('take',{item:'rebel-key'}));
  for(const id of party)if(!chooseOne(p,id,is('entry-circle'))||p.view(id).visible.at!=='g33-rim')return false;
  for(const id of party)for(const to of ['area33','area34','area35','white35-rim'])if(!walkTo(p,id,to))return false;
  chooseOne(p,'wizard',is('apply-key',{gate:'white35/32'}));
  for(const id of ['cleric','warlock','rogue','wizard'])if(!chooseOne(p,id,is('cross-white'))||p.view(id).visible.at!=='white32-rim')return false;
  for(const id of party)if(!walkTo(p,id,'area32'))return false;
  if(contact){walkTo(p,'wizard','stone32');chooseOne(p,'wizard',is('contact-stone'));walkTo(p,'wizard','area32');}
  for(const id of party)if(!walkTo(p,id,'area31'))return false;
  chooseOne(p,'wizard',is('interview',{target:'phaia'}));
  if(copy)chooseOne(p,'phaia',is('copy-key',{source:'phaia-key',target:'rebel-key',zone:'Temples of Oppression'}));
  if(heal)chooseOne(p,'cleric',d=>is('cast-healing-word',{target:'kelson',route:'slot'})(d)&&d.rank===1);
  chooseOne(p,'wizard',is('interview',{target:'kelson'}));return true;
}
export function completeLocalMechanisms(p,{contact=true,copy=true,heal=true,deliver=true,secondNode=true,dispel=false,report=true}={}){
  if(!reachLaboratory(p,{contact,copy,heal}))return {stopped:'entry/approach'};
  for(const id of party)if(!walkTo(p,id,'g31-rim'))return {stopped:'laboratory approach'};
  for(let tries=0;tries<4&&!p.view('wizard').facts.some(f=>f.predicate==='black-gate-nature'||f.value?.predicate==='black-gate-nature');tries++)chooseOne(p,'wizard',is('study-gate',{gate:'g31'}));
  if(dispel)chooseOne(p,'cleric',d=>is('cast-dispel-magic',{target:'g31',route:'slot'})(d)&&d.rank===3);
  for(let tries=0;tries<4&&!p.view('wizard').facts.some(f=>f.subject==='g31'&&f.predicate==='disrupted');tries++)
    if(!chooseOne(p,'wizard',is('disrupt',{gate:'g31'})))break;
  if(!chooseOne(p,'wizard',is('open-black',{gate:'g31',to:'g33'})))return {stopped:'no actual return authorization'};
  for(const id of ['cleric','warlock','rogue','wizard'])if(!chooseOne(p,id,is('cross-black'))||p.view(id).visible.at!=='g33-rim')return {stopped:'return crossing'};
  if(secondNode)for(let tries=0;tries<4&&!p.view('wizard').facts.some(f=>f.subject==='g33'&&f.predicate==='disrupted');tries++)
    if(!chooseOne(p,'wizard',is('disrupt',{gate:'g33'})))break;
  if(!deliver)return {stopped:'no handoff requested'};
  if(!chooseOne(p,'wizard',is('return-gatehouse',{key:'rebel-key'})))return {stopped:'no personal return'};
  chooseOne(p,'wizard',is('give',{item:'rebel-key',target:'follow-lead'}));
  if(report)chooseOne(p,'wizard',is('report',{to:'follow-lead'}));
  chooseOne(p,'follow-lead',is('interview',{target:'syranna'}));
  for(const id of ['follow-lead','follow-partner'])if(!chooseOne(p,id,is('entry-circle'))||p.view(id).visible.at!=='g33-rim')return {stopped:'follow-up admission'};
  if(!chooseOne(p,'follow-lead',is('open-black',{gate:'g33',to:'g31'})))return {stopped:'follow-up permission'};
  for(const id of ['follow-partner','follow-lead'])if(!chooseOne(p,id,is('cross-black'))||p.view(id).visible.at!=='g31-rim')return {stopped:'follow-up actual transit'};
  return {stopped:'local conditional route executed'};
}
