/* Pure, offline equivalent of Scores.evaluate for four group weights and two parties. */
(function(root) {
  "use strict";
  function sum(xs) {
    const parts = [];
    for (let x of xs) {
      let i=0;
      for (let y of parts) {
        if (Math.abs(x)<Math.abs(y)) [x,y]=[y,x];
        const hi=x+y, lo=y-(hi-x);
        if (lo) parts[i++]=lo;
        x=hi;
      }
      parts.length=i;
      if (x) parts.push(x);
    }
    let hi=parts.pop() || 0, lo=0;
    while (parts.length) {
      const x=hi, y=parts.pop(); hi=x+y; lo=y-(hi-x);
      if (lo) break;
    }
    if (parts.length && (lo>0)===(parts[parts.length-1]>0)) {
      const dy=lo*2, x=hi+dy;
      if(x-hi===dy) hi=x;
    }
    return hi;
  }
  function percentile(scale,x) {
    const [vals,mass]=scale;
    let a=0,b=vals.length;
    while(a<b){const c=(a+b)>>1;if(vals[c]<x)a=c+1;else b=c;}
    return 50*(mass[a]+mass[a+(vals[a]===x?1:0)])/mass[mass.length-1];
  }
  function score(net,cap,scale) {
    const [center,index,slope,step,maximum]=scale;
    const straight=step*(index+slope*(net-center));
    const excess=straight-cap;
    return Math.min(maximum,Math.max(0,cap+step<maximum && excess>0 ? cap+step*excess/(step+excess) : straight));
  }
  function band(model,t,val,p=percentile(model.official[t],val)) {
    const {ascending,ex_from,percentile_cut_numerators,percentile_cut_denominator}=model.bands;
    if(val>=ex_from[t])return "EX";
    return ascending[percentile_cut_numerators.filter(v=>p>=v/percentile_cut_denominator).length];
  }
  function grade(model,t,val,pair) {
    const main=band(model,t,val);
    if(!pair)return main;
    const [lo,hi]=[...pair].sort((a,b)=>a-b).map(x=>band(model,t,x));
    return lo===hi?main:main+"（临界 "+[lo,hi].filter(x=>x!==main).join("／")+"）";
  }
  function project(model,weights,mixed) {
    if (weights.length!==4 || weights.some(w=>!Number.isFinite(w)||w<0) || !Number.isFinite(mixed)||mixed<0||mixed>1)
      throw Error('Invalid preferences');
    const ratios=weights.map((w,i)=>w/model.defaults[i]);
    // Integer slider shares have an exact counterpart in Python Policy. Preserve
    // that input instead of subtracting two floating-point proportions here.
    const bard=(100-Math.round(mixed*100))/100;
    if(Math.abs(mixed*100-Math.round(mixed*100))>1e-9) throw Error('Expected whole percent party weights');
    return model.subjects.map((s)=>{
      const career=s[6].map(([n,...envs],t)=>envs.map(([cap,...sides])=>{
        const party=sides.map(vals=>sum(vals.map((x,i)=>x*ratios[i])));
        const net=sum([mixed*party[0],bard*party[1]]);
        const val=score(net,cap,model.scales[t]);
        const p=percentile(model.official[t],val);
        return {val,net,p,cap,band:band(model,t,val,p)};
      }));
      const levels=sum(s[6].map(a=>a[0]));
      const mean=e=>sum(career.map((v,t)=>v[e].val*s[6][t][0]))/levels;
      const env=Number(mean(1)>mean(0)+1e-10);
      return {id:s[0],env,rows:career.map(v=>v[env])};
    });
  }
  function shares(previous,index,value,defaults) {
    if (!Number.isInteger(value)||value<0||value>100||!Number.isInteger(index)||index<0||index>3) throw Error('Invalid slider');
    const out=[0,0,0,0], others=[0,1,2,3].filter(i=>i!==index);out[index]=value;
    const src=others.some(i=>previous[i]>0)?previous:defaults;
    const denom=sum(others.map(i=>src[i])), ideal=others.map(i=>src[i]*(100-value)/denom);
    for (let j=0;j<others.length;j++) out[others[j]]=Math.floor(ideal[j]);
    const order=others.map((i,j)=>[ideal[j]-out[i],i]).sort((a,b)=>b[0]-a[0]||a[1]-b[1]);
    const rest=100-sum(out);for(let j=0;j<rest;j++)out[order[j][1]]++;
    return out;
  }
  function fixed(value,digits) {
    const n=Math.abs(value), twice=n*2**(digits+1);
    let v=n;
    if(Number.isInteger(twice) && twice%2===1) {
      const upper=Math.ceil(n*10**digits);
      v=(upper-upper%2)/10**digits;
    }
    return (value<0?'-':'')+v.toFixed(digits);
  }
  function shown(row,scale) {
    const [, , ,step,max]=scale;
    return fixed(Math.min(row.val,row.cap+step>=max?max:row.cap+step-.001),3);
  }
  const api={sum,percentile,score,project,shares,fixed,shown,band,grade};
  if(typeof module!=="undefined"&&module.exports)module.exports=api;else root.WeightPreview=api;
})(globalThis);
