// Conditional results only. These controls do not feed the public score model.
(() => {
  const by = id => document.getElementById('career-' + id);
  const rows = JSON.parse(by('data').textContent);
  const fmt = n => Math.abs(n)<0.005 ? '0.00' : (n>0?'+':'−') + Math.abs(n).toFixed(2);
  const lerp = (a,b,ratio) => a*ratio + b*(1-ratio);
  function draw() {
    const tier = by('tier').value, scope = by('party').value;
    const data = rows[tier+'/'+scope], stock = by('gear').value;
    const kits = data[stock], single = !kits.control;
    if(single) by('magic').value='original';
    const setting = by('magic').value;
    const manual = setting==='custom' && !single;
    const transition = setting.startsWith('change') && !single;
    by('magic').disabled=single;
    by('plan').disabled=single||transition;
    if(single||transition)by('plan').value='0';
    by('mixbox').hidden=!manual;
    by('gear-note').hidden=!single;
    const p=Number(by('portion').value)/100;
    by('label').textContent=Math.round(100*p)+'%';
    const ix=single||transition ? 0 : Number(by('plan').value);
    function result(column,prob=p) {
      if(transition)return kits[setting][column];
      if(single||setting==='original')return kits.support[column];
      if(setting==='control')return kits.control[column];
      return lerp((kits.support[column]+kits.reach[column])/2,
                  (kits.control[column]+kits.thorns[column])/2,prob);
    }
    const fixed=manual&&by('fixed').checked;
    const mine=fixed?kits.support[ix]:result(ix);
    const alts=[1,2,3].map(i=>result(i));
    const targets=[...alts,alts.reduce((a,b)=>a+b,0)/3];
    by('bow').textContent=fmt(mine-alts[0]);
    by('three').textContent=fmt(mine-targets[3]);
    by('mine').textContent=fmt(mine);
    const names=['长弓','刺剑与对决','短剑与弯刀','三种打法等权'];
    by('styles').replaceChildren(...targets.map((n,i)=>{
      const tr=document.createElement('tr');
      [names[i],fmt(n),fmt(mine-n)].forEach((s,j)=>{
        const td=document.createElement(j?'td':'th');
        if(!j)td.scope='row';
        td.textContent=s;tr.append(td);
      });
      return tr;
    }));
    const start=(fixed?mine:result(ix,0))-result(1,0);
    const end=(fixed?mine:result(ix,1))-result(1,1);
    by('point').textContent=transition ? (setting==='change3'?'两边都先选纠缠术，纯职 11 级、兼职 14 级取得第三击时才换。只在升级时调整。试算采用原决策。':'两边都先选纠缠术，5 级取得第二击时换。试算采用原决策。') : fixed ? '这组差值同时含有起源法术的选择差异。前五级尚未兼职，也可能出现分差。' : manual ?
      (start*end<0 ? '两条长弓路线在治愈真言占比约 '+(100*(-start)/(end-start)).toFixed(1)+'% 时持平。这个占比只用于检验敏感性。' :
       '在当前组合下，任意调整法术比例都不会使两条长弓路线的先后翻转。') :
      (tier==='1' ? '两条长弓路线前五级是同一张卡。早期分差可以来自打法选择。' :
       '原稿从 6 级起兼游侠。比较兼职收益时，优先看同起点长弓。');
    const book=data.books[by('school').value],share=Number(by('share').value);
    by('share-label').textContent=share+'%';
    const blend=lerp(book[1],book[0],share/100);
    by('weighted').textContent=fmt(blend);
    by('weight-change').textContent=fmt(blend-book[2]);
    by('naive').textContent=fmt(book[3]);
    by('book-note').textContent='混合路线 '+fmt(book[0])+'，侦察路线 '+fmt(book[1])+'。两种路线都保留各自的专长投入比例。右栏把当级不同配卡直接等权，供对照，不用于排名。';
    const mode=Number(by('duration').value);
    by('bard').textContent=fmt(data.bard[0][mode]-data.bard[1][mode]);
    by('au').textContent=fmt(data.bard[2][mode]-data.bard[1][mode]);
    by('effect').textContent=fmt(data.bard[0][2]-data.bard[0][1]);
    by('cost-note').textContent=mode===0?'沿用旧题中允许整段短休的安排。两条路线在 9 级及以前的普通选法相同。':
      '十分钟是额外设置的对照条件。恢复次数要在后续用得上，才可能改变交付。';
  }
  for (const k of ['tier','party','gear','magic','plan','duration','school']) by(k).addEventListener('change',draw);
  by('fixed').addEventListener('change',draw);
  by('share').addEventListener('input',draw);
  by('portion').addEventListener('input',draw);
  by('reset').addEventListener('click',()=>{
    for(const n of ['tier','party','gear','magic','plan','duration','school'])
      by(n).value=by(n).querySelector('[selected]').value;
    by('share').value='25';by('portion').value='50';by('fixed').checked=false;draw();
  });
  draw();
  if(location.hash==='#career')by('box').open=true;
})();
