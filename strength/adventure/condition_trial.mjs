import {choose} from './condition_trial_policy.mjs';

const fixture='project:controlled-condition-trial-v1';
const gap='仅测公开的一轮单目标症状、原指定施救席和已接槽／远征卷轴；未穷尽职业能力、其他物品、上游病因及复合战况。';
const levels=['Poisoned','Paralyzed','Charmed','Stunned'];
const disabling=new Set(['Paralyzed','Stunned']);
const remedies=[
  {spell:'Lesser Restoration',ends:['Poisoned','Paralyzed'],hands:'touch',scrollTier:2},
  {spell:'Heal',ends:['Poisoned'],hands:'sight'},
  {spell:'Greater Restoration',ends:['Charmed'],hands:'touch'},
  {spell:'Power Word Heal',ends:levels,hands:'sight',scrollTier:4},
];
const attr=['str','dex','con','int','wis','cha'];
const field=c=>c.toLowerCase();
const conditionRule=(rule,c)=>rule(disabling.has(c)?`condition:${c}`:c);
const scrollRule=(rule,rank)=>rule(`condition:Spell Scroll (Level ${rank})`);
const key=rank=>`condition-scroll-${rank}`;
const uid=row=>`${row.name}|${row.source}`;
const band=level=>level<5?1:level<11?2:level<17?3:4;
const requireThat=(ok,why)=>{if(!ok)throw Error(why);};

// Declared outside the task loop. These are extra kit assets in this project
// arm, not purchases, class grants, scribed items or standard allocations.
export function equipment(rule,{kit,level}) {
  if(!kit)return [];
  return remedies.filter(r=>r.scrollTier===band(level)).map(({spell})=>{
    const print=rule(spell), rank=print.row.level, scroll=scrollRule(rule,rank);
    requireThat(scroll.row.spellScrollLevel===rank,'mismatched condition scroll print');
    return {id:`exp:${key(rank)}`,holder:'Cleric',kind:'spell-scroll',label:`${scroll.row.name}: ${spell}`,
      uid:uid(scroll.row),scrollLevel:rank,spellUid:uid(print.row),sourceRef:scroll.ref,spellRef:print.ref,
      acquisition:fixture};
  });
}

// Check the actual class list, not prepared spells. The only list-qualified
// reader in the original roster here is the XPHB Cleric. Max rank comes from
// published progression, not from the number of UNEXPENDED slots.
export function scrollReader(rule,spell,{cls,level}) {
  const list=rule(`condition:${spell} lists`), cleric=rule('condition:Cleric');
  if(!list.row.some(x=>x.name===cls&&x.source===cleric.row.source&&!x.definedInSource))return {why:'off-class-list'};
  const rows=cleric.row.classTableGroups.find(x=>x.rowsSpellProgression)?.rowsSpellProgression;
  const spellRank=rule(spell).row.level;
  if(cls!==cleric.row.name||!rows?.[level-1])return {why:'unbound-class-progression'};
  const ability=attr.indexOf(cleric.row.spellcastingAbility);
  requireThat(ability>=0,'unbound scroll spellcasting ability');
  const maxRank=rows[level-1].findLastIndex(n=>n>0)+1;
  const scroll=scrollRule(rule,spellRank);
  const dc=Number(scroll.row.entries[1].match(/\{@dc (\d+)\}/)?.[1]);
  requireThat(dc===10+spellRank,'unbound scroll level check');
  return {why:null,ability,dc:spellRank>maxRank?dc:null,listRef:list.ref,classRef:cleric.ref};
}

function impose(w,patient,condition) {
  const a=w.actor(patient), st=w.s(patient), name=field(condition), disabled=disabling.has(condition);
  const source=conditionRule(w.rule,condition).ref;
  const con=a.con||null, readyReaction=a.react, ownerTurn=a.special.ownerTurns??0;
  const savedDisable=a.special.incapacitated;
  const until=w.at()+6;
  st[name]=true;
  if(disabled){
    a.special.incapacitated=true;
    a.con='';
    st.focus=null;
  }
  if(condition==='Paralyzed')st.move=0;
  w.emit('condition-start',{patient,condition,source,fixture,until,active:st[name],able:w.able(patient),
    ...(disabled?{incapacitatedSource:w.rule('condition:Incapacitated').ref}:{})});
  if(disabled&&con)w.emit('end-concentration',{id:patient,spell:con,cause:condition});
  function clear(kind,details){
    requireThat(st[name]===true,'condition already resolved');
    st[name]=false;
    if(disabled){
      if(savedDisable===undefined)delete a.special.incapacitated;
      else a.special.incapacitated=savedDisable;
      // A skipped turn in this scheduler suppresses reactions. Once the
      // disability ends, use the normal turn refresh, not a new reaction.
      if(w.able(patient))a.react=readyReaction||(a.special.ownerTurns??0)>ownerTurn;
    }
    w.emit(kind,{patient,condition,source,active:st[name],able:w.able(patient),...details});
  }
  return {until,active:()=>st[name]===true,clear};
}

