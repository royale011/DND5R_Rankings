(() => {
  'use strict';
  const by = k => document.getElementById('rally-' + k);
  const data = JSON.parse(by('data').textContent);
  const explain = {
    distress: '听到交锋、明确求援，或等到下一轮还没看到队友下来，就上楼查看。',
    quietCall: '只听到交锋时先看井口。听到明确求援，或等到下一轮还没看到队友下来，才上楼。',
    watch: '不依赖声音。等到下一轮还没看到队友下井，才上楼。',
    call: '取件人若在自己的回合结束前仍在上层就喊接应。听见交锋也上楼。人已经下井就不追上去。',
    sequential: '震动本身就是上楼的信号。若已看到取件人经过下层平台，就直接跟着撤。',
    wait: '第一轮不动。第二轮仍未看到队友经过下层平台就上楼，不提前根据井口动静判断。',
    pair: '两人都在上层，可以互相救治，也都可能遭到攻击。剩下的人先撤。',
    solo: '按单人取件重放。原定接应者在巨像外，无法隔空施救。'
  };
  function node(tag, text) {
    const el = document.createElement(tag);
    el.textContent = text;
    return el;
  }
  const n = value => value.toLocaleString('zh-CN');
  const fmt = x => (x > 0 ? '+' : '') + x.toFixed(2);
  function group(title, row) {
    const article = document.createElement('article');
    article.append(node('h3', title), node('p', '交付 ' + n(row.delivered) + ' 次，四人返回 ' + n(row.returned) + ' 次'));
    for (const [key, label] of [['lead', '原定取件人'], ['buddy', '原定接应者']]) {
      const box = document.createElement('div');
      const safe = row[key + 'Outside'], dead = row[key + 'Death'];
      box.append(node('b', label), node('strong', '脱险 ' + n(safe)), node('small', '死亡 ' + n(dead) + ' · 安危未决 ' + n(row.n-safe-dead)));
      article.append(box);
    }
    return article;
  }
  function estimate(title, entries) {
    const article = document.createElement('article');
    article.append(node('h3', title));
    entries.forEach(([value, lo, hi], i) => {
      const box = document.createElement('div');
      box.append(node('b', i ? '法师' : '诗人'), node('strong', fmt(value)), node('small', '不同配法 ' + fmt(lo) + ' 至 ' + fmt(hi)));
      article.append(box);
    });
    return article;
  }
  function render() {
    const current = data[['sample', 'mode', 'plan'].map(k => by(k).value).join('/')];
    const tag = by('policy').value, metric = by('metric').value, next = current[tag];
    const name = by('policy').selectedOptions[0].textContent;
    by('notice').textContent = explain[tag] + (['quietCall', 'distress'].includes(tag) ?
      ' 明确求援指取件人在自己的回合仍能发声，且生命值至多一半、攀爬失败或原地受阻。' : '');
    by('pair').replaceChildren(group('原队一起进去', current.together.team), group(name, next.team));
    by('scope').textContent = '只看原本能安排楼下接应的 ' + n(next.team.n) + ' 条记录。两边追踪相同的两个人。合看十一条配法和普通替补，同一个开场会重复使用。';
    by('net').replaceChildren(estimate('原队一起进去', current.together.point[metric]), estimate(name, next.point[metric]));
  }
  for (const k of ['mode','policy','plan','sample','metric']) by(k).addEventListener('change', render);
  render();
  if (location.hash === '#rally') by('box').open = true;
})();
