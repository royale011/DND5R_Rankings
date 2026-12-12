// 只消费本人能看到的简报、随身物、回话、法术书与休息窗口。
// 返回 null 表示等候；prepare 是休息结算接口，不是另一次休息。
export function nextParleyAction(v){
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
    if(bond&&z.items.some(i=>i.id===bond&&i.holder===null))return {adapterId:'take-bond',item:bond};
    if(!v.rest.paused&&v.rest.lastLongRestFinished===null&&now+28800<=times.dawn)return {adapterId:'long-rest'};
    return null;
  }
  if(!target)return null;
  const trade=target==='trade-authority',request=trade?'trade':'release';
  if(now>=(trade?times['trade-window']:times['hostage-window']))return null;
  if(at==='camp')return walk('market');
  if(!trade&&now<times.second){
    if(at==='market'&&now>=times['trade-window']&&now+3600<=times.second)return {adapterId:'short-rest'};
    return null;
  }
  if(at!==sites[target])return walk('yard');
  if(!answer(target,'terms'))return {adapterId:'ask-terms',target};
  if(z.items.some(i=>i.id===bond&&i.holder===id))return {adapterId:'offer-bond',target};
  for(const r of [request,'ceasefire'])if(!answer(target,r))return {adapterId:'urge',target,request:r,approach:'persuade'};
  return null;
}
