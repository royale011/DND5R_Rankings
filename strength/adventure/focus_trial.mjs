// Local referee for one subject at one signal post. No roster reconstruction.
import {chooseWatch} from './focus_trial_policy.mjs';

const GAP='仅核原队本人普通槽／戏法、单个目标与已绑定岗务；未穷举其他专注用途、特性、物品或单次挽回。';
const result=(observed,attempt,why)=>({observed,attempt,why,gap:GAP});
const PRESSURE=[1,1,22,22]; // controlled.mjs FOCUS[t-1]*2 - (t<=2 ? 19 : 0)
const LAST_HIT=18; // warning at 0; separate rounds at +6, +12, +18 seconds
const LOOKOUT='focus:opposing-lookout';

function posting(w,option) {
  const watchSignal=option!=='alternate', exposed=watchSignal && w.variant==='reference';
  return {watchSignal, slippery:exposed, sightOnlyLookout:exposed,
    lookoutX:w.s(w.subject).x+60, skill:'Perception'};
}

// This is an effect/target binding, not a class -> spell permission table.
// The observer is a living hostile creature, looking through dust with ordinary
// sight; he has no special senses. The signal, footing and sightlines are public.
function useAtPost(w,id,spell,p) {
  switch(spell){
    case 'Invisibility': return p.sightOnlyLookout && {purpose:'conceal badge', target:id, range:0};
    case 'Hex': return p.sightOnlyLookout && {purpose:'impair observer', target:LOOKOUT,
      range:Math.abs(w.s(id).x-p.lookoutX)};
    case 'Bless': return p.slippery && {purpose:'keep footing', target:id, range:0};
    case 'Guidance': return p.watchSignal && {purpose:'read signal', target:id, range:0};
    default: return undefined; // no reviewed effect/target binding
  }
}

function seconds(row,rank){
  const d=row.duration.length===1 && row.duration[0];
  if(d?.type!=='timed'||!d.concentration)return 0;
  // XPHB /spell/185 entriesHigherLevel: 2 / 3–4 / 5+.
  if(row.name==='Hex'&&rank>=2)return 3600*(rank===2?4:rank<5?8:24);
  return d.duration.amount*({round:6,minute:60,hour:3600,day:86400}[d.duration.type]??0);
}

// Enumerate from *this* member. The print index grants nothing. A grant for a
// class-list entry, the book, a different print or another payment family is
// not a quote. options/commit consult the same native access and material IO.
function survey(w,id,p) {
  const member=w.member(id), prepared=new Set(member.access().prepared), index=w.rule('focus:XPHB-spells');
  const seen=new Set(), offers=[], blocked=[], unbound=[], irrelevant=[];
  for(const g of member.sourceInventory){
    const spell=g.resource, ref=g.printRef;
    if(!ref || ref.sha256!==index.documentSha256 || ref.path+'#/spell'!==index.ref || !/^\/spell\/\d+$/.test(ref.pointer))continue;
    const row=index.row[Number(ref.pointer.slice(7))];
    if(!row || row.name!==spell || row.source!=='XPHB' || !row.duration.some(d=>d.concentration))continue;
    const route=row.level===0?'cantrip':'slot';
    if(!g.families?.includes(route) || route==='slot'&&!prepared.has(spell) || seen.has(spell))continue;
    seen.add(spell);
    const quotes=w.options(id,spell,route);
    if(!quotes.length){blocked.push(spell);continue;}
    const method=useAtPost(w,id,spell,p);
    if(method===undefined){unbound.push(spell);continue;}
    // Do not cast through an ally's invisibility or duplicate a maintained
    // buff. The only accepted target for the three personal methods is self.
    if(!method || w.focusBuff(id,'Invisibility') || w.focusBuff(method.target,spell)){
      irrelevant.push(spell);continue;
    }
    const print=w.rule(spell);
    if(print.ref!==ref.path+'#'+ref.pointer || print.documentSha256!==ref.sha256)throw Error('focus effect print mismatch');
    const time=row.time.length===1 && row.time[0];
    if(time.number!==1 || time.condition || !['action','bonus'].includes(time.unit) || row.range.type!=='point' ||
        !(method.range<=w.reach(spell,id))){irrelevant.push(spell);continue;}
    const channel=time.unit==='action'?'main':'bonus';
    const q=quotes.map(x=>x.ticket.cost).find(c=>c.duration===6 && c.channel===channel &&
      (channel==='main'?w.s(id).main:w.actor(id).bonus) && seconds(row,c.rank)>LAST_HIT);
    if(!q){blocked.push(spell);continue;}
    offers.push({spell,rank:q.rank,route,channel,...method,seconds:seconds(row,q.rank),
      source:print.ref,grant:q.grantId});
  }
  return {offers,blocked,unbound,irrelevant};
}

