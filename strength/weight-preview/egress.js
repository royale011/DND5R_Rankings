(() => {
  'use strict';
  const by = key => document.getElementById('egress-' + key);
  const data = JSON.parse(by('data').textContent);
  const options = ['sample', 'grid', 'plan', 'cue', 'next'];
  const rules = [['spare','避免借机攻击'], ['treated','立即下井'], ['wall','下井后让绳'], ['public','看行动顺序']];
  const change = (subject,n) => subject + (n===0?'不变':(n>0?'多':'少') + Math.abs(n) + ' 次');
  function render(){
    const row = data[options.map(k => by(k).value).join('/')];
    by('n').textContent = '以下各行都从同样的 ' + row.n + ' 次救治出发。合看十一条常规配法与普通替补。';
    by('results').replaceChildren(...rules.map(([key,label]) => {
      const line = document.createElement('tr');
      const name = document.createElement('th');
      name.scope = 'row';
      name.textContent = label;
      line.appendChild(name);
      row[key].forEach((value,j) => {
        const cell = document.createElement('td');
        cell.textContent = String(value);
        if (j===2) cell.className='num';
        line.appendChild(cell);
      });
      return line;
    }));
    by('delta').textContent = '改为有余力就立即下井，' +
      ['接应者脱险','取件人脱险','两人都脱险'].map((v,i)=>change(v,row.treated[i]-row.spare[i])).join('，')+'。';
  }
  options.forEach(k=>by(k).addEventListener('change',render));
  render();
  document.getElementById('show-egress').addEventListener('click',()=>{by('box').open=true;});
  if(location.hash==='#egress') by('box').open=true;
})();
