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
  function score(net,scale) {
    const [center,index,slope,step,maximum]=scale;
    const straight=step*(index+slope*(net-center));
    return Math.min(maximum,Math.max(0,straight));
  }
  function band(model,t,val,p=percentile(model.official[t],val)) {
    const {ascending,ex_from,percentile_cut_numerators,percentile_cut_denominator}=model.bands;
    if(val>=ex_from[t])return "EX";
    return ascending[percentile_cut_numerators.filter(v=>p>=v/percentile_cut_denominator).length];
  }
  function compareBatches(model,t,pair) {
    if(!pair)return {category:"未复核"};
    const fixed=pair.map(x=>band(model,t,x));
    const positions=pair.map((x,i)=>percentile(model.batchReferences[t][i],x));
    const relative=pair.map((x,i)=>band(model,t,x,positions[i]));
    const code=Number(fixed[0]!==fixed[1])+2*Number(relative[0]!==relative[1]);
    return {fixed,positions,relative,code,category:model.batchPolicy.categories[code]};
  }
  function grade(model,t,val,pair) {
    const main=band(model,t,val),review=compareBatches(model,t,pair);
    return review.code?main+"（"+review.category+"）":main;
  }
  function normalize(values) {
    if (!values.length || values.some(x=>!Number.isFinite(x)||x<0)) throw Error('Invalid shares');
    const mass=sum(values);
    if(mass<=0) throw Error('Empty group');
    return values.map(x=>x/mass);
  }
  function adjust(current,index,value,defaults) {
    if(!Number.isInteger(index)||index<0||index>=current.length||!Number.isFinite(value)||value<0||value>1)throw Error('Invalid slider');
    const others=current.map((x,i)=>i===index?0:x);
    const source=sum(others)>0?others:defaults.map((x,i)=>i===index?0:x);
    return normalize(source).map((x,i)=>i===index?value:x*(1-value));
  }
  function exclude(items,indices,original) {
    const filter=shares=>shares.map((x,i)=>indices.includes(i)?0:x);
    const kept=filter(items);
    return normalize(sum(kept)>0?kept:filter(original));
  }
  function preset(model,name) {
    const fine=model.items.map(()=>[null,null,null,null]);
    const opts={fine,weights:model.defaults.map(x=>Math.round(x*100))};
    if(name==="damage"||name==="single") opts.weights=[0,100,0,0];
    else if(name==="combat") opts.weights=[0,40,40,20];
    else if(name!=="default") throw Error('Unknown preset');
    model.items.forEach((level,t)=>{
      if(name==="single") fine[t][1]=exclude(level[1].defaults,[4,5],level[1].defaults);
      if(name==="combat") {
        fine[t][2]=normalize(level[2].defaults.map((x,i)=>i<=11?x:0));
        fine[t][3]=normalize(level[3].defaults.map((x,i)=>i<6||(i>=11&&i<=14)?x:0));
      }
    });
    return opts;
  }
  function project(model,weights,mixed,fine=null) {
    if (weights.length!==4 || weights.some(w=>!Number.isFinite(w)||w<0) || Math.abs(sum(weights)-1)>1e-9 ||
        !Number.isFinite(mixed)||mixed<0||mixed>1 || (fine&&fine.length!==4))throw Error('Invalid preferences');
    const ratios=weights.map((w,i)=>w/model.defaults[i]);
    const scales=model.items.map((level,t)=>{
      if(fine&&fine[t]?.length!==4)throw Error("Expected four groups");
      return level.map(({defaults},g)=>{
        const v=fine?.[t][g];
        if(v==null)return null;
        if(v.length!==defaults.length||v.some(x=>!Number.isFinite(x)||x<0)||Math.abs(sum(v)-1)>1e-9)
          throw Error('Invalid subitem shares');
        if(v.every((x,i)=>Math.abs(x-defaults[i])<1e-14))return null;
        return v.map((x,i)=>x/defaults[i]);
      });
    });
    const bard=(100-Math.round(mixed*100))/100;
    if(Math.abs(mixed*100-Math.round(mixed*100))>1e-9) throw Error('Expected whole percent party weights');
    return model.subjects.map(s=>{
      const career=s[6].map(([n,...envs],t)=>envs.map((sides,e)=>{
        const party=sides.map((vals,j)=>sum(vals.map((x,g)=>{
          if(!ratios[g])return 0;
          const factors=scales[t][g];
          if(!factors)return x*ratios[g];
          return sum(s[9][t][e][j][g].map((v,i)=>v*factors[i]))*ratios[g];
        })));
        const net=sum([mixed*party[0],bard*party[1]]);
        const val=score(net,model.scales[t]);
        const p=percentile(model.official[t],val);
        return {val,net,p,band:band(model,t,val,p)};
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
  function shown(row) {return fixed(row.val,3);}
  const api={sum,percentile,score,project,shares,fixed,shown,band,grade,compareBatches,adjust,exclude,preset};
  if(typeof module!=="undefined"&&module.exports)module.exports=api;else root.WeightPreview=api;
})(globalThis);
