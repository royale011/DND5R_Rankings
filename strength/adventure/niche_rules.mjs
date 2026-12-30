// Only the referee knows who heard the climb, who was warned, or which
// posts are still occupied. The player function below receives none of it.
import assert from 'node:assert/strict';
import {face} from './outpost_gate.mjs';
import {cost} from './crag_terms.mjs';

const mouth=[19,11], hearth=[23,13];
const senses={
  Bugbear:{night:60,passive:10,notice:0,stealth:6},
  Goblin:{night:60,passive:9,notice:-1,stealth:6},
  Wolf:{night:0,passive:13,notice:3,stealth:4}
};

// Every open interior cell traversed by the centre line must be on the map.
// Just grazing a vertex is insufficient to look between two blocked cells.
export function sight(floor,from,to){
  const inside=(x,y)=>floor.some(p=>p[0]===x&&p[1]===y);
  assert.ok(inside(...from)&&inside(...to));
  const [dx,dy]=to.map((v,i)=>v-from[i]),n=Math.abs(dx),m=Math.abs(dy);
  let a=0,b=0,[x,y]=from;
  while(a<n||b<m){
    const left=(2*a+1)*m,right=(2*b+1)*n;
    const u=x+Math.sign(dx),v=y+Math.sign(dy);
    if(left===right&&!inside(u,y)&&!inside(x,v))return false;
    if(left<=right){x=u;a++;}
    if(left>=right){y=v;b++;}
    if(!inside(x,y))return false;
  }
  return true;
}

export function decide({members,growl,seen},policy='regular'){
  assert.ok(['regular','press','careful','condition'].includes(policy));
  assert.ok(members.length&&members.every(m=>typeof m.fit==='boolean'&&typeof m.aid==='boolean'));
  const fit=members.filter(m=>m.fit).length;
  const help=members.some(m=>m.aid);
  const strained=fit<3||!help;
  const pressure=growl||seen.some(t=>t.waiting)||seen.length>=Math.max(2,fit);
  if(policy==='press')return false;
  if(policy==='condition')return strained;
  if(policy==='careful')return pressure||strained;
  return pressure&&strained;
}

export function survey({seed,grid,floor,head,perception,stealth,mail,guards,warning,cues,members,mode,policy}){
  assert.ok(['listen','blind','embers','warm','show','silent','direct'].includes(mode));
  assert.ok(Number.isInteger(stealth)&&Number.isInteger(perception));
  const look=['blind','embers','warm'].includes(mode),flash=mode==='show';
  const roll=(...keys)=>face(seed,20,'upper-niche',...keys);
  const rawHide=look?[roll('hide',head,0),...(mail?[roll('hide',head,1)]:[])]:[];
  const hide=look?Math.min(...rawHide)+stealth:null;
  const glow=mode==='warm'?10:mode==='embers'?5:0;
  const check=mode!=='direct'&&!flash;
  // One audible response if the living wolf heard a real fall or scrape.
  // Hearing other creatures is not a count, a position, or a sighting.
  const vocal=check&&mode!=='silent'&&guards.some(g=>g.id==='Ripper')&&
       cues.traces.some(t=>t.id==='Ripper'&&t.heard);
  const listen=check?roll('listen',head):null;
  const growl=vocal&&listen+perception>=15;
  const sightDice=look?[roll('see',head,0),roll('see',head,1)]:[];
  const seen=[],found=[],checks=[];
  for(const g of guards){
    const trait=senses[g.kind];
    assert.ok(trait);
    const distance=cost(grid,mouth,g.at),radius=cost(grid,hearth,g.at);
    const line=sight(floor,mouth,g.at);
    const dim=!!glow&&radius<=glow&&sight(floor,hearth,g.at);
    const watching=cues.aware.includes(g.id);
    const night=trait.night>=distance;
    const edgeLit=glow>0&&cost(grid,mouth,hearth)<=glow;
    const canSee=line&&(night||edgeLit);
    const search=look&&watching&&canSee;
    const penalty=night&&edgeLit?0:-5;
    const dice=search?[roll('search',g.id,0),...(penalty?[roll('search',g.id,1)]:[])]:[];
    const notice=search?Math.max(trait.passive+penalty,Math.min(...dice)+trait.notice):trait.passive+penalty;
    const spotted=line&&flash || look&&canSee&&(hide<15||notice>=hide);
    if(spotted)found.push(g.id);
    // The module's passive 14 is about surprise. It does not identify a
    // concealed opponent. Use the opposed visual Search only in light.
    const mask=warning?roll('ambush',g.id)+trait.stealth:null;
    const detail=line&&dim&&(!warning||Math.min(...sightDice)+perception>=mask);
    if(detail)seen.push({kind:g.kind,at:g.at.slice(),waiting:warning});
    checks.push({id:g.id,kind:g.kind,at:g.at.slice(),line,distance,radius,dim,watching,dice,notice,mask,spotted,detail});
  }
  // An interrupted peek does not give a completed search before initiative.
  const view={members,growl,seen:found.length?[]:seen};
  const withdraw=decide(view,policy);
  const route=found.length?'contact':withdraw?'back':'enter';
  return {mode,policy,head,perception,stealth,mail,warning,cues,rawHide,hide,glow,listen,vocal,sightDice,
    checks,found,view,withdraw,route};
}
