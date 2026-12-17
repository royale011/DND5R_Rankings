// This panel uses mission receipts only. It never mutates the published model.
(() => {
  'use strict';
  const el = (key) => document.getElementById('cove-' + key);
  const { groups, primary, scout, courier } = JSON.parse(el('data').textContent);
  const choices = {
    standard: [
      '常规合作',
      '听到约定信号、可辨的警报或交战声，或等到失约，才有出发依据。桌上公开的危险会影响是否动用法术位。',
    ],
    private: ['严格角色信息', '听到异常也会去查看。只凭角色自己的消息决定是否紧急传送或隐形深入。'],
    open: ['宽松合作', '桌上已经公开发生岗哨冲突，即可提前前往会合点。没有人能凭空知道伤者的位置。'],
    extended: [
      '动态挑战',
      '预先选定要展开这场戏。向导一次藏好、一次开锁并安静带回宝石后，守卫只要有机会搜索并看见猫头鹰经过，就会示警。',
    ],
    careful: ['谨慎接应', '和常规组一样判断何时出发。先观察会合点里侧，没看到人就折返，避免盲目深入。'],
    bold: ['积极接应', '有出发依据就尽快赶去。即使没有掩护也愿意继续沿路找人，搜到约定的远端就退。'],
  };
  const fields = ['team', 'role', 'plan', 'sample', 'grid'];
  const put = (id, text) => {
    el(id).textContent = text;
  };
  const sign = (n) => (n > 0 ? '+' + n : String(n));
  let active = 'standard';
  el('grid').value = primary;
  const buttons = Object.entries(choices).map(([key, [name]]) => {
    const b = document.createElement('button');
    b.type = 'button';
    b.textContent = name;
    b.value = key;
    b.addEventListener('click', () => {
      active = key;
      draw();
    });
    el('picks').append(b);
    return b;
  });
  function displayStats(id, values) {
    el(id).replaceChildren(
      ...values.map(([label, value]) => {
        const box = document.createElement('span');
        const n = document.createElement('b');
        n.textContent = value;
        box.append(label, n);
        return box;
      }),
    );
  }
  function showScout(key, fixed) {
    const r = scout[key];
    displayStats('outcomes', [
      ['进到 B12', r.entered + ' / 64'],
      ['在深处倒下', r.down + ' 次'],
      ['带回方位', r.reported + ' / 64'],
    ]);
    put(
      'calls',
      '侦察者额外变形 ' +
        r.refresh +
        ' 次，呼救 ' +
        r.called +
        ' 次。岸上听到 ' +
        r.heard +
        ' 次，另有 ' +
        r.vaultOnly +
        ' 次传到 B6 岗哨却没传到岸上。队友提前出发 ' +
        r.early +
        ' 次。',
    );
    put(
      'quiet',
      '只把洞内呼救改成保持安静，岗哨遇警从 ' +
        r.alert +
        ' 次变为 ' +
        r.quietAlert +
        ' 次，带回方位 ' +
        r.quietReport +
        ' 次' +
        (fixed ? '，装回两颗 ' + r.quiet + ' 次。' : '。'),
    );
    put(
      'aid',
      '岗哨接应中，侦察者和接应者合计 ' +
        r.lostAtPost +
        ' 人次未回岸，其中确认死亡 ' +
        r.postDeaths +
        ' 人次。接应用了 ' +
        r.slots +
        ' 个法术位。',
    );
    put(
      'result',
      fixed
        ? '最终装回两颗宝石 ' +
            r.ordinary +
            ' 次，替补队 ' +
            r.reference +
            ' 次，净增 ' +
            sign(r.net) +
            ' 次。'
        : '本组让侦察者先回来报告，下面另测这次就把宝石带走的做法。',
    );
    el('courier').hidden = fixed;
    el('scene').replaceChildren();
    if (fixed) return;
    for (const [id, title] of [
      ['search', '花一个动作辨认'],
      ['match', '凭样品直接认出'],
    ]) {
      const x = courier[key][id];
      const panel = document.createElement('article');
      const name = document.createElement('b');
      name.textContent = title;
      const answer = document.createElement('strong');
      answer.textContent = '装回两颗 ' + x.installed + ' / 64';
      const log = document.createElement('p');
      log.textContent =
        '第一颗回岸 ' +
        x.first +
        ' 次，抵达龙巢 ' +
        x.arrived +
        ' 次，拿到第二颗 ' +
        x.took +
        ' 次，带回岸上 ' +
        x.atCove +
        ' 次。';
      const ref = document.createElement('p');
      ref.textContent = '替补队由向导送回 ' + x.guide + ' 次，护卫送回 ' + x.guard + ' 次。';
      panel.append(name, answer, log, ref);
      el('scene').append(panel);
    }
  }
  function draw() {
    const [team, role, plan, sample, grid] = fields.map((id) => el(id).value);
    const group = groups[[grid, sample, team, role, plan].join('/')];
    const fixed = team === 'fixed';
    const goal = fixed ? '装回两颗' : '带回第一颗';
    const row = group[active];
    put('goal', goal);
    put(
      'mission',
      fixed
        ? '固定队有诗人接应。换成普通替补后，由诗人亲自侦察、护卫接应。比较两颗宝石装回风向标的次数。'
        : '混合队由护卫接应。换成普通替补后，全队没有任意门。接应、直接取物分别测量。',
    );
    showScout([grid, sample, team, role, plan].join('/'), fixed);
    el('archive').hidden = grid !== 'square';
    el('revision').hidden = grid === 'square';
    if (el('archive').hidden) return;
    put('selection', choices[active][0] + ' · ' + (sample === 'check' ? '新开场复核' : '原有开场'));
    put('meaning', choices[active][1]);
    const values = [
      [goal, row.own + ' / 64'],
      ['与替补相比', sign(row.net) + ' 次'],
      ['净增变化', sign(row.shift) + ' 次'],
    ];
    displayStats('stats', values);
    put(
      'change',
      '评测队在岗哨遇警 ' +
        row.alert +
        ' 次，队友出发 ' +
        row.left +
        ' 次。侦察者有 ' +
        row.lost +
        ' 人次、接应者有 ' +
        row.risk +
        ' 人次未能安全回岸。' +
        (fixed ? '后续重新给向导施放隐形术 ' + row.renewed + ' 次。' : ''),
    );
    const note =
      active === 'standard'
        ? '这是试验的比较基准。'
        : '与常规合作比较，评测队有 ' + row.different + ' 个开场的行动时间、消耗或结果发生变化。';
    put('effect', note + '本组有 ' + row.information + ' 次带回了可用的入口方位或记忆。');
    put(
      'limit',
      '另有 ' +
        row.deepDown +
        ' 次侦察者在 B12 倒下，后续救援待测。所有开场都保留在分母中。本页只比较已接通的路线，不能据此推算整日分数。',
    );
    el('compare').tBodies[0].replaceChildren(
      ...buttons.map((b) => {
        const a = group[b.value];
        const tr = document.createElement('tr');
        b.setAttribute('aria-pressed', String(b.value === active));
        tr.toggleAttribute('data-active', b.value === active);
        const name = document.createElement('th');
        name.scope = 'row';
        name.className = 'name';
        name.textContent = b.textContent;
        tr.append(name);
        for (const value of [a.own, a.reference, sign(a.net), a.left, a.lost + a.risk, a.died, a.paid]) {
          const cell = tr.insertCell();
          cell.textContent = value;
        }
        return tr;
      }),
    );
  }
  for (const field of fields) el(field).addEventListener('change', draw);
  draw();
})();
