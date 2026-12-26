// Independent paired observations, outside the score model.
(() => {
  const by = name => document.getElementById('choice-' + name);
  const data = JSON.parse(by('data').textContent);
  const fmt = x => Math.abs(x) < .005 ? '0.00' : (x < 0 ? '−' : '+') + Math.abs(x).toFixed(2);
  const item = (tag, value, className) => {
    const node = document.createElement(tag);
    if(value !== undefined) node.textContent = value;
    if(className) node.className = className;
    return node;
  };
  const roles = {Bard:'诗人', Wizard:'法师'};
  function list(el, values, initial) {
    const saved = el.value;
    el.replaceChildren(...values.map(([key,text]) => new Option(text, key)));
    el.value = initial ?? (values.some(p=>p[0]===saved) ? saved : values[0][0]);
  }
  function draw() {
    const target = by('target').value;
    const legacy = target === 'tier' || target === 'level';
    const station = target === 'station';
    const step = by('level').value;
    const state = by('condition').value;
    const grid = by('grid').value;
    const address = legacy ? [target, step, state] :
      station ? [target,state,grid] : ['resume',target,by('policy').value,state,grid];
    const record = data.panels[address.join('/')];
    if (!record) throw Error('Missing path evidence');
    by('scope').textContent = legacy ?
      '每级五个冒险日，两种队伍各两批。阶段值先沿每条成长路线跑完相应等级。旧程序尚未覆盖睡眠术等法术的全部用法。' :
      station ? '各路线 1,716 场。从山路到税站，要求实际结盟并交付传讯石。完成次数少，微小差距需谨慎解读。' :
      '各路线 1,716 场。已定位兰德罗、得到预警，从下层进入。带件返回要求把两块碎片带过椭圆门。即使幸存者完成任务，遇难队员也仍按死亡记录。';
    const bounds=[record.Bard,record.Wizard];
    const low=Math.min(...bounds.map(z=>z[1])), high=Math.max(...bounds.map(z=>z[2]));
    const margin=Math.max(.05,(high-low)*.07);
    const pos = v=> 100*(v-low+margin)/(high-low+2*margin)+'%';
    const chart=by('plot');
    const header=item('div',undefined,'choice-line choice-caption');
    const axis=item('div',undefined,'choice-scale');
    axis.append(item('span',fmt(low-margin)),item('span',fmt(high+margin)));
    header.append(item('span','本职'),item('span','默认值'),axis,item('span','常规配法范围','choice-extent'));
    chart.replaceChildren(header);
    for(const [key,name] of Object.entries(roles)){
      const [point,a,b]=record[key];
      const row=item('div',undefined,'choice-line');
      const track=item('div',undefined,'choice-track');
      track.setAttribute('aria-hidden','true');
      const line=item('span'),dot=item('b');
      line.style.left=pos(a);
      line.style.width=100*(b-a)/(high-low+2*margin)+'%';
      dot.style.left=pos(point);
      track.append(line,dot);
      const ext=item('span',fmt(a)+' 至 '+fmt(b),'choice-extent');
      ext.setAttribute('aria-label','常规配法范围 '+ext.textContent);
      row.append(item('b',name),item('strong',fmt(point)),track,ext);
      chart.append(row);
    }
    const [gap,left,right]=record.difference;
    const trend=left < -1e-9 && right > 1e-9 ? '更换常规配法可以交换先后。' :
      Math.abs(left)<1e-9 || Math.abs(right)<1e-9 ? '部分配法同分。' : '本组配法下先后相同。';
    by('conclusion').textContent='诗人减法师，默认相差 '+fmt(gap)+' 个百分点。逐条配法比较，从 '+fmt(left)+' 到 '+fmt(right)+'。'+trend;
    by('rows').replaceChildren(...data.cards.map(([id,style,spell,weight])=>{
      const tr=item('tr');
      const name=item('th',roles[id.split('/')[0]]+' · '+style);
      name.scope='row';
      tr.append(name,item('td',spell),item('td',weight),item('td',fmt(record.paths[id])));
      return tr;
    }));
  }
  function setCondition(reset) {
    const key=by('target').value;
    const legacy=['level','tier'].includes(key);
    const station=key==='station';
    by('policy-field').hidden=legacy||station;
    by('grid-field').hidden=legacy;
    by('level-field').hidden=!legacy;
    by('condition-label').textContent=legacy?'独立开场':station?'任务条件':'战后决定';
    if(legacy && reset)list(by('level'),key==='tier'?
      [['1','T1 · 1–4 级'],['2','T2 · 5–10 级'],['3','T3 · 11–16 级'],['4','T4 · 17–20 级']]:
      Array.from({length:20},(_,i)=>[String(i+1),(i+1)+' 级']),key==='tier'?'2':'13');
    const sets=[['confirm','复测 · 每批 1,024 次'],['first','首测 · 每批 256 次']];
    if(data.panels[[key,by('level').value,'large'].join('/')])sets.push(['large','加测 · 每批 4,096 次']);
    list(by('condition'),legacy?sets:station?[['ordinary','常规'],['ten','允许十分钟整备'],['ruby','提供一份红宝石粉']]:
      [['now','清场后四人须能行动'],['wait','可以等稳定的伤员苏醒'],['continue','允许幸存者继续']],reset?
      (legacy?'confirm':station?'ordinary':'continue'):null);
    draw();
  }
  by('target').addEventListener('change',()=>setCondition(true));
  by('level').addEventListener('change',()=>setCondition(false));
  for(const key of ['condition','grid','policy'])by(key).addEventListener('change',draw);
  setCondition(true);
  if(location.hash==='#choices')by('box').open=true;
})();
