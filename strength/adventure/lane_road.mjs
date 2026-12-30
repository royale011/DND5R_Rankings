// Local, continuous 1E and square-grid 2A keep their original movement owners.
import {threatens} from './lane_rules.mjs';
const audit=[];
let mode;
export function start(mode0){audit.length=0;mode=mode0;}
export function record(data){audit.push(data);}
export function flush(){return audit.splice(0);}
export function cross(flag){
  const [a,b,r,visible,attacker,walker]=flag;
  const yes=threatens({start:a,end:b,reach:r,visible});
  if(yes)record({kind:'cross',a,b,r,visible,attacker,walker});
  return yes;
}
export function forecast(view,walk,from,budget){
  if(mode!=='choice'||!view.own.cunning||!view.own.bonus||budget<=0)return false;
  for(const [a,b]of walk){
    if(view.foes.some(e=>{
      const dist=p=>Math.hypot(...p.map((x,i)=>e.point[i]-x));
      return threatens({start:dist(a),end:dist(b),reach:5+1e-8,visible:true});
    }))return true;
  }
  return false;
}

export function prefer(r,choices,enemies,range,reach,disengage){
  if(r.pc===undefined||mode!=='choice'||!choices.length||!enemies.length)return choices[0];
  // Equally close, no more movement spent. Keep only the actor's observed
  // enemies. Never read which of their future attacks succeeds.
  const best=choices[0];
  function risk(node){
    const possible=new Set();
    for(let q=node;q.parent;q=q.parent){
      for(const e of enemies)if(threatens({start:range({...r,xy:q.parent.p},e),end:range({...r,xy:q.p},e),
        visible:true,reach:reach(e)+1e-8,disengaged:disengage}))possible.add(e.id);
    }
    const near=enemies.filter(e=>range({...r,xy:node.p},e)<=reach(e)+1e-8);
    return possible.size*100+near.length;
  }
  const alternatives=choices.filter(c=>c.score===best.score&&c.cost===best.cost);
  if(alternatives.length<2)return best;
  const take=alternatives.slice().sort((a,b)=>risk(a)-risk(b))[0];
  record({kind:'route',id:r.id,from:best.p,to:take.p,first:risk(best),last:risk(take),cost:take.cost,n:alternatives.length});
  return take;
}
