// 只消费本人能看到的简报、随身物、回话、法术书与休息窗口。
// 返回 null 表示等候；prepare 是休息结算接口，不是另一次休息。
export function nextParleyAction(v,{bringBonds=true}={}){
  const {actorId:id,now,briefing:{times,sites,bonds},visible:z,facts}=v;
  if(v.busy||v.rest.active)return null;
  const at=z.zone,walk=to=>({adapterId:'walk',to});
  const answer=(t,p)=>facts.find(f=>f.subject===t&&f.predicate===p);
  if(v.preparation&&id==='Wizard'&&v.book?.includes('Knock')&&!v.ordinaryPrepared.includes('Knock')&&answer('clerk','account')?.value.includes('lock')){
    return {prepare:[...v.ordinaryPrepared.slice(1),'Knock']};
  }
  const target=id==='Bard'?'trade-authority':id==='Sorcerer'?'hostage-authority':null;
  const bond=bonds[target];
  if(now<times.dawn){
    if(id==='Wizard'&&!answer('clerk','account'))return {adapterId:'consult'};
    if(bringBonds&&bond&&z.items.some(i=>i.id===bond&&i.holder===null))return {adapterId:'take-bond',item:bond};
    if(!v.rest.paused&&v.rest.lastLongRestFinished===null&&now+28800<=times.dawn)return {adapterId:'long-rest'};
    return null;
  }
  if(!target)return null;
  const trade=target==='trade-authority',request=trade?'trade':'release';
  if(now>=(trade?times['trade-window']:times['hostage-window']))return null;
  if(at==='camp')return walk('market');
  if(!trade&&now<times.second){
    if(!v.rest.paused&&at==='market'&&now>=times['trade-window']&&now+3600<=times.second)return {adapterId:'short-rest'};
    return null;
  }
  if(at!==sites[target])return walk('yard');
  if(!answer(target,'terms'))return {adapterId:'ask-terms',target};
  if(z.items.some(i=>i.id===bond&&i.holder===id))return {adapterId:'offer-bond',target};
  for(const r of [request,'ceasefire'])if(!answer(target,r))return {adapterId:'urge',target,request:r,approach:'persuade'};
  return null;
}

// A scheduled visit, not a response to an invisible order or its cancellation.
// The visiting seat must discover whether the warden is still on duty.
function checkCaptives(v){
  const {visible:z,briefing:{roster,times},now,actorId:id}=v;
  const walk=(to,person)=>({adapterId:'walk',to,...(person?{person}:{})});
  if(now<times.second+300||now>=times['hostage-window']-6)return null;
  if(z.zone==='camp')return walk('market');
  if(z.zone==='market'||z.zone==='refuge')return walk('yard');
  const companion=roster.find(who=>z.people.includes(who));
  if(z.zone==='cell')return companion&&!z.guardOnDuty?walk('yard',companion):null;
  if(z.zone!=='yard')return null;
  if(z.guardOnDuty){
    const asked=v.facts.some(f=>f.subject==='warden'&&f.predicate==='fetch-medicine');
    if(!asked&&z.people.includes('warden'))
      return {adapterId:'urge',target:'warden',request:'fetch-medicine',approach:'persuade'};
    return asked?{reviewAt:now+6}:null;
  }
  if(companion)return walk('refuge',companion);
  if(z.locked){
    if(id==='Rogue')return {adapterId:'unlock',method:'tools'};
    if(id==='Wizard'&&v.own.state.prepared.includes('Knock')&&v.own.state.slots.slice(1).some(n=>n>0))
      return {adapterId:'unlock',method:'knock'};
    return null;
  }
  if(!z.doorOpen)return {adapterId:'open-door'};
  return walk('cell');
}

export function runParleyPlan(h,times,{visitor=null,bringBonds=true}={}){
  if(typeof bringBonds!=='boolean')throw Error('unknown surety plan');
  if(![null,'Rogue','Wizard'].includes(visitor))throw Error('unknown visitor');
  const calendar=new Set(Object.values(times)),choices=[];
  if(visitor)calendar.add(times.second+300);
  while(h.now()<times.end){
    for(const id of ['Wizard','Bard','Rogue','Sorcerer']){
      const seat=h.seat(id), v=seat.view();
      if(v.busy||v.rest.active)continue;
      let choice;
      if(v.rest.paused){
        const r=v.rest.paused;
        const due=h.now()+Math.max(28800+3600*r.interruptions-r.rested,21600-r.slept);
        // The first envoy must still be at the earlier meeting. Everyone
        // else can finish later if their own journey still fits.
        if(due+120<=(id==='Bard'?times.dawn:times.second))choice={adapterId:'long-rest'};
        else {
          seat.abandonRest();
          choices.push([h.now(),id,{abandoned:true}]);
        }
      }
      choice??=nextParleyAction(seat.view(),{bringBonds});
      if(!choice&&visitor===id)choice=checkCaptives(seat.view());
      if(!choice)continue;
      choices.push([h.now(),id,choice]);
      if(choice.prepare)seat.prepare(choice.prepare);
      else if(choice.reviewAt)calendar.add(choice.reviewAt);
      else calendar.add(seat.start(seat.quote(choice)).due);
    }
    h.advance(Math.min(...[...calendar].filter(t=>t>h.now())),true);
  }
  return choices;
}