function spellOffers(w,id,patient,condition) {
  const a=w.actor(id), st=w.s(id), dist=w.distance(id,patient);
  const own=w.member(id).io.snapshot().state.inventory;
  return remedies.filter(r=>r.ends.includes(condition)).flatMap(({spell,hands,scrollTier})=>{
    const row=w.rule(spell).row, {number,unit}=row.time[0];
    const channel=unit==='bonus'?'bonus':'main';
    requireThat(row.source==='XPHB'&&row.time.length===1&&number===1&&['action','bonus'].includes(unit)
      &&row.duration[0].type==='instant','unbound restoration timing or print');
    const range=w.reach(spell,id), need=Math.max(0,dist-range);
    requireThat((hands==='touch'&&row.range.distance.type==='touch')||
      (hands==='sight'&&row.range.distance.type==='feet'),'unbound restoration target geometry');
    // Open and lit fixture; only ordinary movement and Dash are needed here.
    // Dash is compatible only with these Bonus Action remedies.
    const speed=Math.max(0,a.p.speed-5*a.exhaust);
    const move=Math.max(0,st.move-(st.prone?Math.floor(speed/2):0));
    const dash=need>move&&channel==='bonus'&&st.main&&need<=move+speed;
    const blocked=!(channel==='bonus'?a.bonus:st.main)?'no-action':need>move&&!dash?'out-of-range':null;
    const opts=w.options(id,spell,'slot');
    const quote=opts[0]?.ticket.cost;
    const m=row.components.m;
    const reason=quote?blocked:!ownPrepared(w,id,spell)?'not-prepared':
      !a.slots.slice(row.level-1).some(n=>n>0)?'no-slot':
      m?.consume&&!w.civil.carried(id).some(i=>i.kind==='material'&&i.componentText===m.text&&i.valueCp>=m.cost)
        ?'missing-consumed-material':'no-legal-grant-or-components';
    const base={spell,channel,range,need,dash};
    const out=[{...base,route:'slot',rank:quote?.rank??row.level,grant:quote?.grantId??null,ready:reason===null,why:reason}];
    if(scrollTier){
      const item=w.civil.read(key(row.level)), print=scrollRule(w.rule,row.level);
      const reader=scrollReader(w.rule,spell,a.p);
      const hasItem=item?.holder===id;
      const valid=hasItem&&item.kind==='spell-scroll'&&item.quantity===1&&item.scrollLevel===row.level&&
        item.uid===uid(print.row)&&item.sourceRef===print.ref&&item.spellUid===uid(row)&&item.spellRef===w.rule(spell).ref;
      const why=reader.why??(!hasItem?'no-owned-scroll':!valid?'wrong-scroll-print':
        !item.held&&!own.freeHand?'no-free-hand':blocked);
      out.push({...base,route:'scroll',rank:row.level,item:valid?item.id:null,ready:why===null,why});
    }
    return out;
  });
}

const ownPrepared=(w,id,spell)=>w.actor(id).prepared.has(spell);

function payScroll(w,id,patient,offer) {
  const {spell,rank,channel,range}=offer, a=w.actor(id), st=w.s(id);
  const item=w.civil.read(key(rank)), reader=scrollReader(w.rule,spell,a.p);
  if(!w.acting.includes(id)||!w.able(id)||!a.special.onTurn||a.rageOn||w.distance(id,patient)>range||
    reader.why||item?.id!==offer.item||item.holder!==id||!item.held&&w.civil.free(id)<1)return null;
  const targets=[patient];
  if(channel==='main'){
    if(!w.useMain(id,'Magic: '+spell,{item:item.id,targets}))return null;
  }else{
    if(!a.bonus||!st.main&&offer.dash===false&&!a.special.onTurn)return null;
    a.bonus=false;
    w.emit('bonus-action',{id,name:'Magic: '+spell,item:item.id,targets});
  }
  const cast=reader.dc===null||w.rollCheck(id,null,reader.ability,reader.dc,'spell-scroll:'+spell);
  requireThat(w.civil.update(key(rank),id,o=>{
    o.alive=false;o.holder=null;o.held=false;o.endedAt=w.at();o.endReason=cast?'cast':'failed-level-check';
  }),'condition scroll custody changed during activation');
  w.emit('item-debit',{id,item:item.id,spell,rank,remaining:0,reason:cast?'cast':'failed-level-check',source:item.sourceRef});
  if(cast)w.emit('item-cast',{id,item:item.id,spell,rank,targets,channel,route:'scroll',
    source:item.sourceRef,spellRef:item.spellRef,listRef:reader.listRef,classRef:reader.classRef});
  return cast;
}

