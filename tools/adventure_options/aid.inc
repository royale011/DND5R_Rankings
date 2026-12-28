
// Additional policies use a visible casualty or a recent communicated need.
// Neither prior total damage nor a hypothetical future roll is an input.
let extra=[];
const kind=process.env.CARE_SCOPE;
assert(['original','end','early','reach'].includes(kind));
export function forward(){
  const store=structuredClone({run,extra});
  return ()=>{({run,extra}=structuredClone(store));};
}
export function witness(){return extra;}
export function alternative(v,choice,phase,budget=0){
  if(kind==='original'||v.id!=='warlock'||!v.own.able||!v.own.bonus||
     !run.initial||choice?.bonus?.name==='Healing Light')return null;
  const active=empowered(run.mode);
  const available=active?run.remaining:run.initial;
  if(!available)return null;
  const seen=v.allies.filter(q=>q.visible&&!q.dead);
  const byRange=(a,b)=>a.distance-b.distance||a.id.localeCompare(b.id);
  const close=seen.filter(q=>q.distance<=60);
  let target=close.filter(q=>q.down).sort(byRange)[0], why='down';
  if(!target&&kind==='reach'&&phase==='before'&&budget>0&&!v.own.prone&&
     ['dodge','travel','approach','wait'].includes(choice.kind)&&
     !choice.bonus&&!v.foes.some(f=>f.distance<=5&&!f.sleepObserved&&!f.stuporObserved)){
    target=seen.filter(q=>q.down&&q.distance>60&&q.distance<=60+budget).sort(byRange)[0];
    why='approach';
  }
  if(!target&&(kind==='early'||kind==='reach')&&available>2&&!choice.bonus&&
     v.foes.some(f=>f.distance<=60&&!f.sleepObserved&&!f.stuporObserved)){
    target=close.filter(q=>q.needsHealing).sort(byRange)[0];
    why=target?.id===v.id?'self':'reported';
  }
  if(!target)return null;
  extra.push([v.at,phase,why,target.id,target.distance,available,choice.kind,choice.bonus?.name??null]);
  if(!active)return null;
  return {name:'Healing Light',target:target.id,approach:why==='approach'};
}
