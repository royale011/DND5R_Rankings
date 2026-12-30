// Eligibility has no priority. Only the strategy retains the ordered list.
// Keep both historical sources independent. Unknown policies do not inherit either.
export function eligible(raw){
  const members=new Set(raw);
  return Object.freeze({has:n=>members.has(n),size:members.size});
}

export function policyOf(p,context){
  if(context==='field')return [...p.releasable];
  if(context==='day')return [...new Set(p.known)];
  throw Error('unverified priority source');
}

export function proposed(p,context,wanted,win,policy=policyOf(p,context)){
  const names=new Set(p.known), membership=eligible(p.releasable);
  const allowed=win===3?p.longBook:win===2?p.shortBook:[];
  const limit=win===3?(p.fullLongPreparation||['Cleric','Druid','Wizard','Artificer'].includes(p.cls)?p.prepCapacity:1)
    :win===2&&p.cls==='Wizard'&&p.level>=5?1:0;
  const add=wanted.filter(n=>allowed.includes(n)&&!names.has(n)).slice(0,limit);
  const drop=policy.filter(n=>membership.has(n)&&!wanted.includes(n)).reverse();
  const free=p.prepCapacity-membership.size;
  const history=[];
  if(free<0||new Set(drop).size!==drop.length||drop.some(n=>!names.has(n)))throw Error('unbound ordinary preparation');
  for(let j=0;j<Math.min(add.length,free+drop.length);j++){
    const release=j<free?null:drop[j-free];
    if(release!==null)names.delete(release);
    names.add(add[j]);
    history.push([release,add[j]]);
  }
  return {candidates:add,removable:drop,history,prepared:[...names]};
}