export function perform(w,{tier,scenario}) {
  requireThat(scenario==='1.2'&&tier===band(w.level),'wrong condition trial');
  const {subject,acting,ids,mode}=w;
  const id=acting.includes('Cleric')?'Cleric':subject;
  const patient=ids.find(j=>j!==id&&(mode==='independent'||j!==subject));
  const condition=levels[tier-1];
  const result=(observed,attempt,why)=>({observed,attempt,why,gap});
  if(!patient||!w.able(patient)||w.s(patient)[field(condition)]){
    w.emit('condition-no-opportunity',{id,patient,condition,reason:'patient-unavailable-or-already-affected'});
    return result(null,'no-opportunity','原伤员当前不能进入这个独立症状窗口；没有替换人物。');
  }
  if(mode==='independent'&&w.variant==='structural'&&disabling.has(condition)){
    // Initial open lane for the range control only. No relocation of live
    // joint participants, and no adjustment to the baseline poison/charm.
    w.s(patient).x=w.s(id).x+100;
    w.emit('condition-layout',{id,patient,distance:w.distance(id,patient),fixture});
  }
  const effect=impose(w,patient,condition);
  let selected=null, outcome=null;
  w.round({[id]:()=>{
    // The referee discloses this local symptom and its target, not future dice,
    // spells not currently owned, or the hidden selection of later tasks.
    const offers=spellOffers(w,id,patient,condition);
    selected=choose(offers);
    w.emit('condition-choice',{id,patient,condition,distance:w.distance(id,patient),offers,selected,fixture});
    if(!selected)return;
    const {spell,route,range,need,dash,rank}=selected;
    if(dash){
      if(!w.useMain(id,'Dash'))return;
      w.s(id).move+=Math.max(0,w.actor(id).p.speed-5*w.actor(id).exhaust);
    }
    if(need&&!w.walk(id,w.s(patient).x-Math.sign(w.s(patient).x-w.s(id).x)*range))return;
    function apply(paidRank){
      requireThat(effect.active()&&w.at()<effect.until,'attempt to resolve a past condition');
      const a=w.actor(patient);
      if(spell==='Heal')w.heal(patient,70+10*(paidRank-6),spell);
      if(spell==='Power Word Heal'){
        w.heal(patient,a.p.hp-a.hp,spell);
        if(w.s(patient).fearUntil>w.at()){
          w.s(patient).fearUntil=0;
          w.emit('condition-removed',{patient,condition:'Frightened',spell,route});
        }
      }
      effect.clear('condition-removed',{id,spell,route,rank:paidRank,grant:selected.grant??null,
        item:selected.item??null,spellRef:w.rule(spell).ref});
    }
    if(route==='slot')outcome=w.cast(id,spell,{target:patient,range:w.distance(id,patient),
      valid:!w.actor(patient).dead&&effect.active(),rank,apply})||null;
    else {
      outcome=payScroll(w,id,patient,selected);
      if(outcome)apply(rank);
    }
  }});
  const relieved=!effect.active();
  if(!relieved){
    if(!selected)w.emit('condition-no-route',{id,patient,condition,reason:w.able(id)?'no-payable-remedy':'caregiver-unavailable'});
    requireThat(w.at()===effect.until,'unexpected condition fixture clock');
    effect.clear('condition-expired',{fixture});
  }
  if(relieved)return result(true,'performed','原伤员在症状自行消退前已获实际解除，已支付本次资源。');
  if(outcome===false)return result(false,'performed','卷轴环阶检定未过，卷轴已耗尽；原症状后来才自行消退。');
  if(selected)return result(false,'interrupted','本轮未能完成已选施救；原症状后来才自行消退。');
  return result(false,'no-route','原施救席本轮没有可执行的已接办法；原症状自行消退不计治疗。');
}
