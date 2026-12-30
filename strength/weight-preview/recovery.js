(() => {
  'use strict';
  const el = key => document.getElementById('recovery-' + key);
  const data = JSON.parse(el('data').textContent);
  const number = x => x.toLocaleString('zh-CN');
  const fmt = x => (x > 0 ? '+' : '') + x.toFixed(2);
  function element(tag, text) {
    const node = document.createElement(tag);
    node.textContent = text;
    return node;
  }
  function result(title, values) {
    const card = document.createElement('article');
    card.appendChild(element('h3', title));
    card.appendChild(element('p', '普通替补队 ' + values[0][1].toFixed(2) + '%'));
    values.forEach(([net, , mean, low, high], i) => {
      const row = document.createElement('div');
      row.append(element('b', (i ? '法师队 ' : '诗人队 ') + mean.toFixed(2) + '%'),
        element('strong', '净增 ' + fmt(net)), element('small', '不同配法的净增 ' + fmt(low) + ' 至 ' + fmt(high)));
      card.appendChild(row);
    });
    return card;
  }
  function render() {
    const scenario = ['sample', 'mode', 'plan'].map(k => el(k).value).join('/') + '/';
    const metric = el('metric').value;
    const chosen = data[scenario + el('choice').value];
    el('compare').replaceChildren(
      result('全员进去，能传送就尝试', data[scenario + 'together'][metric]),
      result(el('choice').selectedOptions[0].textContent, chosen[metric]));
    const v = chosen.entry;
    el('risk').textContent = v.people ?
      '共 ' + number(v.cases) + ' 次实际分路。其中取件者共 ' + number(v.people) +
      ' 人次。全员进去时，其中 ' + number(v.priorDead) + ' 人次死亡、' + number(v.priorSafe) +
      ' 人次脱险。分路后，' + number(v.nowDead) + ' 人次死亡、' + number(v.nowSafe) + ' 人次脱险。' :
      '这组条件下没有实际分路，全员一起行动。';
  }
  for (const field of ['sample', 'mode', 'plan', 'choice', 'metric']) el(field).addEventListener('change', render);
  render();
  if (location.hash === '#recovery') el('box').open = true;
})();
