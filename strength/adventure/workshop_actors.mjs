// Referee-owned WDMM entities. No PC resource authority, clock or decision policy here.
const need=(x,m)=>{if(!x)throw Error(m);};
const integer=(x,lo,hi)=>Number.isSafeInteger(x)&&x>=lo&&x<=hi;
const MAGE='Trobriand';
// Round 0 is the conditional cut. ownRound is the round of the mage's most
// recent turn START at expenditure (not the owner of the interrupted turn).
function expenditures(rules,book,slots,history,completed,note,remainingPCs){
  const spentTurns=new Set(),spentReactions=new Set();
  let latest=-1,lastRound=-Infinity,lastEpoch=-Infinity,mainUsed=false;
  for(const row of history){
    const {rank,spell}=row;
    const print=['Counterspell','Fireball','Power Word Kill','Chain Lightning'].find(k=>k.toLowerCase()===spell);
    need(print,'unbound enemy spell timing');
    const {row:rule,ref}=rules[print],reaction=rule.time[0].unit==='reaction';
    need(integer(rank,rule.level,9)&&book[rule.level].includes(`{@spell ${spell}}`)&&slots[rank-1]>0,'invalid conditional enemy slot');
    // The old shorthand identifies a mage action on its own turn. A reaction
    // cannot infer its interrupted turn or refresh boundary from thisRound.
    let {turn}=row;
    if(turn===undefined){
      need(!reaction&&typeof row.thisRound==='boolean','material gap: reaction history requires global turn and mage ownRound');
      const round=row.thisRound?0:-1;turn={round,owner:MAGE,ownRound:round};
    }else need(row.thisRound===undefined||row.thisRound===(turn.round===0),'conflicting enemy history round');
    const {round,owner,ownRound}=turn;
    need(integer(round,-1e6,0)&&[MAGE,'wizard','cleric','warlock','rogue','other'].includes(owner)&&
      (ownRound===round||ownRound===round-1)&&
      (owner!==MAGE||ownRound===round)&&(reaction||owner===MAGE)&&
      !(round===0&&remainingPCs.includes(owner))&&round>=lastRound&&ownRound>=lastEpoch,
      'unbound or out-of-order enemy history turn');
    const key=JSON.stringify([round,owner]);
    need(!spentTurns.has(key)&&(!reaction||!spentReactions.has(ownRound)),'duplicate spell slot on global turn or spent reaction');
    spentTurns.add(key);if(reaction)spentReactions.add(ownRound);
    lastRound=round;lastEpoch=ownRound;latest=Math.max(latest,ownRound);
    if(!reaction&&round===0)mainUsed=true;
    slots[rank-1]--;
    note('GM-prior-expenditure',{spell,rank,spellLevel:rule.level,ref,turn,channel:reaction?'reaction':'main',remaining:slots[rank-1]});
  }
  const ownRound=completed?0:latest;
  return {ownRound,mainUsed,reactionUsed:spentReactions.has(ownRound)};
}
export function createWorkshopActors(rules,clock,{bodyHp=99,control=null,enemyHistory=[],mageTurnCompleted=false,mageInitiative=12,shellInitiative=10}={},remainingPCs=[]){
  const mage=rules.Trobriand.row,iron=rules['Iron Golem'].row,arch=rules.Archmage.row;
  need(integer(bodyHp,0,99)&&mage._copy.name===iron.name&&arch.hp.average===99,'invalid vessel');
  need(typeof mageTurnCompleted==='boolean'&&Number.isSafeInteger(mageInitiative)&&Number.isSafeInteger(shellInitiative),'invalid conditioned initiative');
  need(control===null||['incapacitated','restrained'].includes(control.kind)&&integer(control.until,1,1e8),'unbound control');
  control=structuredClone(control);
  const book=Object.fromEntries(Object.entries(mage.spellcasting[0].spells).map(([rank,r])=>[rank,r.spells]));
  const slots=Array.from({length:9},(_,i)=>mage.spellcasting[0].spells[i+1].slots);
  const shell={hp:iron.hp.average,zone:'13',advanceFeet:0};
  const pillars=['west','east','south'].map(id=>({id:'pillar-'+id,zone:'13',hp:80,ac:17,size:'Huge',threshold:10,immune:['poison','psychic'],until:null}));
  let spirit='shell',sequence=0;
  const events=[];
  const note=(kind,detail)=>events.push({seq:++sequence,at:clock(),kind,...structuredClone(detail)});
  const usage=expenditures(rules,book,slots,enemyHistory,mageTurnCompleted,note,remainingPCs);
  function expel(reason,actionId){
    if(spirit!=='shell')return;
    spirit=bodyHp>0?'body':'nowhere';note('expelled',{reason,actionId,spirit,bodyHp,shellHp:shell.hp,slots,...usage});
  }
  const get=id=>{const p=pillars.find(p=>p.id===id);need(p,'unknown pillar');return p;};
  function suppress(ids,actionId){
    need(ids.length>0&&new Set(ids).size===ids.length&&ids.every(id=>get(id).hp>0),'not an intact pillar');
    for(const id of ids)get(id).until=clock()+60;
    note('suppression',{ids,actionId,until:clock()+60});expel('pillar-suppressed',actionId);
  }
  function strike(id,{total,natural,damage,type},actionId){
    const p=get(id);need(p.hp>0&&Number.isSafeInteger(total)&&integer(natural,1,20)&&integer(damage,0,1e6)&&['slashing','piercing','bludgeoning','psychic','poison'].includes(type),'unbound hit packet');
    const hit=natural===20||natural!==1&&total>=p.ac;
    const loss=hit&&damage>=p.threshold&&!p.immune.includes(type)?Math.min(damage,p.hp):0;
    p.hp-=loss;note('strike',{id,actionId,total,natural,damage,type,hit,loss,hp:p.hp});
    if(!p.hp){p.until=null;expel('pillar-destroyed',actionId);}
  }
  const controlled=()=>control&&control.until>clock()?control:null;
  const status=()=>spirit==='shell'?'possessing':spirit==='nowhere'?'dead-no-vessel':bodyHp===0?'dead-after-return':controlled()?.kind==='incapacitated'?'awake-incapacitated':'awake-action-capable';
  const alive=()=>spirit==='shell'||spirit==='body'&&bodyHp>0;
  const unable=()=>spirit==='body'&&controlled()?.kind==='incapacitated';
  const zone=()=>spirit==='shell'?shell.zone:'11c';
  function counterspell(room,clear,components){
    const cs=rules.Counterspell.row;
    if(!alive()||unable()||usage.reactionUsed||!book[cs.level].includes('{@spell counterspell}')||!slots.slice(cs.level-1).some(n=>n>0))return null;
    if(zone()!==room||!clear||!Object.values(components).some(Boolean))return null;
    // Conditioned clear ray from the slab (5 ft) or nearest shell face (30
    // ft initially; GM displacement is toward the exit, away from the PCs).
    const feet=spirit==='shell'?30+shell.advanceFeet:5;
    return feet<=cs.range.distance.amount?{id:MAGE,kind:'Counterspell',ref:rules.Counterspell.ref,room,feet,form:spirit}:null;
  }
  function enemies(){
    const rows=[];
    if(alive())rows.push({id:MAGE,zone:zone(),initiative:mageInitiative,...usage,turnCompleted:mageTurnCompleted,incapacitated:unable(),canUseCastAction:!usage.mainUsed&&!mageTurnCompleted&&!unable()});
    if(spirit!=='shell'&&shell.hp>0)rows.push({id:'ordinary-shell',zone:shell.zone,initiative:shellInitiative,mainUsed:false,turnCompleted:false,incapacitated:false});
    return rows.sort((a,b)=>b.initiative-a.initiative);
  }
  function state(){return structuredClone({spirit,status:status(),pillars:pillars.map(p=>({...p,state:!p.hp?'destroyed':p.until>clock()?'stopped':'active'})),
    shell:{...shell,ac:iron.ac[0].ac,profile:shell.hp===0?'destroyed':spirit==='shell'?'Trobriand':'Iron Golem',int:spirit==='shell'?mage.int:iron.int,spellOwner:spirit==='shell'?MAGE:null,attacks:iron.action.map(a=>a.name),statsRef:rules['Iron Golem'].ref},
    body:{zone:'11c',hp:bodyHp,maxHp:arch.hp.average,ac:arch.ac[0],profile:spirit==='body'?'Archmage':'vessel',unconscious:bodyHp>0&&spirit==='shell',control:controlled(),precast:[],spellOwner:spirit==='body'?MAGE:null,magicResistance:spirit==='body',resist:spirit==='body'?['damage from spells']:[],
      ...(spirit==='body'&&{statsRef:rules.Archmage.ref,saves:arch.save,skills:arch.skill,abilities:[arch.str,arch.dex,arch.con,arch.int,arch.wis,arch.cha],speed:arch.speed,traits:arch.trait,actions:arch.action})},
    mage:{id:MAGE,initiative:mageInitiative,...usage,turnCompleted:mageTurnCompleted,slots,book,dc:spirit==='shell'?20:spirit==='body'?17:null,attack:spirit==='shell'?12:spirit==='body'?9:null},enemies:enemies(),events});}
  return {state,suppress,strike,counterspell,bodyAppearance:()=>!bodyHp?'destroyed':spirit==='body'?'awake':'motionless',
    gmHarmBody(n){need(integer(n,1,999),'invalid damage fixture');bodyHp=Math.max(0,bodyHp-n);note('GM-body-damage',{n,bodyHp,perceivedBySpirit:spirit==='body'});},
    gmDestroyShell(){shell.hp=0;note('GM-shell-destroyed',{});expel('shell-destroyed','GM');},
    gmForce(feet){need(integer(feet,0,20)&&shell.hp>0,'unbound forced endpoint');shell.advanceFeet=feet;
      const outside=15-feet<0;shell.zone=outside?'corridor':'13';note('GM-forced-endpoint',{feet,span:[5-feet,15-feet],outside});if(outside)expel('whole-shell-outside','GM');}
  };
}
