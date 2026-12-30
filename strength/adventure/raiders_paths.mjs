// Choose between already-equivalent approaches. Keep leg length, paid
// movement, landing and the price of the next diagonal unchanged.
import assert from 'node:assert/strict';

const same = (a,b) => a[0]===b[0] && a[1]===b[1];
export function tieBreak({style,from,original,prior,terrain,price,exposed,passBy}){
  assert.ok(['line','sweep'].includes(style) && (prior===0||prior===1));
  if(original.length<2) return null;
  const end=original.at(-1).p, steps=original.length;
  const [dx,dy]=end.map((v,i)=>v-from[i]);
  const drift=p=>(dx*(p[1]-from[1])-dy*(p[0]-from[0]))**2;
  let at=from, total=0, spent=prior, base=0, opportunity=false;
  for(const {p,cost} of original){
    const t=terrain(p), [amount,next]=price(at,p,spent,t.slow);
    assert.ok(cost===amount && !t.wall);
    if(exposed(at,p))return null;
    spent=next;total+=cost;base+=drift(p);
    opportunity=opportunity||(!t.busy&&passBy(p));
    at=p;
  }
  const rank=(walk)=>[Number(style==='sweep'&&!walk.chance),walk.deviation];
  const better=(a,b)=>{
    const x=rank(a),y=rank(b);
    return x[0]<y[0]||x[0]===y[0]&&x[1]<y[1];
  };
  if(!base&&(style==='line'||opportunity))return null;
  const choice={deviation:base,chance:opportunity,way:original};
  let best=choice;
  let layer=[{p:from,carry:prior,cost:0,way:[],chance:false,deviation:0}];
  for(let i=0;i<steps;i++){
    const left=(steps-i-1)*5, next=new Map();
    for(const node of layer)for(const x of [-5,0,5])for(const y of [-5,0,5]){
      if(!x&&!y)continue;
      const p=[node.p[0]+x,node.p[1]+y];
      if(Math.max(Math.abs(end[0]-p[0]),Math.abs(end[1]-p[1]))>left)continue;
      const info=terrain(p);
      if(info.wall||!left&&info.busy||exposed(node.p,p))continue;
      if(x&&y&&(terrain([node.p[0],p[1]]).wall||terrain([p[0],node.p[1]]).wall))continue;
      const [cost,carry]=price(node.p,p,node.carry,info.slow);
      const sum=node.cost+cost;
      if(sum+left>total)continue;
      const chance=node.chance||(!info.busy&&passBy(p));
      const trial={p,carry,cost:sum,chance,way:[...node.way,{p,cost}],deviation:node.deviation+drift(p)};
      const key=[...p,sum,carry,Number(chance)].join('/');
      if(!next.has(key)||better(trial,next.get(key)))next.set(key,trial);
    }
    layer=next.values();
  }
  for(const w of layer){
    if(w.carry===spent&&w.cost===total&&same(w.p,end)&&better(w,best))best=w;
  }
  if(best===choice)return null;
  return {way:best.way,before:base,after:best.deviation,prior,carry:spent,paid:total,priorContact:opportunity,contact:best.chance};
}
