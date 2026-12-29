// A tie is consulted at the committed decision boundary, not by the
// observation or capability queries. This file runs in one isolated worker.
const {Dice}=await load('native-battle.mjs');
const uniform=Dice.prototype.uniform;
let trial;
Dice.prototype.uniform=function(){
  const prior=this.x,x=uniform.call(this);
  if(trial){
    if(!trial.streams.has(this))trial.streams.set(this,trial.streams.size);
    trial.dice.push([trial.streams.get(this),prior,this.x]);
  }
  return x;
};
const {arms,tasks,mode}=JSON.parse(readFileSync(raw));
const spot=mode==='witness';
const offset=new Map([[429,['word',29,'seat0']],[328,['life',28,'seat1']],[336,['life',35,'seat3']]]);
const compare=(a,b)=>a<b?-1:a>b?1:0;
function decide(a,t){
  const {frame,query}=trial;
  const {batch,actors,peers}=frame;
  const pairs=t.raw.slice();
  if(a==='original')return pairs[0];
  if(a==='rev'||a==='mix'){
    const [kind,at,id]=offset.get(query.index);
    if(t.site!==kind||t.at!==at||t.id!==id)return pairs[0];
    if(a==='rev')return pairs.at(-1);
    const h=n=>digest(['perm1',query.seed,kind,kind==='word'?n:ids.indexOf(n)]);
    return pairs.sort((l,r)=>compare(h(l),h(r)))[0];
  }
  if(a.startsWith('flip/')){pairs.reverse();a=a.slice(5);}
  const [rule,num]=a.split('-');
  assert.ok(arms.includes(a)&&['balanced','independent'].includes(rule));
  const tail=Number(rule==='independent'&&batch===1);
  const h=n=>digest(['adv-priority-1',+num,peers,t.site,t.owner,tail,actors[ids.indexOf(n)]]);
  const keys=pairs.map(h);
  assert.equal(new Set(keys).size,pairs.length);
  pairs.sort((l,r)=>compare(h(l),h(r)));
  return rule==='balanced'&&batch===1?pairs.at(-1):pairs[0];
}
function tie(site,v,raw){
  assert.ok(raw.length>1&&raw.every(n=>ids.includes(n)&&n!==v.id));
  const row={site,raw,id:v.id,at:v.at,owner:trial.frame.actors[ids.indexOf(v.id)],
    n:trial.dice.length,paid:null};
  row.pick=decide(trial.arm,row);
  if(spot)row.dist=raw.map(k=>v.allies[ids.indexOf(k)].distance);
  trial.hits.push(row);
  return row;
}
function committed(o,n,points){
  if(!o)return;
  assert.equal(o.pick,n);
  assert.equal(o.paid,null);
  o.paid=points;
}
function channel(i,at,remaining){
  assert.ok(i===trial.query.hero&&remaining>0);
  trial.channels.add(JSON.stringify([i,at,remaining]));
}
globalThis.doorTie={tie,committed,channel};
function diff(a,b){
  const n=Math.max(a.length,b.length);
  for(let i=0;i<n;i++)if(JSON.stringify(a[i])!==JSON.stringify(b[i]))return [i,a[i],b[i]];
  return null;
}
async function solve([query,frame]){
  const rows=[];
  let control;
  let remaining=spot?[...arms,'rev','mix',...arms.slice(1).map(x=>'flip/'+x)]:arms.slice();
  while(remaining.length){
    const arm=remaining.shift();
    trial={query,frame,arm,channels:new Set(),hits:[],streams:new Map(),dice:[]};
    const start=process.hrtime.bigint();
    const r=await play(query);
    const ns=Number(process.hrtime.bigint()-start);
    const {hits,dice,heals,priorProof}=trial;
    const strategies=[arm];
    // Share only after proving that the exact same decisions would have
    // been made at all queried sites. A mismatch restarts at the opening.
    if(!spot)remaining=remaining.filter(a=>{
      if(hits.some(t=>decide(a,t)!==t.pick))return true;
      strategies.push(a);
      return false;
    });
    const first=hits.find(t=>t.pick!==t.raw[0])??null;
    if(!control)control={r,dice,heals};
    assert.deepEqual(r.starts,control.r.starts);
    if(first)assert.deepEqual(dice.slice(0,first.n),control.dice.slice(0,first.n));
    else {assert.deepEqual(r,control.r);assert.deepEqual(dice,control.dice);}
    const actual=r.personal['Preserve Life']??0;
    assert.ok(trial.channels.size>=actual);
    const entry={r,strategies,hits,channels:trial.channels.size,stream:digest(dice),draws:dice.length,ns,priorProof};
    if(spot)Object.assign(entry,{first,diceChange:diff(control.dice,dice),heals,
      paidChange:diff(control.r.casting.entries,r.casting.entries),healChange:diff(control.heals,heals)});
    if(arm.startsWith('flip/')){
      const ref=rows.find(t=>t.strategies.includes(arm.slice(5)));
      assert.deepEqual({...entry,ns:ref.ns,strategies:ref.strategies},ref);
    }else rows.push(entry);
    trial=null;
  }
  return [query,rows];
}
const output=[];
for(const task of tasks)output.push(await solve(task));
writeFileSync(process.argv[4],JSON.stringify(output),{flag:'wx'});
