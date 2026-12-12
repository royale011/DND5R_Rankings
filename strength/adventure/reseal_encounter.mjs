// One local initiative sequence on the chapter Session. Kas has his printed
// stat block; the PCs keep the original Actor, physical inventory and IO.
export function kasEncounter({rules, ids, clock, dice, member, able, position, damagePC, deathSave, schedule, add,
  ref, reading, accept, refuse, need, note, hearSecret, receiveSecret, weapon, canSee}) {
  const stat=rules.Kas.row, top=stat.hp.average;
  const sneakDice=rules['rogue-table'].row.rows[18][0].toRoll[0].number;
  let hp=top, zone='F3', fight=null, turn=null, parry=true, legendary=3, pleaPending=false, yielded=false;
  const frightened=new Set();
  const local=id=>position(id)===zone;
  const participants=()=>ids.filter(id=>local(id)&&!member(id).actor.dead);
  const kasRef=(name,section)=>`${ref('Kas')}/${section}/${stat[section].findIndex(r=>r.name===name)}`;
  function rollAttack(bonus,ac,mode=0,critAt=20){
    const rolls=[dice.die(20)];if(mode)rolls.push(dice.die(20));
    const die=mode<0?Math.min(...rolls):Math.max(...rolls), total=die+bonus;
    const hit=die!==1&&(die===20||total>=ac);
    return {rolls,die,total,hit,critical:hit&&die>=critAt};
  }
  // The project rooms provide a fighting line and a rear position. Kas can
  // move into reach; adjacent PCs anchor Sneak Attack only while still able.
  const distance=id=>fight?.range.get(id)??(id==='Fighter'||id==='Rogue'?5:25);
  const saw=id=>hp>0&&local(id)&&able(id)&&canSee(id,distance(id));
  const visible=id=>saw(id)?{identity:stat.name,range:distance(id),appearance:yielded?'yielded':hp<=25?'near destruction':hp<=50?'badly wounded':'fighting'}:null;
  const current=id=>turn?.id===id&&turn.at===clock()?turn:null;
  const active=id=>!!fight&&local(id)&&hp>0&&!yielded;
  function enter(id) {
    if(!saw(id)||yielded)return;
    if(!fight){
      const scores=participants().map(id=>({id,score:dice.die(20)+member(id).actor.p.stat[1]}));
      scores.push({id:'Kas',score:dice.die(20)+5+dice.die(10)});
      scores.sort((a,b)=>b.score-a.score);
      fight={scores,range:new Map(),joining:[]};
      note('initiative',{zone,scores:[...scores],sourceRefs:[ref('initiative'),kasRef('Eager Betrayer','trait')]});
      schedule(clock(),'kas-turn',{index:0},ref('combat'));
    }else if(!fight.scores.some(o=>o.id===id)&&!fight.joining.some(o=>o.id===id)){
      const score=dice.die(20)+member(id).actor.p.stat[1];
      fight.joining.push({id,score});note('joined-initiative',{id,score,zone,sourceRef:ref('initiative')});
    }
  }
  function sword(id,riposte=false){
    const target=member(id).actor, check=rollAttack(15,target.p.ac,frightened.has(id)?1:0,19);
    const raw=check.hit?dice.sum((riposte?4:2)*(check.critical?2:1),8)+11:0;
    const sourceRef=kasRef(riposte?'Parrying Riposte':'Vengeful Sword',riposte?'reaction':'action');
    if(raw)damagePC(id,raw,'slashing',sourceRef);
    note(riposte?'riposte':'vengeful-sword',{id,check,raw,sourceRef});
  }
  function npcTurn(){
    const before=hp;hp=Math.min(top,hp+20);
    parry=true;legendary=3;frightened.clear();
    note('regeneration',{before,after:hp,sourceRef:kasRef('Regeneration','trait')});
    const target=participants().filter(able).sort((a,b)=>distance(a)-distance(b))[0];
    if(!target)return;
    if(distance(target)>5){
      const step=Math.min(stat.speed.walk,distance(target)-5);
      for(const id of participants())fight.range.set(id,Math.max(5,distance(id)-step));
      note('Kas-approached',{id:target,feet:step,sourceRef:ref('Kas')});
    }
    const a=member(target).actor, roll=dice.die(20), total=roll+a.p.save[4]-2*a.exhaust;
    if(total<23)frightened.add(target);
    note('menacing-glare',{id:target,roll,total,dc:23,sourceRef:kasRef('Menacing Glare','bonus')});
    for(let n=0;n<3&&able(target);n++)sword(target);
  }
  function endFight(){
    fight=null;turn=null;
    for(const id of participants())if(!able(id)&&!member(id).actor.stable)schedule(clock()+6,'aftermath-save',{id},ref('death-save'));
  }
  add('aftermath-save','death-save',{world:()=>accept(),apply(ctx){
    const {id}=ctx.attempt,a=member(id).actor;
    if(a.hp>0||a.dead||a.stable||active(id))return;
    deathSave(id);
    if(a.hp===0&&!a.dead&&!a.stable)schedule(clock()+6,'aftermath-save',{id},ref('death-save'));
  }});
  add('kas-turn','combat',{world:()=>accept(),apply(ctx){
    if(!fight||hp<=0||yielded)return;
    const {index}=ctx.attempt;
    if(index===0&&fight.joining.length){
      fight.scores.push(...fight.joining);fight.scores.sort((a,b)=>b.score-a.score);fight.joining=[];
    }
    if(participants().every(id=>!able(id)&&member(id).actor.stable)){
      endFight();note('Kas-held-the-field',{zone});return;
    }
    const {id}=fight.scores[index];
    turn=Object.freeze({id,at:clock()});
    if(id==='Kas')npcTurn();
    else if(local(id)){
      const a=member(id).actor;a.round();
      if(a.hp===0&&!a.dead&&!a.stable)deathSave(id);
      schedule(clock()+1,'kas-legendary',{after:id},ref('Kas'));
    }
    const next=(index+1)%fight.scores.length;
    schedule(clock()+(next?1:7-fight.scores.length),'kas-turn',{index:next},ref('combat'));
  }});
  add('kas-legendary','Kas',{world:()=>accept(),apply(ctx){
    if(!fight||yielded||hp<=0||legendary<2)return;
    const id=ctx.attempt.after;
    if(local(id)&&able(id)&&distance(id)<=5){legendary-=2;sword(id);}
  }});
  function wound(id,amount,type,detail){
    const before=hp;hp=Math.max(0,hp-amount);
    note('Kas-damage',{id,before,after:hp,type,amount,...detail});
    if(hp>0&&hp<=50)schedule(clock(),'Kas-threshold',{},ref('fight'));
    // The text gives no numeric definition for 'verge of killing'. In this
    // adjudication, a living Kas ending up at <=25 HP starts a timed plea.
    if(hp>0&&hp<=25&&!pleaPending&&!yielded){
      pleaPending=true;schedule(clock()+1,'Kas-pleads',{},ref('secret'));
    }
    if(hp===0){endFight();note('Kas-destroyed-here',{zone,sourceRef:ref('Kas')});}
  }
  add('Kas-threshold','fight',{observes:['condition'],world:()=>({ok:true,effects:hp>0&&hp<=50?[reading('Kas','condition','banishable')]:[]})});
  add('Kas-pleads','secret',{observes:['knowledge'],world(){
    const audience=hp>0?ids.filter(id=>hearSecret(id,zone,distance(id))):[];
    return accept({audience,speaks:hp>0},audience.length?[reading('party','knowledge','ritual-location')]:[]);
  },apply(ctx,{payload:{audience,speaks}}){
    pleaPending=false;if(!speaks)return;
    yielded=true;endFight();receiveSecret(ctx,audience);
  }});

  const holdsRapier=id=>{const w=weapon(id);return w?.held&&w.holder===id;};
  add('strike-Kas','rapier',{precheck(o,d){
    const id=o.actorId;need(holdsRapier(id)&&saw(id)&&!yielded&&current(id)&&distance(id)<=5,'no held weapon and target in reach on this turn');
    const maximum=id==='Fighter'?3:1;
    need(Object.keys(d).every(k=>['adapterId','count'].includes(k))&&Number.isInteger(d.count)&&d.count>=1&&d.count<=maximum,'choose up to the source Attack action count');
    return {duration:0,occupancy:1,channel:'main',payment:null};
  },resolve(ctx){return saw(ctx.actorId)&&current(ctx.actorId)&&holdsRapier(ctx.actorId)?accept():refuse('target or weapon unavailable');},
  apply(ctx){
    const id=ctx.actorId,a=member(id).actor,magic=weapon(id).uid==='+3 Rapier|XDMG',
      bonus=magic?Number(rules['magic-weapon'].row.inherits.bonusWeapon):0;
    const [n,faces]=rules.rapier.row.dmg1.split('d').map(Number);
    for(let i=0;i<ctx.attempt.count&&hp>0&&able(id);i++){
      const fear=frightened.has(id), roll=rollAttack(a.p.stat[1]+a.p.pb+bonus-2*a.exhaust,stat.ac[0].ac,fear?-1:0);
      const raised=roll.hit&&parry&&!roll.critical&&roll.total<stat.ac[0].ac+3;
      if(raised){parry=false;sword(id,true);}
      const ally=participants().some(other=>other!==id&&able(other)&&distance(other)<=5);
      const sneak=id==='Rogue'&&!fear&&ally&&roll.hit&&!raised?sneakDice:0;
      const k=roll.critical?2:1;
      const raw=roll.hit&&!raised?dice.sum(k*n,faces)+a.p.stat[1]+bonus+(sneak?dice.sum(k*sneak,6):0):0;
      wound(id,magic?raw:0,'piercing',{roll,sneak,raw,raised,magic,sourceRefs:[ref('attack'),ref('rapier'),
        ref(magic?'magic-weapon':'Kas'),ref(id==='Rogue'?'sneak-attack':'extra-attacks')]});
    }
  }});

  // Reuse canonical granted preparations and payment tickets. Duration 0 means
  // the action resolves during the actor's serialized turn (one six-second round).
  function spellPlan(o,spell,rank,route='slot'){
    const m=member(o.actorId);need(Number.isInteger(rank)&&rank>=1&&rank<=9,'provide an actual spell rank');
    need(!m.actor.slotTurn||route!=='slot','one spell-slot spell per turn');
    for(const g of m.access().grants.filter(g=>g.resource===spell&&g.acquisition!=='eligible'))try{
      return {...m.io.plan(o,{spell,rank,route,grantId:g.id}),duration:0,occupancy:1};
    }catch(e){if(e.message!=='no current casting path')throw e;}
    need(false,'no current casting path');
  }
  const markSlot=ctx=>{if(ctx.plan.payment.claim.route==='slot')member(ctx.actorId).actor.slotTurn=true;};
  add('cast-missile','magic-missile',{precheck(o,d){
    need(o.actorId==='Wizard'&&saw('Wizard')&&active('Wizard')&&current('Wizard'),'no visible Kas in range on this turn');
    need(Object.keys(d).every(k=>['adapterId','rank','route'].includes(k))&&[undefined,'slot','mastery'].includes(d.route),'unbound Magic Missile declaration');
    return spellPlan(o,'Magic Missile',d.rank,d.route);
  },resolve:ctx=>ctx.paid&&saw(ctx.actorId)?accept():refuse('lost spell target or payment'),apply(ctx){
    const darts=2+ctx.plan.payment.claim.rank, dart=dice.die(4)+1;
    wound(ctx.actorId,dart*darts,'force',{darts,dart,sourceRef:ref('magic-missile')});markSlot(ctx);
  }});
  const visiblePatient=(id,to)=>ids.includes(to)&&local(to)&&!member(to).actor.dead&&canSee(id,Math.max(distance(id),distance(to)));
  for(const [key,spell] of [['heal','Heal'],['mass-heal','Mass Heal']])add('cast-'+key,key,{precheck(o,d){
    const id=o.actorId;
    need(id==='Cleric'&&active(id)&&current(id),'no current healing turn');
    if(key==='heal')need(Object.keys(d).every(k=>['adapterId','target','rank'].includes(k))&&
      d.rank>=6&&visiblePatient(id,d.target),'Heal requires an actual visible living target');
    else{
      need(Object.keys(d).every(k=>['adapterId','shares'].includes(k))&&d.shares&&typeof d.shares==='object','declare the actual recipients and shares');
      const shares=Object.entries(d.shares);
      need(shares.length&&shares.every(([to,n])=>visiblePatient(id,to)&&Number.isSafeInteger(n)&&n>0)&&
        shares.reduce((n,[,v])=>n+v,0)<=700,'invalid Mass Heal recipients or shares');
    }
    return spellPlan(o,spell,key==='heal'?d.rank:9);
  },resolve(ctx){
    const shares=key==='heal'?[[ctx.attempt.target,70+10*(ctx.plan.payment.claim.rank-6)]]:Object.entries(ctx.attempt.shares);
    return ctx.paid&&shares.every(([to])=>visiblePatient(ctx.actorId,to))?accept(shares):refuse('healing target or payment changed');
  },apply(ctx,{payload}){
    for(const [to,amount] of payload){
      const a=member(to).actor, before=a.hp;
      a.hp=Math.min(a.p.hp,a.hp+amount);
      if(a.hp>0){a.stable=false;a.failures=0;a.successes=0;}
      note('healed',{id:ctx.actorId,to,before,after:a.hp,amount,sourceRef:ref(key)});
    }
    markSlot(ctx);
  }});
  return {enter,saw,active,current,zone:()=>zone,frightened:id=>frightened.has(id)&&saw(id),
    relocate(to){if(fight||yielded||hp<=0)return false;zone=to;return true;},
    state:()=>({hp,zone,yielded,active:!!fight,turn:turn?.at===clock()?turn.id:null}),
    view:id=>({target:visible(id),ownTurn:!!current(id),engaged:active(id),frightened:frightened.has(id),
      allies:active(id)?participants().filter(to=>visiblePatient(id,to)).map(to=>{
        const a=member(to).actor;return {id:to,appearance:a.hp===0?'down':a.hp<=a.p.hp/2?'bloodied':'standing'};
      }):[]})};
}
