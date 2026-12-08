/* No requests, tracking, build service or remotely loaded libraries. */
(async function(){
  "use strict";
  const el=id=>document.getElementById(id), E=globalThis.WeightPreview;
  try {
    const binary=Uint8Array.from(atob(el("model").textContent.trim()),c=>c.charCodeAt(0));
    const stream=new Blob([binary]).stream().pipeThrough(new DecompressionStream("gzip"));
    const data=JSON.parse(await new Response(stream).text());
    const defaults=data.dimensions.defaults.map(v=>Math.round(v*100));
    for(const category of data.batchPolicy.categories)el("batchfilter").add(new Option(category,category));
    const titles=data.dimensions.titles;
    const classes=new Map(data.subjects.filter(s=>s[3]==="base").map(s=>[s[2],s[1].replace(/总评$/,"")]));
    const classIndices=new Map(data.subjects.flatMap((s,i)=>s[3]==="base"?[[s[2],i]]:[]));
    if(data.guides.length!==data.subjects.length)throw Error("Incomplete reader guides");
    function reviewLink(i,label,anchor="关键能力速览"){
      const a=document.createElement("a");
      a.href="https://github.com/royale011/DND5R_Rankings/blob/main/"+data.guides[i].path.split("/").map(encodeURIComponent).join("/")+"#"+encodeURIComponent(anchor);
      a.textContent=label;return a;
    }
    let weights=defaults.slice(),mixed=50,timer=0;
    const inputs=[], outputs=[];
    const standard=E.dimensionProject(data,data.dimensions.defaults,.5);let preview=standard;
    let shared=null,group=1,active="default",fallback=false;
    function editItems(){
      if(!shared)shared=E.dimensionDefaults(data,level());
      return shared;
    }
    const pct=x=>Number((100*x).toFixed(2))+"%";
    const level=()=>Number(el("tier").value);
    const descriptions={
      default:"默认：冒险日 50%、战斗能力 30%、非战斗能力 20%。每项占总分的比重沿用正式评测。",
      damage:"只比较六类伤害输出。它反映打掉目标生命值的能力，完整战斗还要考虑自保、控场和队友。",
      single:"只比较近、远距离对单个目标的持续和爆发伤害，四项之间保留原有比例。",
      combat:"沿用原有战斗示例：伤害占 40%，其余 60% 用于生存、控场、支援和战斗场景。可展开下方分类继续调整。",
      onlycombat:"只保留当前配比中的战斗能力，沿用原有筛选算法重新分配比重。冒险日包含多种任务，因此整组排除。",
      noncombat:"只比较情报、交涉、探索、补给和重大冒险任务，保留这些项目原有的相对比重。",
      custom:"当前配比用于四个等级阶段。切换阶段可以看该阶段的任务和结果。"
    };
    const fineInputs=[],fineValues=[],buttons=[],sectionValues=[];
    function describe(){
      put("explain",active==="onlycombat"&&fallback
        ?"原配比没有战斗权重，已改用项目默认的战斗部分。队伍比例和五个冒险日的组内配比不变。"
        :descriptions[active]);
      for(const key of ["reset","damage","single","combat","onlycombat","noncombat"])
        el(key).setAttribute("aria-pressed",String((key==="reset"?"default":key)===active));
    }
    function put(id,value){el(id).textContent=value}
    function refreshItems(){
      const t=level(),cfg=data.dimensions.items[t][group],values=shared?.[group]||cfg.defaults;
      const changed=g=>shared&&shared[g].some((v,i)=>Math.abs(v-data.dimensions.items[t][g].defaults[i])>1e-14);
      put("finecount","T"+(t+1)+" · "+(shared?"四阶共用":"各阶默认"));
      put("finehead","T"+(t+1)+" "+titles[group]+" · 占总分 "+pct(weights[group]/100));
      el("noarea").hidden=group!==1;
      buttons.forEach((button,i)=>{button.setAttribute("aria-pressed",String(i===group));button.textContent=titles[i]+(changed(i)?" · 已改":"")});
      values.forEach((x,i)=>{
        fineInputs[i].value=Math.round(x*1000);
        fineValues[i].textContent="本类 "+pct(x)+" · 总分 "+pct(x*weights[group]/100);
        fineInputs[i].setAttribute("aria-valuetext",fineValues[i].textContent);
      });
      sectionValues.forEach(({indices,output})=>{
        const part=E.sum(indices.map(i=>values[i]));
        output.textContent="本类 "+pct(part)+" · 总分 "+pct(part*weights[group]/100);
      });
      const hint=data.dimensions.descriptions;
      put("itemhint",(!weights[group]?"本组当前权重为零，调高大项后子项才计入总评。 ":"")+hint[group]);
    }
    function makeItems(){
      fineInputs.length=fineValues.length=sectionValues.length=0;
      const t=level(),cfg=data.dimensions.items[t][group], container=el("items");
      container.replaceChildren();
      cfg.sections.forEach(({title,indices,description},sectionIndex)=>{
        const section=document.createElement("details"),summary=document.createElement("summary"),sectionOutput=document.createElement("span"),grid=document.createElement("div");
        section.className="ability-group";section.open=group===0||sectionIndex===0;
        summary.append(title,sectionOutput);sectionOutput.className="ability-share";
        const explanation=document.createElement("p");explanation.className="fine";explanation.textContent=description;
        grid.className="ability-items";section.append(summary,explanation,grid);container.append(section);
        sectionValues.push({indices,output:sectionOutput});
        indices.forEach(i=>{
          const name=cfg.names[i],wrap=document.createElement("label"),top=document.createElement("span"),input=document.createElement("input"),output=document.createElement("output"),method=document.createElement("small");
          top.className="lab";top.append(name);
          method.textContent=cfg.methods[i];method.className="method";
          input.type="range";input.min=0;input.max=1000;input.step=1;
          input.setAttribute("aria-label",name+"（"+cfg.methods[i]+"）在"+titles[group]+"中的权重");
          input.oninput=()=>{
            const items=editItems();
            items[group]=E.adjust(items[group],i,Number(input.value)/1000,cfg.defaults);
            active="custom";recompute();
          };
          wrap.append(top,method,output,input);grid.append(wrap);fineInputs[i]=input;fineValues[i]=output;
        });
      });
      refreshItems();
    }
    function choose(name){
      const state=name==="onlycombat"?E.dimensionCombatOnly(data,level(),weights,shared):E.dimensionPreset(data,name,level());
      active=name;fallback=Boolean(state.fallback);
      weights=state.weights;shared=name==="default"?null:state.fine[level()];
      if(name==="default")mixed=50;
      group=name==="noncombat"?2:1;
      makeItems();recompute();
    }
    titles.forEach((name,i)=>{
      const b=document.createElement("button");b.textContent=name;b.onclick=()=>{group=i;makeItems()};
      el("itemnav").append(b);buttons.push(b);
    });
    el("noarea").onclick=()=>{
      const t=level(), cfg=data.dimensions.items[t][1];
      const indices=cfg.slots.flatMap(([g,i],k)=>g===1&&i>=4?[k]:[]);
      const items=editItems(),damage=cfg.slots.flatMap(([g],i)=>g===1?[i]:[]);
      const mass=E.sum(damage.map(i=>items[1][i]));
      const kept=E.exclude(damage.map(i=>items[1][i]),damage.flatMap((i,j)=>indices.includes(i)?[j]:[]),damage.map(i=>cfg.defaults[i]));
      damage.forEach((i,j)=>items[1][i]=mass*kept[j]);
      active="custom";recompute();
    };
    el("resetgroup").onclick=()=>{editItems()[group]=data.dimensions.items[level()][group].defaults.slice();active="custom";recompute()};
    ["damage","single","combat","onlycombat","noncombat"].forEach(key=>el(key).onclick=()=>choose(key));
    function drawBands(t) {
      const {standard:official,scale,ex,ranges,counts}=preview.references[t];
      const ps=E.cuts(data,t).map(x=>Number.isInteger(x*2)?String(x):Math.floor(x)+"⅓");
      const labels=["P = 0","0 < P < "+ps[0],
        ...ps.map((x,j)=>j+1===ps.length?"P ≥ "+x:x+" ≤ P < "+ps[j+1]),"独立分数线"];
      const fmt=x=>E.fixed(x,3);
      const kind=official?"默认参照":"定制参照";
      put("scaleinfo","T"+(t+1)+" · "+kind+"　官方子职 "+fmt(scale[0][0])+"–"+fmt(scale[0].at(-1))+
          " 分　"+(official?"EX 下限 ":"试算 EX 下限 ")+ex+" 分"+(ex>70?"（本阶无 EX）":""));
      put("scalehead",official?"默认分数段":"定制分数段");
      const body=document.createDocumentFragment();
      for(let i=ranges.length-1;i>=0;i--){
        const r=ranges[i],lo=r.start,hi=r.end;
        const digits=lo.x!==hi.x&&fmt(lo.x)===fmt(hi.x)?6:3;
        let segment=(lo.included?"[":"(")+E.fixed(lo.x,digits)+", "+E.fixed(hi.x,digits)+(hi.included?"]":")");
        if(r.empty)segment="无可取分数";
        else if(lo.x===hi.x)segment="仅 "+fmt(lo.x);
        const tr=document.createElement("tr");
        for(const v of [r.name,segment,labels[i],counts[r.name]]){
          const td=document.createElement("td");td.textContent=v;tr.append(td);
        }
        body.append(tr);
      }
      el("bandrows").replaceChildren(body);
    }
    const marks=data.bands.ascending.slice().reverse();
    let selected="";
    const bandButtons=["",...marks].map(mark=>{
      const button=document.createElement("button");
      button.type="button";button.dataset.band=mark;
      const title=document.createElement("span"), count=document.createElement("span");
      title.textContent=mark||"全部";button.append(title,count);
      button.onclick=()=>{selected=mark;draw()};
      el("bandnav").append(button);
      return {button,count,mark};
    });
    function member(i,ti,rec) {
      const s=data.subjects[i],tr=document.createElement("tr");
      const lo=[1,5,11,17][ti],hi=lo+s[6][ti][0]-1, partial=hi<[4,10,16,20][ti];
      const span=partial?"（仅 "+lo+(hi===lo?"":"–"+hi)+" 级）":"";
      const name=s[1]+(s[3]==="subclass"?" · "+(classes.get(s[2])||s[2]):"")+span;
      const reading=r=>r.band+" · "+E.shown(r)+" · P"+E.fixed(r.p,1);
      const cells=[name,reading(standard[i].rows[ti]),reading(rec),
        (rec.net>0?"+":"")+E.fixed(rec.net,3),preview[i].env?"设定加权":"标准"];
      cells.forEach((v,col)=>{
        const cell=tr.insertCell();
        cell.className=["name","default-score","num","gain","env"][col];
        cell.textContent=v;
        if(col===0){
          cell.title=s[0]+" · "+s[5];
          const block=document.createElement("details"),cap=document.createElement("summary"),text=document.createElement("p");
          block.className="capability-note";cap.textContent="本阶关键能力";
          text.textContent=data.guides[i].capabilities[ti];
          block.append(cap,text,reviewLink(i,"完整评测与规则依据"));cell.append(block);
        }
        if(col!==1)return;
        const block=document.createElement("details"),cap=document.createElement("summary");
        cap.textContent="两批复核";block.append(cap);
        block.ontoggle=()=>{
          if(!block.open||block.childElementCount>1)return;
          const pair=s[8][ti],review=E.compareBatches(data,ti,pair);
          const note=document.createElement("div");
          note.textContent=review.category+" · "+s[7][ti];block.append(note);
          if(!pair)return;
          const fixed=document.createElement("div"),relative=document.createElement("div");
          fixed.textContent="固定 "+pair.map((x,j)=>E.fixed(x,3)+" "+review.fixed[j]).join(" → ");
          relative.textContent="同批 "+review.positions.map((x,j)=>"P"+E.fixed(x,1)+" "+review.relative[j]).join(" → ");
          block.append(fixed,relative);
        };
        cell.append(block);
      });
      return tr;
    }
    function drawInfluence(){
      if(!el("impact").open)return;
      const t=level();
      preview.impacts??=[];
      const {n,pairs,groups}=preview.impacts[t]??=E.dimensionInfluence(data,preview,t);
      put("impactscope","T"+(t+1)+" · "+n+" 个同书子职，"+pairs.toLocaleString("zh-CN")+" 对。保留当前配比和生涯环境，忽略下方名单筛选。");
      const body=document.createDocumentFragment();
      groups.forEach(({share,flips,newTies},g)=>{
        const tr=document.createElement("tr");
        for(const text of [titles[g],pct(weights[g]/100),share==null?"没有差异可分解":E.fixed(100*share,2)+"%",flips.toLocaleString("zh-CN")+" / "+newTies.toLocaleString("zh-CN")]){
          tr.insertCell().textContent=text;
        }
        body.append(tr);
      });
      el("impactrows").replaceChildren(body);
    }
    el("impact").ontoggle=drawInfluence;
    let overviewCache=null;
    function drawOverview(){
      const ti=level(),family=el("overviewfamily").value,groups=E.classOverview(data,preview,ti,family);
      put("overviewhint"," · T"+(ti+1)+" · "+groups.length+" 个职业，"+E.sum(groups.map(g=>g.count))+" 个子职");
      if(!el("classoverview").open)return;
      if(overviewCache?.preview===preview&&overviewCache.ti===ti&&overviewCache.family===family)return;
      const fragment=document.createDocumentFragment();
      const defaultsByClass=new Map(E.classOverview(data,standard,ti,family).map(g=>[g.name,g]));
      const customized=!preview.references[ti].standard;
      for(const g of groups){
        const card=document.createElement("article"),heading=document.createElement("h3"),score=document.createElement("p"),range=document.createElement("p");
        card.className="class-card";heading.textContent=(classes.get(g.name)||g.name)+" · "+g.count+" 个子职";
        score.className="class-score";score.textContent=(customized?"定制":"默认")+"中位数 "+E.fixed(g.middle,3);
        range.textContent="分数范围 "+E.fixed(g.low,3)+"–"+E.fixed(g.high,3);card.append(heading,score,range);
        if(customized){
          const d=defaultsByClass.get(g.name),p=document.createElement("p");p.className="fine";
          p.textContent="默认中位数 "+E.fixed(d.middle,3)+" · 范围 "+E.fixed(d.low,3)+"–"+E.fixed(d.high,3);card.append(p);
        }
        for(const [label,indices] of [["本组最低：",g.lowIndices],["本组最高：",g.highIndices]]){
          const p=document.createElement("p");p.className="fine";p.append(label);
          indices.forEach((i,j)=>{if(j)p.append("、");p.append(reviewLink(i,data.subjects[i][1]));});card.append(p);
        }
        const details=document.createElement("details"),summary=document.createElement("summary"),list=document.createElement("ul");
        summary.textContent="查看这 "+g.count+" 个子职";
        for(const i of g.members.slice().reverse()){
          const li=document.createElement("li");li.append(reviewLink(i,data.subjects[i][1])," · "+E.fixed(preview[i].rows[ti].val,3));list.append(li);
        }
        details.append(summary,list);card.append(details);
        const parent=classIndices.get(g.name);
        if(parent!==undefined){const p=document.createElement("p");p.className="fine";p.append(reviewLink(parent,"本职对照与各来源概览","带子职的职业概览"));card.append(p);}
        fragment.append(card);
      }
      if(!groups.length){const p=document.createElement("p");p.textContent="这个来源在本阶段没有已出版的子职成绩。";fragment.append(p);}
      el("classlist").replaceChildren(fragment);
      overviewCache={preview,ti,family};
    }
    el("classoverview").ontoggle=drawOverview;
    el("overviewfamily").onchange=drawOverview;
    function draw(){
      const ti=level(),kind=el("kind").value,family=el("family").value;
      drawBands(ti);drawInfluence();drawOverview();
      el("family").disabled=kind==="build";
      const search=el("query").value.trim().toLowerCase(), filter=el("batchfilter").value;
      const groups=new Map(marks.map(g=>[g,[]]));
      let total=0;
      data.subjects.forEach((s,i)=>{
        const rec=preview[i].rows[ti];
        if(!rec||s[3]!==kind||(kind!=="build"&&family&&(family==="@XPHB"?s[5]!=="XPHB":s[4]!==family)))return;
        if(search&&![...s.slice(0,6),classes.get(s[2])||""].join(" ").toLowerCase().includes(search))return;
        if(filter&&filter!==E.compareBatches(data,ti,s[8][ti]).category)return;
        groups.get(rec.band).push({i,rec});total++;
      });
      if(selected&&!groups.get(selected).length)selected="";
      for(const {button,count,mark} of bandButtons){
        const n=mark?groups.get(mark).length:total;
        count.textContent=n;
        button.disabled=Boolean(mark)&&!n;
        button.setAttribute("aria-pressed",String(selected===mark));
        button.setAttribute("aria-label",(mark?mark+" 档":"全部档位")+"，"+n+" 项");
      }
      const source=preview.references[ti].standard?"默认":"定制";
      const shown=selected?groups.get(selected).length:total;
      put("status",total?"按"+source+"档位分组 · "+(selected?selected+" 档 "+shown+" 项，共 "+total+" 项":"共 "+total+" 项"):"没有符合条件的角色");
      const table=el("results"),fragment=document.createDocumentFragment();
      for(const [mark,group] of groups){
        if(!group.length||(selected&&selected!==mark))continue;
        group.sort((a,b)=>b.rec.val-a.rec.val||b.rec.net-a.rec.net||a.i-b.i);
        const body=document.createElement("tbody"),header=document.createElement("th");
        body.dataset.band=mark;
        header.colSpan=5;header.scope="rowgroup";
        header.textContent=mark+" 档　"+group.length+" 项";
        body.insertRow().append(header);
        for(const {i,rec} of group)body.append(member(i,ti,rec));
        fragment.append(body);
      }
      table.replaceChildren(table.tHead,fragment);
      table.hidden=!total;
    }
    function recompute(){
      weights.forEach((w,i)=>{inputs[i].value=w;outputs[i].textContent=pct(w/100);inputs[i].setAttribute("aria-valuetext",pct(w/100));});
      el("party").value=mixed;el("mixout").textContent="混合队 "+mixed+"% ／ 固定诗人队 "+(100-mixed)+"%";
      el("party").setAttribute("aria-valuetext",el("mixout").textContent);
      describe();refreshItems();
      if(timer)cancelAnimationFrame(timer);
      timer=requestAnimationFrame(()=>{timer=0;preview=E.dimensionProject(data,weights.map(w=>w/100),mixed/100,E.dimensionAllTiers(data,shared));draw();});
    }
    titles.forEach((title,i)=>{
      const wrap=document.createElement("label"), cap=document.createElement("span");
      cap.className="lab";cap.append(title);const value=document.createElement("output");cap.append(value);
      const input=document.createElement("input");input.type="range";input.min=0;input.max=100;input.step=1;
      input.setAttribute("aria-label",title+"权重");input.addEventListener("input",()=>{
        editItems();active="custom";weights=E.dimensionShares(weights,i,Number(input.value),defaults);recompute();});
      wrap.append(cap,input);el("weights").append(wrap);inputs.push(input);outputs.push(value);
    });
    el("party").oninput=()=>{editItems();mixed=Number(el("party").value);recompute();};
    el("reset").onclick=()=>choose("default");
    ["tier","family","kind","batchfilter","query"].forEach(id=>{el(id).addEventListener(id==="query"?"input":"change",()=>{if(id==="tier")makeItems();draw();});});
    el("version").textContent="综合档位 "+data.scoreFormat+" · 数值版本 "+data.release+" · 官方参照 "+data.reference;
    el("message").hidden=true;el("app").hidden=false;makeItems();recompute();
  } catch(e) {
    el("message").textContent="页面未能读取内置成绩。请下载完整 HTML，并使用支持 gzip 解压的近期浏览器打开。";
    console.error(e);
  }
})();
