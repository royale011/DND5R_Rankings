import {chooseDispelRank} from './dispel_trial_policy.mjs';

export function perform(w,{tier,scenario,dispelPolicy}){
  const rank=Math.min(9,[1,3,5,7][tier-1]+(scenario==='3.2'?2:0));
  const x=w.s(w.subject).x+20;
  const spell='Dispel Magic', ref=w.rule(spell).ref;
  let active=true, attempts=0, turns=0;
  // Conditional benchmark: the creator's authenticated casting record was
  // already delivered to these actors. This never fires for either blind plan.
  const reports=new Map();
  if(dispelPolicy==='record'){
    for(const id of w.acting){
      w.emit('record-received',{id,source:'fixture:creator-casting-record',rank});
      reports.set(id,rank);
    }
  }
  w.round(Object.fromEntries(w.acting.map(id=>[id,()=>{
    if(!active)return;
    turns++;
    const range=Math.abs(w.s(id).x-x);
    const available=range>w.reach(spell,id)?[]:w.options(id,spell,'slot')
      .filter(q=>q.ticket.cost.channel==='main').map(q=>q.ticket.cost.rank);
    const view={available,spendHigh:dispelPolicy==='commit-high',reportedRank:reports.get(id)??null};
    const selected=chooseDispelRank(view);
    w.emit('dispel-choice',{id,range,view,selected});
    if(selected===null)return;
    w.cast(id,spell,{range,rank:selected,apply(paid){
      if(paid!==selected)throw Error('unexpected dispel rank');
      attempts++;
      const automatic=rank<=Math.max(3,paid);
      const attr={Wizard:3,Cleric:4,Warlock:5}[id];
      if(attr===undefined)throw Error('unverified casting ability');
      active=!(automatic||w.rollCheck(id,'Spellcasting',attr,10+rank,'dispel'));
      w.emit('spell-effect',{id,targetRank:rank,automatic,active,source:ref});
    }});
  }])));
  return {observed:!active,attempt:attempts?'performed':turns?'no-route':'no-opportunity',
    why:'窗口结束时是否实际解除目标法术，行动者先选位，目标环阶仅在已知或结算时使用',gap:null};
}
