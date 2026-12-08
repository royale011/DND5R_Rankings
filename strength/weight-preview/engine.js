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
    if(x>=vals.at(-1))return 100;
    let a=0,b=vals.length;
    while(a<b){const c=(a+b)>>1;if(vals[c]<x)a=c+1;else b=c;}
    return 50*(mass[a]+mass[a+(vals[a]===x?1:0)])/mass[mass.length-1];
  }
  function score(net,scale) {
    const [center,index,slope,step,maximum]=scale;
    const straight=step*(index+slope*(net-center));
    return Math.min(maximum,Math.max(0,straight));
  }
  function cuts(model,t) {
    return model.bands.percentile_cut_numerators[t].map(n=>n/model.bands.percentile_cut_denominator);
  }
  function band(model,t,val,p=percentile(model.official[t],val),ex=model.bands.ex_from[t]) {
    if(val>=ex)return "EX";
    if(p===0)return model.bands.below_reference;
    return model.bands.ascending[1+cuts(model,t).filter(v=>p>=v).length];
  }

  // The official roster and integer class masses are frozen. Reprice the entire
  // cohort before filtering; ties share the midpoint of their combined mass.
  function distribution(model,results,t) {
    const weights=new Map();
    for(const [i,w] of model.cohort){
      const x=results[i].rows[t].positionScore;
      if(!Number.isFinite(x)||!Number.isSafeInteger(w)||w<=0)throw Error("Invalid reference");
      weights.set(x,(weights.get(x)||0)+w);
    }
    const scores=[...weights.keys()].sort((a,b)=>a-b), mass=[0];
    for(const x of scores)mass.push(mass.at(-1)+weights.get(x));
    return [scores,mass];
  }

  // A custom mix has no independent batch pair. Use point scores for the
  // same-subclass upper envelope, never the filtered rows or named builds.
  function customEX(model,results,t) {
    let top=-Infinity,next=-Infinity;
    results.forEach(({rows},i)=>{
      if(model.subjects[i][3]!=="subclass"||!rows[t])return;
      const v=rows[t].positionScore;
      if(v>top){next=top;top=v;}else if(v>next)next=v;
    });
    if(!Number.isFinite(next))throw Error("Missing tier cohort");
    return Math.ceil(2*((top-next>=1?next:top)+1))/2;
  }

  // A percentile jump may place its boundary *at* or just *after* an observed
  // score. Never interpolate between tied values or invent an occupied band.
  function intervals(model,t,scale,ex) {
    const [scores,mass]=scale,maximum=model.scales[t][4],last=mass.at(-1);
    const start=[{x:0,included:true},{x:scores[0],included:true}];
    for(const p of cuts(model,t)){
      const i=mass.findIndex(w=>100*w/last>=p)-1;
      const x=scores[i];
      start.push({x,included:percentile(scale,x)>=p});
    }
    start.push({x:ex,included:true});
    return model.bands.ascending.map((name,i)=>{
      const a=start[i],b=start[i+1];
      let end=b&&b.x<=maximum?{x:b.x,included:!b.included}:{x:maximum,included:true};
      if(name!=="EX"&&ex<=end.x)end={x:ex,included:false};
      const empty=a.x>end.x||(a.x===end.x&&!(a.included&&end.included));
      return {name,start:a,end,empty};
    });
  }
  function classify(model,results,t,standard) {
    // Python expands individual terms, the browser sums subitems. Resolve
    // arithmetic noise at the public 9-decimal replay precision for custom P.
    for(const {rows} of results){
      const rec=rows[t];
      if(rec)rec.positionScore=standard?rec.val:Number(fixed(rec.val,9));
    }
    const scale=standard?model.official[t]:distribution(model,results,t);
    const ex=standard?model.bands.ex_from[t]:customEX(model,results,t);
    const ranges=intervals(model,t,scale,ex);
    const counts=Object.fromEntries(ranges.map(r=>[r.name,0]));
    for(const [i] of model.cohort){
      const x=results[i].rows[t].positionScore;
      counts[band(model,t,x,percentile(scale,x),ex)]++;
    }
    for(const {rows} of results){
      const rec=rows[t];
      if(!rec)continue;
      rec.p=percentile(scale,rec.positionScore);
      rec.band=band(model,t,rec.positionScore,rec.p,ex);
    }
    return {standard,scale,ex,ranges,counts};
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
    return band(model,t,val);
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
  // The UI edits one set of ordered slots. Keep the underlying projector
  // capable of evaluating tier-specific policies and native signed defaults.
  function itemDefaults(model,t) {
    return model.items[t].map(g=>g.defaults.slice());
  }
  function allTiers(model,items) {
    return model.items.map(level=>level.map(({defaults},g)=>{
      if(items==null)return null;
      if(items[g].length!==defaults.length)throw Error("Incompatible tier slots");
      return items[g].slice();
    }));
  }
  function combatSlots(group,values) {
    // The six damage lanes, first 12 field jobs, six combat axes, gate,
    // initiative and two saves. Whole days and civil duties are indivisible.
    return values.map((x,i)=>
      group===1||(group===2&&i<12)||(group===3&&(i<6||(i>=11&&i<=14)))?x:0);
  }
  function wholeShares(values,total) {
    const ideal=normalize(values).map(x=>x*total);
    const result=ideal.map(Math.floor);
    const order=ideal.map((x,i)=>[x-result[i],i]).sort((a,b)=>b[0]-a[0]||a[1]-b[1]);
    const rest=total-sum(result);
    for(let j=0;j<rest;j++)result[order[j][1]]++;
    return result;
  }
  function combatOnly(model,t,weights,items) {
    const defaults=itemDefaults(model,t), current=items||defaults;
    function keep(source,mix) {
      const kept=source.map((v,g)=>combatSlots(g,v));
      const mass=kept.map((v,g)=>sum(v)*mix[g]);
      return {kept,mass};
    }
    let chosen=keep(current,weights);
    const fallback=sum(chosen.mass)===0;
    if(fallback)chosen=keep(defaults,model.defaults);
    const groups=chosen.kept.map((v,g)=>{
      if(!g)return current[0].slice(); // 0% overall; preserve A–E for later.
      if(sum(v)===0)return normalize(combatSlots(g,defaults[g]));
      if(!fallback&&v.every((x,i)=>x===current[g][i]))return current[g].slice();
      return normalize(v);
    });
    return {weights:wholeShares(chosen.mass,100),fine:allTiers(model,groups),fallback};
  }
  function preset(model,name,t=0) {
    let weights=model.defaults.map(x=>Math.round(x*100));
    if(name==="default")return {fine:allTiers(model,null),weights};
    const items=itemDefaults(model,t);
    if(name==="damage"||name==="single"){
      weights=[0,100,0,0];
      if(name==="single")items[1]=exclude(items[1],[4,5],items[1]);
    }else if(name==="combat"){
      weights=[0,40,40,20];
      for(const g of [2,3])items[g]=normalize(combatSlots(g,items[g]));
    }else throw Error('Unknown preset');
    return {fine:allTiers(model,items),weights};
  }
  // Analyze the entire same-book subclass list, independent of UI filters,
  // keeping each selected career environment fixed during leave-one-group-out.
  function influence(model,results,t) {
    const rows=results.flatMap((result,i)=>
      model.subjects[i][3]==="subclass"&&result.rows[t]?[result.rows[t]]:[]);
    const n=rows.length,mean=sum(rows.map(r=>r.net))/n;
    const centered=rows.map(r=>r.net-mean);
    const ss=sum(centered.map(x=>x*x));
    const groups=model.defaults.map((_,g)=>{
      const avg=sum(rows.map(r=>r.parts[g]))/n;
      const cov=sum(rows.map((r,i)=>(r.parts[g]-avg)*centered[i]));
      const left=rows.map(r=>sum(r.parts.filter((_,j)=>g!==j)));
      let flips=0,newTies=0;
      for(let i=0;i<n;i++)for(let j=0;j<i;j++){
        const before=rows[i].net-rows[j].net,after=left[i]-left[j];
        if(Math.abs(before)<=1e-10)continue;
        if(Math.abs(after)<=1e-10)newTies++;
        else if(before*after<0)flips++;
      }
      return {share:ss?cov/ss:null,flips,newTies};
    });
    return {n,pairs:n*(n-1)/2,groups};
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
    const results=model.subjects.map(s=>{
      const career=s[6].map(([n,...envs],t)=>envs.map((sides,e)=>{
        const contributions=sides.map((vals,j)=>vals.map((x,g)=>{
          if(!ratios[g])return 0;
          const factors=scales[t][g];
          if(!factors)return x*ratios[g];
          return sum(s[9][t][e][j][g].map((v,i)=>v*factors[i]))*ratios[g];
        }));
        const party=contributions.map(sum);
        const parts=contributions[0].map((v,g)=>sum([mixed*v,bard*contributions[1][g]]));
        const net=sum([mixed*party[0],bard*party[1]]);
        const val=score(net,model.scales[t]);
        return {val,net,parts};
      }));
      const levels=sum(s[6].map(a=>a[0]));
      const mean=e=>sum(career.map((v,t)=>v[e].val*s[6][t][0]))/levels;
      const env=Number(mean(1)>mean(0)+1e-10);
      return {id:s[0],env,rows:career.map(v=>v[env])};
    });
    // Changing a different tier may change the whole-career environment.
    // An unaffected tier keeps its frozen EX and the official vintage.
    const defaults=weights.every((w,i)=>w===model.defaults[i])&&mixed===.5;
    const changing=scales.some(level=>level.some(Boolean));
    const base=defaults&&changing?project(model,model.defaults,.5):null;
    results.references=scales.map((level,t)=>{
      const unchanged=defaults&&(!changing||(!level.some(Boolean)&&results.every((r,i)=>
        r.rows[t]?.val===base[i].rows[t]?.val)));
      return classify(model,results,t,unchanged);
    });
    return results;
  }
  function shares(previous,index,value,defaults) {
    if (!Number.isInteger(value)||value<0||value>100||!Number.isInteger(index)||index<0||index>3) throw Error('Invalid slider');
    const out=[0,0,0,0], others=[0,1,2,3].filter(i=>i!==index);out[index]=value;
    const src=others.some(i=>previous[i]>0)?previous:defaults;
    const rest=wholeShares(others.map(i=>src[i]),100-value);
    others.forEach((i,j)=>out[i]=rest[j]);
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
  function dimensionDefaults(model,t) {
    return model.dimensions.items[t].map(g=>g.defaults.slice());
  }
  function dimensionAllTiers(model,items) {
    return allTiers({items:model.dimensions.items},items);
  }
  function dimensionShares(current,index,value,defaults) {
    if(!Number.isInteger(value)||value<0||value>100||!Number.isInteger(index)||index<0||index>=3)throw Error("Invalid dimension weight");
    const others=[0,1,2].filter(i=>i!==index), out=[0,0,0];out[index]=value;
    const source=others.some(i=>current[i]>0)?current:defaults;
    const rest=wholeShares(others.map(i=>source[i]),100-value);
    others.forEach((i,j)=>out[i]=rest[j]);
    return out;
  }
  function legacyPreferences(model,weights,fine=null) {
    if(weights.length!==3||weights.some(x=>!Number.isFinite(x)||x<0)||Math.abs(sum(weights)-1)>1e-9||fine&&fine.length!==4)throw Error("Invalid reader preferences");
    let common=null;
    const levels=model.dimensions.items.map((groups,t)=>{
      const amounts=model.items[t].map(g=>g.defaults.map(()=>0));
      if(fine?.[t]&&fine[t].length!==3)throw Error("Expected three reader groups");
      groups.forEach((g,d)=>{
        const values=fine?.[t]?.[d]??g.defaults;
        if(values.length!==g.slots.length||values.some(x=>!Number.isFinite(x)||x<0)||Math.abs(sum(values)-1)>1e-9)throw Error("Invalid reader subitems");
        g.slots.forEach(([old,i],k)=>amounts[old][i]=weights[d]*values[k]);
      });
      const mass=amounts.map(sum).map((x,g)=>Math.abs(x-model.defaults[g])<1e-14?model.defaults[g]:x);
      if(common&&mass.some((x,g)=>Math.abs(x-common[g])>1e-12))throw Error("Reader preferences must share the same group mix across tiers");
      common??=mass;
      return amounts.map((group,g)=>mass[g]?normalize(group):model.items[t][g].defaults.slice());
    });
    const unchanged=common.every((x,g)=>x===model.defaults[g])&&levels.every((groups,t)=>groups.every((v,g)=>v.every((x,i)=>Math.abs(x-model.items[t][g].defaults[i])<1e-14)));
    return {weights:common,fine:unchanged?null:levels};
  }
  function fromLegacy(model,t,weights,items=null) {
    const source=items??itemDefaults(model,t);
    const values=model.dimensions.items[t].map(g=>g.slots.map(([old,i])=>weights[old]*source[old][i]));
    const masses=values.map(sum);
    return {weights:masses.map(x=>x*100),fine:dimensionAllTiers(model,values.map((v,d)=>masses[d]?normalize(v):dimensionDefaults(model,t)[d]))};
  }
  function dimensionPreset(model,name,t=0) {
    if(name==="default")return {weights:model.dimensions.defaults.map(x=>x*100),fine:dimensionAllTiers(model,null)};
    if(name==="noncombat")return {weights:[0,0,100],fine:dimensionAllTiers(model,dimensionDefaults(model,t))};
    const old=preset(model,name,t);
    return fromLegacy(model,t,old.weights.map(x=>x/100),old.fine[t]);
  }
  function dimensionCombatOnly(model,t,weights,items=null) {
    const old=legacyPreferences(model,weights.map(x=>x/100),dimensionAllTiers(model,items));
    const kept=combatOnly(model,t,old.weights,old.fine?.[t]??null);
    return {...fromLegacy(model,t,kept.weights.map(x=>x/100),kept.fine[t]),fallback:kept.fallback};
  }
  function dimensionProject(model,weights,mixed,fine=null) {
    const old=legacyPreferences(model,weights,fine);
    const results=project(model,old.weights,mixed,old.fine);
    const sides=[mixed,1-mixed];
    results.forEach((result,si)=>result.rows.forEach((row,t)=>{
      row.readerParts=model.dimensions.items[t].map(group=>sum(group.slots.flatMap(([g,i])=>{
        const ratio=old.weights[g]/model.defaults[g];
        const inner=old.fine?.[t]?.[g]?.[i]??model.items[t][g].defaults[i];
        const factor=inner/model.items[t][g].defaults[i];
        return sides.map((share,j)=>model.subjects[si][9][t][result.env][j][g][i]*ratio*factor*share);
      })));
      if(Math.abs(sum(row.readerParts)-row.net)>1e-8)throw Error("Reader groups changed the score");
    }));
    return results;
  }
  function dimensionInfluence(model,results,t) {
    const view=results.map(r=>({...r,rows:r.rows.map(row=>({...row,parts:row.readerParts}))}));
    return influence({...model,defaults:model.dimensions.defaults},view,t);
  }
  function classOverview(model,results,t,family="官方") {
    if(!["官方","UA","合作方与出版第三方","@XPHB"].includes(family))throw Error("Unknown class overview scope");
    const groups=new Map();
    model.subjects.forEach((s,i)=>{
      if(s[3]!=="subclass"||(family==="@XPHB"?s[5]!=="XPHB":s[4]!==family))return;
      if(results[i]?.id!==s[0])throw Error("Mismatched class overview identity");
      const row=results[i].rows[t];if(!row)return;
      const value=row.positionScore??row.val;
      if(!Number.isFinite(value))throw Error("Invalid class overview score");
      if(!groups.has(s[2]))groups.set(s[2],[]);
      groups.get(s[2]).push({i,key:s[0],value});
    });
    return [...groups].sort(([a],[b])=>a<b?-1:a>b?1:0).map(([name,rows])=>{
      rows.sort((a,b)=>a.value-b.value||(a.key<b.key?-1:a.key>b.key?1:0));
      const n=rows.length,low=rows[0].value,high=rows[n-1].value;
      const middle=n%2?rows[(n-1)/2].value:(rows[n/2-1].value+rows[n/2].value)/2;
      return {name,count:n,middle,low,high,lowIndices:rows.filter(r=>r.value===low).map(r=>r.i),
        highIndices:rows.filter(r=>r.value===high).map(r=>r.i),members:rows.map(r=>r.i)};
    });
  }
  const api={sum,percentile,cuts,intervals,distribution,customEX,score,project,influence,shares,fixed,shown,band,grade,compareBatches,adjust,exclude,preset,itemDefaults,allTiers,combatOnly,
    dimensionDefaults,dimensionAllTiers,dimensionShares,legacyPreferences,fromLegacy,dimensionPreset,dimensionCombatOnly,dimensionProject,dimensionInfluence,classOverview};
  if(typeof module!=="undefined"&&module.exports)module.exports=api;else root.WeightPreview=api;
})(globalThis);
