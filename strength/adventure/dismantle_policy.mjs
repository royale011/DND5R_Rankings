// The controller receives only the player interface. Reports and traces belong
// to the caller, after the run; no speculative action is rolled back.
import {fileURLToPath} from 'node:url';
import {resolve} from 'node:path';
import {openDismantle} from './dismantle.mjs';

const anchor='Paladin', cave='Cave-of-Shattered-Reflection';
const run=(s,id,adapterId,fields={})=>s.act(id,{adapterId,...fields});
function tryAction(s,id,adapterId,fields={}){
  const attempt={adapterId,...fields};
  let quotes;
  try { quotes=s.quote(id,attempt); } catch { return false; }
  return quotes.length>0 && s.perform(quotes[0]).type==='completion';
}
function cast(s,id,name,rank){
  return s.view(id).knownSpells.filter(g=>g.name===name).some(g=>tryAction(s,id,'cast',{name,rank,grant:g.grant}));
}
// A fallible party convention: hold fire and ring after seeing four landed
// Rod blows. A miss, a hidden hit, and spending a charge are not landed blows.
export function blindTactics(target){
  const hits=target.witnessedRodHits;
  return {ring:hits>=4,strikes:hits<2?2:1};
}
// Development control ONLY: this table announces current HP to observers.
function openHpTactics(target){return {ring:target.hp<=50,strikes:target.hp>105?2:1};}

function play(s,{order,rest,holdBack,maxRounds,tableMode}){
  const tactics=tableMode==='open-hp'?openHpTactics:blindTactics;
  const travel=adapter=>run(s,anchor,adapter);
  const rod=s.ids.find(id=>s.view(id).rod), chime=s.ids.find(id=>Object.hasOwn(s.view(id),'chime'));
  const toucher=s.ids.find(id=>id!==rod&&id!==chime&&id!=='Wizard')??'Wizard';
  if(!s.view(rod).rod.attuned)run(s,rod,'attune');
  for(const id of s.ids)s.start(s.quote(id,{adapterId:'entry'})[0]);
  s.advance(s.now()+6);
  for(const [k,i] of order.entries()){
    travel('approach-'+i);travel('enter-'+i);
    if(i===1){
      travel('walk-to-sun');
      if(!tryAction(s,anchor,'kas-chamber'))return 'bailey-passage-unresolved';
      run(s,'Bard','tell-kas-keoland');
    }else if(i===2){
      run(s,'Bard','address-crowd');
      if(!tryAction(s,anchor,'balcony'))return 'wights-undistracted';
      let reached=false;
      for(let n=0;n<8&&!reached;n++){
        const paid=['Bard','Wizard'].some(id=>cast(s,id,'Hypnotic Pattern',3));
        if(!paid)break;
        reached=tryAction(s,toucher,'touch');
      }
      if(!reached)return 'crown-still-guarded';
    }else{
      let done=false;
      for(let n=0;n<40&&!done;n++){
        travel('watch-arekanz');done=tryAction(s,anchor,'sift-detritus');
      }
      if(!done)return 'donjon-still-intact';
    }
    if(i!==2)run(s,toucher,'touch');
    const slot=()=>['Wizard','Bard'].some(id=>[7,8,9].some(rank=>tryAction(s,id,'dismantle',{payment:'eligible-slot',rank})));
    const charge=()=>tryAction(s,rod,'dismantle',{payment:'rod-charge'});
    if(!(i===2?slot()||charge():charge()||slot()))return 'no-eligible-payment';
    travel('return-'+i);
    if(k===0&&rest)travel('short-rest');
  }
  if(!tryAction(s,anchor,'descend'))return 'pit-passage-unresolved';
  travel('r2-ruby');
  while(s.turn().round<maxRounds&&s.next()!==null){
    const {id}=s.turn();
    if(id!=='Vecna'){
      const v=s.view(id);
      if(v.zone===cave&&!v.own.state.incapacitated&&v.own.state.hp>0&&!v.own.state.dead){
        const {location,Vecna:target}=v.visible;
        if(location==='A2-ruby'&&!(holdBack&&id===chime)&&tryAction(s,id,'door'))continue;
        if(target){
          const {ring,strikes}=tactics(target);
          if(ring&&v.chime>0&&tryAction(s,id,'chime'))return 'chime-cast';
          if(!ring&&id===rod&&tryAction(s,id,'rod-attack',{strikes:id==='Paladin'?strikes:1}))continue;
          // Blind party saves its two highest ranks for emergencies. Earlier
          // dismantlings can consume all sevens: choose among real balances.
          const ranks=tableMode==='open-hp'?[6,5,7,8,9]:[7,6,5,8,9];
          if(!ring&&id==='Wizard'&&(ranks.some(rank=>v.own.state.slots[rank-1]>0&&cast(s,id,'Magic Missile',rank))||cast(s,id,'Fire Bolt',0)))continue;
        }
        if(tryAction(s,id,'pass'))continue;
      }
    }
    s.advance(s.next());
  }
  return holdBack?'holder-behind-crystal':'round-budget';
}
export function expedition({order=[1,2,3],rest=true,holdBack=false,maxRounds=16,tableMode='blind',...options}={}){
  if(!Array.isArray(order)||order.length!==3||new Set(order).size!==3||order.some(i=>![1,2,3].includes(i)))throw Error('order must permute 1,2,3');
  const scene=openDismantle({...options,tableMode});
  const reason=play(scene.player,{order,rest,holdBack,maxRounds,tableMode});
  return {scene,report:scene.finish(reason)};
}

if(process.argv[1]&&resolve(process.argv[1])===fileURLToPath(import.meta.url)){
  const [seed='2',order='1,2,3',rodCharges='2',chimeUses='1',tableMode='blind']=process.argv.slice(2);
  const {report}=expedition({seed:Number(seed),order:order.split(',').map(Number),rodCharges:Number(rodCharges),chimeUses:Number(chimeUses),tableMode});
  console.log(JSON.stringify(report));
}
