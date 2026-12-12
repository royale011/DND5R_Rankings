// Local R3 combat. Rolls use the same Dice as the party and exploration.
export const acOf = row => row.ac[0].ac ?? row.ac[0];
const matches = (entry,key,type,magical) => typeof entry==='string'?entry===type:
  entry[key]?.includes(type)&&entry.note==='from nonmagical attacks'&&!magical;
export function damageAgainst(row,type,raw,magical){
  if(row.immune?.some(e=>matches(e,'immune',type,magical)))return 0;
  return row.resist?.some(e=>matches(e,'resist',type,magical))?Math.floor(raw/2):raw;
}
export function attack(dice,bonus,ac,disadvantage=false){
  const faces=[dice.die(20)];if(disadvantage)faces.push(dice.die(20));
  const face=Math.min(...faces);
  return {faces,bonus,ac,critical:face===20,hit:face===20||face!==1&&face+bonus>=ac};
}

// 51f doesn't give a numerical reduction. Use Appendix B's HP and defenses,
// with the declared tactics and the ward in 512 (no Vile Teleport).
export function createVecna({row,dice,npcPolicy,legendaryPolicy,pc,ids,note,see,armor,rodAttackBonus,hum,drops}){
  let hp=row.hp.average,x=15,banished=false,incapacitated=false,confronted=false;
  let round=-1,turn='',reacted=false,reactions=0;
  let legendary=Number(row.trait.find(t=>t.name.startsWith('Legendary Resistance')).name.match(/\((\d+)\/Day\)/)[1]);
  const entropic=new Set(), positions=new Map(), witnessed=new Map(ids.map(id=>[id,0]));
  const alive=()=>hp>0&&!banished;
  const read=()=>({hp,maxHp:row.hp.average,ac:acOf(row),dead:hp===0,banished,incapacitated,legendary});
  const io=Object.freeze({snapshot:()=>({version:JSON.stringify([hp,x,banished,incapacitated,legendary]),state:read()})});
  // Witnesses count landed blows, not rolls made elsewhere or remaining HP.
  const observe=(id,tableMode)=>({witnessedRodHits:witnessed.get(id),...(tableMode==='open-hp'&&{hp})});
  // A narrow central room in 5-ft steps. Each entrant has a distinct lane at
  // the ruby; x tracks depth, not a shared square. Vecna is within 5 ft of the
  // floor, and the combatants close horizontally to strike.
  const at=id=>positions.get(id)??0;
  const range=id=>Math.max(5,Math.abs(x-at(id)));
  const ready=id=>see(id)&&range(id)<=pc(id).p.speed+5&&alive();
  const available=()=>alive()&&reactions<3&&!reacted;
  function saves(id,ability){
    const pal=pc('Paladin'), mod=Math.max(1,pal.p.stat[5]);
    const aura=pal.hp>0&&!pal.dead&&!pal.incapacitated&&!pal.special?.incapacitated&&
      (see(id)===see('Paladin'))&&Math.abs(at(id)-at('Paladin'))<=30;
    // Native Paladin profile includes its own aura. Others' profiles don't.
    return pc(id).p.save[ability]+mod*(Number(aura)-Number(id==='Paladin'));
  }
  function reaction(kind,id){reactions++;reacted=true;note(kind,{id,round,turn,reactions});}
  function harm(id,amount,critical=false){
    const a=pc(id), before=a.hp;
    if(before>0)a.hit(amount,dice);
    else if(!a.dead&&amount>0){
      if(a.stable)a.successes=a.failures=0;
      a.stable=false;a.failures+=critical?2:1;
      if(amount>=a.p.hp||a.failures>=3)a.dead=true;
    }
    if(before>0&&!a.hp)drops(id);
    return before-a.hp;
  }
  function beginTurn(id,r){
    if(r!==round){round=r;reactions=0;}
    turn=id;reacted=false;
    if(id==='Vecna'||pc(id).dead)return;
    const a=pc(id);
    a.slotTurn=false;
    if(!a.hp&&!a.stable){
      const face=dice.die(20);
      if(face===20){a.hp=1;a.successes=a.failures=0;}
      else if(face>=10){if(++a.successes===3){a.stable=true;a.successes=a.failures=0;}}
      else {a.failures+=face===1?2:1;if(a.failures>=3)a.dead=true;}
      note('death-save',{id,face,hp:a.hp,dead:a.dead,stable:a.stable});
    }
    if(!a.dead&&hum(id)){
      const result=dice.die(20)+saves(id,4), raw=result<20?dice.die(10):0;
      harm(id,raw);note('amplified-hum',{id,result,dc:20,raw});
    }
    if(entropic.has(id)&&!a.dead){
      const raw=dice.sum(2,8);harm(id,raw);
      const result=dice.die(20)+saves(id,2);
      if(result>=20)entropic.delete(id);
      note('afterthought-ongoing',{id,raw,result,dc:20});
    }
  }
  function counterspell(id,rank){
    confronted=true;
    if(!see(id)||!available())return false;
    reaction('dread-counterspell',id);
    const result=rank<=4?null:dice.die(20)+Math.floor((row.int-10)/2), stopped=result===null||result>=10+rank;
    const raw=stopped?dice.sum(3,6):0;
    harm(id,raw);note('counterspell-resolution',{id,rank,result,stopped,raw});return stopped;
  }
  function applyDamage(id,name,parts){
    const before=hp, damage=parts.map(([type,raw,magical])=>({type,raw,magical,applied:damageAgainst(row,type,raw,magical)}));
    hp=Math.max(0,hp-damage.reduce((sum,p)=>sum+p.applied,0));
    note('damage-to-Vecna',{id,name,before,after:hp,damage});
  }
  function rebuke(id){
    if(!available())return;
    reaction('fell-rebuke',id);
    const raw=dice.sum(3,6);harm(id,raw);
    const from=x;
    const candidates=[5,10,15,20,25,30].filter(p=>p!==x&&Math.abs(p-x)<=30&&!ids.some(k=>see(k)&&at(k)===p));
    x=candidates.sort((a,b)=>Math.abs(b-at(id))-Math.abs(a-at(id)))[0]??x;
    note('rebuke-resolution',{id,raw,from,to:x});
  }
  function rodStrike(id,swings){
    confronted=true;
    const a=pc(id);let movement=a.p.speed;
    for(let i=0;i<swings&&alive()&&a.hp>0;i++){
      if(range(id)>5){
        const need=Math.abs(x-at(id))-5;
        if(need>movement)break;
        movement-=need;positions.set(id,at(id)+Math.sign(x-at(id))*need);
        note('combat-step',{id,to:at(id)});
      }
      const test=attack(dice,a.p.pb+a.p.stat[0]+rodAttackBonus,acOf(row));
      note('rod-attack',{id,...test,remainingMovement:movement,range:range(id)});
      if(!test.hit)continue;
      for(const witness of ids)if(see(witness))witnessed.set(witness,witnessed.get(witness)+1);
      const n=test.critical?2:1;
      const parts=[['bludgeoning',dice.sum(n,6)+a.p.stat[0]+rodAttackBonus,true],['psychic',dice.sum(10*n,6),true]];
      if(id==='Paladin')parts.push(['radiant',dice.sum(n,8),true]);
      applyDamage(id,'Rod of Seven Parts',parts);
      rebuke(id);
    }
  }
  function spell(id,name,rank){
    if(counterspell(id,rank))return;
    if(name==='Magic Missile'){
      const darts=2+rank;
      // Roll the darts against this one target and apply them together.
      applyDamage(id,name,[['force',dice.sum(darts,4)+darts,true]]);return;
    }
    const test=attack(dice,pc(id).p.pb+pc(id).p.prime,acOf(row),range(id)<=5);
    note('spell-attack',{id,name,...test,range:range(id)});
    if(test.hit){applyDamage(id,name,[['fire',dice.sum(test.critical?8:4,10),true]]);rebuke(id);}
  }
  function npcTurn(){
    if(!confronted||!alive())return;
    const target=ids.filter(id=>see(id)&&pc(id).hp>0).sort((a,b)=>range(a)-range(b))[0];
    if(!target)return;
    if(npcPolicy==='rotten-fate'){
      const result=dice.die(20)+saves(target,2), raw=dice.sum(8,8)+60;
      const applied=harm(target,result>=22?Math.floor(raw/2):raw);
      note('rotten-fate',{target,raw,applied,result,dc:22});
    }
    if(range(target)>5){
      const from=x;
      if(ids.some(id=>see(id)&&pc(id).hp>0&&range(id)<=5))return;
      x=at(target)+Math.sign(x-at(target))*5;
      note('vecna-move',{from,to:x});
    }
    for(let i=0;i<(npcPolicy==='rotten-fate'?2:1)&&pc(target).hp>0;i++){
      const test=attack(dice,13,armor(target)), n=test.critical?2:1;
      const raw=test.hit?dice.sum(n,4)+5+dice.sum(2*n,8):0;
      harm(target,raw,test.critical);if(test.hit)entropic.add(target);
      note('afterthought',{target,...test,raw});
    }
  }
  // Called only for a completed, paid cast. 51f gives a specific ending for
  // targeting the weakened lich. Otherwise use the actual item spell save.
  function resolveChime(id){
    confronted=true;
    if(hp<=50)return {outcome:'ritual-ended',automaticFailure:true};
    const dc=20, bonus=Number(row.save?.cha??Math.floor((row.cha-10)/2));
    const face=dice.die(20),total=face+bonus;
    const useResistance=total<dc&&legendary>0&&legendaryPolicy==='spend';
    return {id,face,bonus,total,dc,outcome:total>=dc?'saved':useResistance?'legendary-resistance':'temporary-exile'};
  }
  function applyChime(result){
    if(result.outcome==='legendary-resistance')legendary--;
    incapacitated=result.outcome==='temporary-exile';
    banished=incapacitated||result.outcome==='ritual-ended';
    note('chime-resolution',{...result,legendaryRemaining:legendary});
  }
  return {io,read,observe,alive,beginTurn,rodStrike,spell,npcTurn,ready,inRange:(id,feet)=>range(id)<=feet,
    resolveChime,applyChime};
}