function takeWatch(w,id,p){
  let pool={offers:[],blocked:[],unbound:[],irrelevant:[]};
  if(!w.actor(id).con)pool=survey(w,id,p);
  const plan=chooseWatch({concentrating:w.actor(id).con,offers:pool.offers});
  w.emit('watch-choice',{id,posting:p,plan,...pool});
  if(plan.kind==='maintain')return {plan,pool};
  if(plan.kind==='guard'){
    w.useMain(id,'guard signal post');return {plan,pool};
  }
  const {spell,rank,target}=plan, method=useAtPost(w,id,spell,p);
  const paid=method && method.target===target && w.cast(id,spell,{target,rank,range:method.range,preserve:true,
    apply(actual){
      if(actual!==rank)throw Error('focus rank changed during own action');
      // Native IO owns the debit. The printed duration owns the effect (not
      // the legacy spell projection). One caster, one instance in w.s(id).
      w.actor(id).con=spell;
      w.fillFocus(id,spell,[target],plan.seconds,spell==='Guidance'?p.skill:spell==='Hex'?'Wisdom':undefined);
      w.emit('watch-effect',{id,spell,target,until:w.s(id).focus.until,skill:w.s(id).focus.skill,source:plan.source});
    }});
  return {plan,pool,paid};
}

// Last beat of the public duty. None of these rolls is a Con save. Invisible
// is not silent/Hidden: only the lookout's *visual identification* is denied.
function readPost(w,id,p,dc){
  if(p.watchSignal && w.useMain(id,'Search: read covered signal')){
    const read=w.rollCheck(id,p.skill,4,dc,'watch: lantern in dust');
    w.emit('watch-signal',{id,read});
  }
  if(p.sightOnlyLookout){
    const invisible=w.focusBuff(id,'Invisibility');
    const edge=w.focusBuff(LOOKOUT,'Hex','Wisdom');
    const faces=invisible?[]:[w.dice.die(20)];
    if(faces.length&&edge)faces.push(w.dice.die(20));
    const identified=faces.length>0 && Math.min(...faces)+2>=12;
    w.emit('watch-lookout',{target:id,faces,mod:2,dc:12,visualOnly:true,invisible,hex:edge,alarm:identified});
  }
  if(p.slippery){
    const stood=w.save(id,1,dc,'watch: slick signal platform');
    if(!stood)w.s(id).prone=true;
    w.emit('watch-footing',{id,stood,prone:w.s(id).prone});
  }
}

export function perform(w,{tier,option}){
  const id=w.subject, p=posting(w,option), a=w.actor(id);
  const dc=[12,15,17,19][tier-1], amount=PRESSURE[tier-1];
  const initial=a.con, initialFocus=w.s(id).focus;
  let turn, keep;
  w.emit('watch-post',{id,...p});
  w.round({[id]:()=>{
    if(!w.acting.includes(id))return;
    turn=takeWatch(w,id,p);
    keep=w.s(id).focus;
  }});
  if(!turn)return result(null,'interrupted','本人在值守窗口未能行动，未借用同伴的动作或法术。');
  const {plan,pool,paid}=turn;
  if(plan.kind==='cast'&&!paid)return result(null,'no-route','本回合未能支付，未启动专注。');
  if(plan.kind==='maintain'&&(!initialFocus||keep!==initialFocus||keep.name!==initial))
    return result(null,'unimplemented','保留原专注；其效果实例或时限未绑定，不补作受伤检定。');
  if(plan.kind==='guard')keep=null; // never test a stale w.s(id).focus left after a previous wound
  const live=()=>keep && w.s(id).focus===keep && a.con===keep.name && w.at()<keep.until && w.able(id);
  let checks=0,held=false;
  for(let beat=1;beat<=3;beat++)w.round(beat===3?{[id]:()=>readPost(w,id,p,dc)}:{},()=>{
    if(!live())return;
    const cause='focus pressure '+beat, start=w.log.length;
    w.hit(id,amount,cause);
    // Ward, incapacitation, or a damage barrier must not manufacture a save.
    const saves=w.log.slice(start).filter(e=>e.kind==='save'&&e.id===id&&e.cause===cause&&e.attr===2);
    if(saves.length>1)throw Error('duplicate focus save for one injury');
    checks+=saves.length;
    held=beat===3 && !!live();
    w.emit('watch-pressure',{id,beat,amount,checks:saves.length,maintained:!!live()});
  });
  if(!keep){
    if(!p.watchSignal || pool.irrelevant.length)return result(null,'no-opportunity','本人已实际值守；现场没有适用的已核专注用途，不为检定空施法。');
    if(pool.unbound.length)return result(null,'unimplemented','本人已实际值守；有可支付的专注来源，但在本岗的效果与用途尚未绑定。');
    return result(null,'no-route',pool.blocked.length?'本人已值守；专注施法在此刻缺少可用付款或成分。':'本人已值守；没有取得可用的本席普通专注路线，不能借队友的来源。');
  }
  // Local observer departs. Newly cast concealment is deliberately dropped
  // so the friendly relief can identify the guard. Never dismiss an incoming
  // effect, reset its clock or leave a curse attached to a recycled NPC id.
  if(paid && live() && ['Invisibility','Hex'].includes(keep.name)){
    a.con='';w.s(id).focus=null;w.emit('end-concentration',{id,spell:keep.name,reason:'signal watch handed over'});
  }
  if(!held)return result(false,'interrupted','原专注在第三次受伤结束前中断（受伤、失能或到期）；未重施或补掷。');
  if(checks!==3)return result(null,'no-opportunity','仍维持同一效果，但实际受伤未触发三个不同回合的专注检定。');
  return result(true,'performed','同一次已付专注通过三个不同回合的实际受伤检定；值守结果另记。');
}
