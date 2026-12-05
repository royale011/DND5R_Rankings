/* No requests, tracking, build service or remotely loaded libraries. */
(async function(){
  "use strict";
  const el=id=>document.getElementById(id), E=globalThis.WeightPreview;
  try {
    const binary=Uint8Array.from(atob(el("model").textContent.trim()),c=>c.charCodeAt(0));
    const stream=new Blob([binary]).stream().pipeThrough(new DecompressionStream("gzip"));
    const data=JSON.parse(await new Response(stream).text());
    const defaults=data.defaults.map(v=>Math.round(v*100));
    const titles=["冒险日","个人伤害","现场岗位","受控题"];
    const classes=new Map(data.subjects.filter(s=>s[3]==="base").map(s=>[s[2],s[1].replace(/总评$/,"")]));
    let weights=defaults.slice(),mixed=50,page=0,timer=0;
    const inputs=[], outputs=[], limit=40;
    const standard=E.project(data,data.defaults,.5);let preview=standard;
    function draw(){
      const ti=Number(el("tier").value), kind=el("kind").value, family=el("family").value;
      el("family").disabled=kind==="build";
      const search=el("query").value.trim().toLowerCase(), list=[];
      data.subjects.forEach((s,i)=>{
        const rec=preview[i].rows[ti];
        if(!rec||s[3]!==kind||(kind!=="build"&&family&&(family==="@XPHB"?s[5]!=="XPHB":s[4]!==family)))return;
        if(search&&![...s.slice(0,6),classes.get(s[2])||""].join(" ").toLowerCase().includes(search))return;
        list.push({i,rec});
      });
      list.sort((a,b)=>b.rec.val-a.rec.val||b.rec.net-a.rec.net||a.i-b.i);
      const pages=Math.max(1,Math.ceil(list.length/limit));
      page=Math.max(0,Math.min(page,pages-1));
      el("prev").disabled=page===0;el("next").disabled=page+1>=pages;
      el("status").textContent=list.length?"共 "+list.length+" 项 · 第 "+(page+1)+" / "+pages+" 页":"没有符合条件的角色";
      const body=document.createDocumentFragment();
      list.slice(page*limit,(page+1)*limit).forEach(({i,rec},j)=>{
        const s=data.subjects[i],tr=document.createElement("tr");
        const lo=[1,5,11,17][ti],hi=lo+s[6][ti][0]-1, partial=hi<[4,10,16,20][ti];
        const span=partial?"（仅 "+lo+(hi===lo?"":"–"+hi)+" 级）":"";
        const shownName=s[1]+(s[3]==="subclass"?" · "+(classes.get(s[2])||s[2]):"")+span;
        const p0="P"+E.fixed(standard[i].rows[ti].p,1), p1="P"+E.fixed(rec.p,1);
        const original=standard[i].rows[ti];
        const defaultBand=E.grade(data,ti,original.val,s[8][ti]);
        [page*limit+j+1,shownName,defaultBand+" · "+E.shown(original,data.scales[ti]),rec.band+" · "+E.shown(rec,data.scales[ti]),
         p0===p1?p1:p0+" → "+p1,preview[i].env?"设定加权":"标准"].forEach((v,col)=>{
          const cell=document.createElement("td");cell.textContent=v;
          if(col===1){cell.className="name";cell.title=s[0]+" · "+s[5];}
          if(col===2){
            const range=document.createElement("small");
            range.className="muted";
            range.textContent=s[7][ti];
            cell.append(document.createElement("br"),range);
          }
          if(col===3)cell.className="num";tr.append(cell);
        });
        body.append(tr);
      });
      el("results").replaceChildren(body);
    }
    function recompute(){
      weights.forEach((w,i)=>{inputs[i].value=w;outputs[i].textContent=w+"%";inputs[i].setAttribute("aria-valuetext",w+"%");});
      el("party").value=mixed;el("mixout").textContent="混合队 "+mixed+"% ／ 固定诗人队 "+(100-mixed)+"%";
      el("party").setAttribute("aria-valuetext",el("mixout").textContent);
      if(timer)cancelAnimationFrame(timer);
      timer=requestAnimationFrame(()=>{timer=0;preview=E.project(data,weights.map(w=>w/100),mixed/100);page=0;draw();});
    }
    titles.forEach((title,i)=>{
      const wrap=document.createElement("label"), cap=document.createElement("span");
      cap.className="lab";cap.append(title);const value=document.createElement("output");cap.append(value);
      const input=document.createElement("input");input.type="range";input.min=0;input.max=100;input.step=1;
      input.setAttribute("aria-label",title+"权重");input.addEventListener("input",()=>{
        weights=E.shares(weights,i,Number(input.value),defaults);recompute();});
      wrap.append(cap,input);el("weights").append(wrap);inputs.push(input);outputs.push(value);
    });
    el("party").oninput=()=>{mixed=Number(el("party").value);recompute();};
    el("reset").onclick=()=>{weights=defaults.slice();mixed=50;recompute();};
    ["tier","family","kind","query"].forEach(id=>{el(id).addEventListener(id==="query"?"input":"change",()=>{page=0;draw();});});
    el("prev").onclick=()=>{page--;draw();};el("next").onclick=()=>{page++;draw();};
    el("version").textContent="综合档位 "+data.scoreFormat+" · 数值版本 "+data.release+" · 官方参照 "+data.reference;
    el("message").hidden=true;el("app").hidden=false;recompute();
  } catch(e) {
    el("message").textContent="页面未能读取内置成绩。请下载完整 HTML，并使用支持 gzip 解压的近期浏览器打开。";
    console.error(e);
  }
})();
