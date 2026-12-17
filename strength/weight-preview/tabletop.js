// This panel uses mission receipts only. It never mutates the published model.
(() => {
  'use strict';
  const el = (key) => document.getElementById('cove-' + key);
  const { groups, primary, scout, courier, recognition, threshold, placement, retry } = JSON.parse(el('data').textContent);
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
  function showPlans(key, fixed) {
    const rows = recognition[key];
    const section = el('plans');
    section.replaceChildren();
    function card(title, row, detail, compared) {
      const article = document.createElement('article');
      for (const [tag, text] of [
        ['b', title],
        ['strong', '装回两颗 ' + row.installed + ' / 64'],
        ['p', detail],
        ['p', compared],
      ]) {
        const item = document.createElement(tag);
        item.textContent = text;
        article.append(item);
      }
      section.append(article);
    }
    if (fixed) {
      put('observation', '固定队 · 让法师之手拿，还是让向导走过去？');
      put('condition', '第一颗已经见过。下面先让诗人花一个动作比对宝石。若一眼就能认出，另列同一路线的结果。');
      for (const [route, title] of [['hand', '诗人施放法师之手'], ['walk', '隐形的向导步行取物']]) {
        const x = rows[route + '-compare'];
        const quick = rows[route + '-obvious'];
        card(title, x,
          '抵达龙巢 ' + x.entered + ' 次。替补队装回 ' + x.reference + ' 次，净增 ' + sign(x.net) + ' 次。',
          '直接认出时，本队装回 ' + quick.installed + ' 次，替补队 ' + quick.reference + ' 次。');
      }
      return;
    }
    put('observation', '混合队 · 在龙巢受伤以后，怎样把宝石带回去？');
    put('condition', '两条路线都花一个动作辨认。和上方花动作后直接用爪子取物的同一批开场对照。');
    const prior = courier[key].search;
    for (const [id, title] of [['aware', '爪取，按实际伤势决定是否再变形'], ['hands', '落地变回人形，收好再起飞']]) {
      const x = rows[id];
      const change = x.gained || x.lost
        ? '原先没装回、这次装回的有 ' + x.gained + ' 次，反过来有 ' + x.lost + ' 次。'
        : '每个开场的交付结果都和原来相同。';
      card(title, x,
        '拿到第二颗 ' + x.took + ' 次，带回岸上 ' + x.atCove + ' 次。共用掉 ' + x.shapeUses + ' 次荒野形态。' + change,
        '替补队派向导装回 ' + prior.guide + ' 次，派护卫装回 ' + prior.guard + ' 次。');
    }
  }
  function showThreshold(key, fixed) {
    el('timing').hidden = fixed;
    const panel = el('pace');
    panel.replaceChildren();
    if (fixed) return;
    const set = threshold[key];
    const base = set.through;
    const ft = key.startsWith('square/') ? 40 : 15;
    put('crossing', '同样的 64 个开场，有 ' + base.arrived + ' 次抵达龙巢。直接飞进去时还剩 ' + ft +
      ' 尺移动，装回两颗宝石 ' + base.installed + ' 次。在入口前停一格，等到自己下回合再进，还剩 55 尺。');
    for (const [id, name] of [['wait', '停一轮，进去后比对'], ['edge', '等候时先比对露出的宝石']]) {
      const regular = set[id];
      const paired = set['paired-' + id];
      const item = document.createElement('article');
      for (const [tag, value] of [
        ['b', name],
        ['strong', '装回两颗 ' + regular.installed + ' / 64'],
        ['p', '进门当回合拿到 ' + regular.firstWindow + ' 次，其中赶在敌人回应前带回入口 ' +
              regular.reachedBeforeReply + ' 次。'],
        ['p', '额外一轮单独掷骰时，装回 ' + paired.installed + ' 次。'],
        ['p', '同样选择进门时机，替补队派向导装回 ' + regular.guide + ' 次，派护卫装回 ' + regular.guard + ' 次。'],
      ]) {
        const node = document.createElement(tag);
        node.textContent = value;
        item.append(node);
      }
      panel.append(item);
    }
  }
  function showPlacement(key, fixed) {
    el('spot').hidden = fixed;
    const panel = el('positions');
    panel.replaceChildren();
    if (fixed) return;
    const cases = placement[key];
    const first = cases.center;
    put('look', '同样的 64 个开场，有 ' + first.arrived + ' 次到达入口前。' +
      (key.startsWith('square/') ? '余下 45 尺，直接前进，到能看清处再比对。' :
        '余下 25 尺，先花动作查看。没看清也要用掉动作，下回合再靠近比对。') +
      '格心是主要条件。角色事前不知道宝石在格子里的位置。');
    put('cutoff', first.limited
      ? '旧对照在去程两次没藏好后停止观察，共 ' + first.limited + ' 次。继续尝试的结果见上方。'
      : '这批开场没有在去程触及两次躲藏的观察上限。');
    for (const [id, title] of [['center','格心'], ['edge','靠近能看见的一角'], ['in','格心 · 月光飞步到宝堆'], ['out','格心 · 取到后用月光飞步']]) {
      const x = cases[id];
      if (!x) continue;
      const card = document.createElement('article');
      const count = x.jump ? '用月光飞步 ' + x.jump + ' 次。' : '';
      for (const [tag, copy] of [
        ['b', title],
        ['strong', '装回两颗 ' + x.timed + ' / 64'],
        ['p', '提前查看 ' + x.early + ' 次，没看清 ' + x.miss + ' 次。' + count + '返程两次没藏好的有 ' + x.outside + ' 次。'],
        ['p', '哨兵发现猫头鹰 ' + x.noticed + ' 次。若看清爪中物就报警，装回 ' + x.watched + ' 次，倒地从 ' + x.timedDown + ' 次变为 ' + x.watchedDown + ' 次。'],
      ]) {
        const node = document.createElement(tag);
        node.textContent = copy;
        card.append(node);
      }
      panel.append(card);
    }
  }
  function reportCard(panel, title, result, ...lines) {
    const item=document.createElement('article');
    for (const [tag, text] of [['b', title], ['strong', result], ...lines.map(s=>['p',s])]) {
      const node=document.createElement(tag);
      node.textContent=text;
      item.append(node);
    }
    panel.append(item);
  }
  function showRetry(path, fixed) {
    const sets=retry.cove[path];
    const board=el('patience');
    board.replaceChildren();
    for (const [label,title] of [['usual','有时间就继续'],['short','最多试两次']]) {
      const x=sets.base[label];
      const parts=['带回第一颗 '+x.first+' 次，进入龙巢 '+x.reached+' 次。'];
      if(sets.step) parts.push('允许月光飞步时，装回 '+sets.step[label].afterRelay+' 次。');
      parts.push('去程和返程重试躲藏合计用了 '+x.extraSeconds+' 秒。');
      reportCard(board,title,'装回两颗 '+x.afterRelay+' / 64',...parts);
    }
    const a=sets.base.usual,b=sets.base.short;
    const ref=fixed ? '由诗人侦察的替补队分别装回 '+a.ref[0]+' 和 '+b.ref[0]+' 次。'
      : '替补队派向导时分别装回 '+a.ref[0]+' 和 '+b.ref[0]+' 次，派护卫时分别装回 '+a.ref[1]+' 和 '+b.ref[1]+' 次。';
    put('standin','去程有 '+a.fork+' 次需要第三次尝试。按常规组、短耐心组的顺序，'+ref);
  }

  function workshop() {
    const pick=id=>document.getElementById('work-'+id);
    const policy=pick('limit').value;
    const teams=retry.shop[policy][pick('room').value];
    const board=pick('teams');
    board.replaceChildren();
    pick('plan').textContent=policy==='usual'
      ? '前三轮自己停柱后等下回合再走。第四轮施法后就走。'
      : '听到柱子停响，能动就走。第四轮是最后的施法机会。'+
        (policy==='move-wounded'?'每人首次仍能尝试，之后只在生命值高于上限一半时重试。':'');
    for(const [k,name]of [['cleric','牧师队'],['ref','普通替补队']]){
      const x=teams[k];
      const detail='停柱 '+x.disabled+' 次，限制本体 '+x.mage+' 次。';
      const move='四人按时撤出 '+x.moved+' 次'+(x.proof?'，另证实有退路 '+x.proof+' 次。':'。');
      reportCard(board,name,(x.points/x.n).toFixed(2)+' 分',detail,move,
        '共 '+x.n+' 条路线，队员死亡 '+x.dead+' 人次，解除魔法实付 '+x.slots+' 个法术位。');
    }
    if(pick('room').value==='apart')pick('plan').textContent += ' 这一组由 11c 的游荡者负责攻击本体。牧师在这里没有参与停柱，其他分工尚待验证。';
    const diff=teams.cleric.points/teams.cleric.n-teams.ref.points/teams.ref.n;
    pick('diff').textContent='在这组条件下，牧师队相对替补队的任务均分差为 '+(diff>0?'+':'')+diff.toFixed(2)+' 分。';
  }
  for(const name of ['work-room','work-limit']) document.getElementById(name).addEventListener('change',workshop);
  workshop();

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
    const path = [grid, sample, team, role, plan].join('/');
    showRetry(path, fixed);
    showScout(path, fixed);
    showPlans(path, fixed);
    showPlacement(path, fixed);
    showThreshold(path, fixed);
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
