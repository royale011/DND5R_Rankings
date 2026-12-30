(() => {
  const get = id => document.getElementById(id);
  const trials = JSON.parse(get('sign-data').textContent);
  const seat = get('sign-seat');
  const style = get('sign-style');
  const decimal = n => n.toFixed(2);
  const delta = n => (n > 0 ? '+' : '') + decimal(n);
  const text = (tag, value) => {
    const el = document.createElement(tag);
    el.textContent = value;
    return el;
  };
  function card(title, row) {
    const node = document.createElement('article');
    const {team, ref, net, own, peers} = row;
    node.append(
      text('b', title),
      text('strong', '任务净增 ' + delta(net) + ' 分'),
      text('p', '评测队 ' + decimal(team.score) + ' 分，替补队 ' + decimal(ref.score) + ' 分。'),
      text('p', '评测队停柱 ' + team.stops + ' 次，四人撤回 ' + team.home + ' 次，压制本体 ' + team.body + ' 次。'),
      text('p', '护盾术尝试 ' + team.shield + ' 次，实付 ' + team.spent + ' 个法术位。替补队尝试 ' + ref.shield + ' 次，实付 ' + ref.spent + ' 个。'),
      text('p', '与替补队相比，本人生还率 ' + delta(own) + ' 个百分点，队友平均 ' + delta(peers) + ' 个百分点。')
    );
    return node;
  }
  function render() {
    const {hit, announced} = trials[seat.value][style.value];
    const facts = {
      guard:'敌人看到挥剑命中后紧接着有人施法，先不反制。遇到其他符合条件的施法就出手。',
      first:'敌人看见符合条件的施法就反制，可能轮到真正威胁法柱的施法时已用掉反应。',
      triage:'敌人也会在挥剑后保留反应。若另有明显伤者和仍能行动的对手，它会猜这次是救人，可能猜错。'
    };
    get('sign-tactic').textContent = facts[style.value];
    get('sign-teams').replaceChildren(card('只报命中',hit),card('公开总值与重击',announced));
    const saved = hit.team.spent - announced.team.spent;
    const gap = announced.net - hit.net;
    const cost = saved === 0 ? '花费的法术位总数相同' :
      (saved > 0 ? '少用 ' : '多用 ') + Math.abs(saved) + ' 个法术位';
    get('sign-diff').textContent = '公布总值和重击后，128 场里评测队为护盾术' + cost +
      (gap === 0 ? '，任务净增不变。' : '，任务净增的变化为 ' + delta(gap) + ' 分。');
  }
  for (const control of [seat,style]) control.addEventListener('change',render);
  render();
})();
