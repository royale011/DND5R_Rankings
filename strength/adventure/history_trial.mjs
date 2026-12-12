// Bounded 6.2 referee on the parent party, turns, cast IO, inventory and clock.
import {perform as civilPerform, routes as civilRoutes} from './controlled_civil.mjs';
import {chooseHistory} from './history_trial_policy.mjs';

const PROJECT = 'project:controlled-history-v1';
const CONTACT = 'Contact Other Plane', PATRON = 'Contact Patron', LEGEND = 'Legend Lore';
const SCROLL = 'Spell Scroll (Level 5)', scrollKey = 'history-scroll', fundsKey = 'history-funds';
const buyer = 'Wizard', vendor = 'keeper', recipient = 'registrar';
const key = name => 'history:' + name;
const uid = row => `${row.name}|${row.source}`;
const gaps = {
  3:'限门址物证、亲取证词和指定异界来源；未覆盖通神术、问道自然、跨任务解除本术失能或其他授法。',
  4:'限历史物证与可购通晓传奇卷轴；不等同回望术，未测材料施法、远程报送或同日两地。',
};
const result = (tier, observed, why, attempt = 'performed') => ({observed, why, attempt, gap:gaps[tier]});

function market(rule) {
  const spell = rule(key(LEGEND)), scroll = rule(key(SCROLL)), value = rule(key('Scroll value'));
  const costs = rule('Scribing Spell Scrolls').row.entries.find(e => e.caption === 'Spell Scroll Costs');
  const price = costs.rows.find(([rank]) => rank.endsWith(`|level=${spell.row.level}}`))?.[2];
  if (!price || !value.row.entries.some(e => e.footnotes?.some(s => s.includes('double what it costs to scribe'))) ||
      scroll.row.spellScrollLevel !== spell.row.level) throw Error('unreviewed history scroll price or print');
  const gp = 2 * Number(price.replace(/[^0-9]/g, ''));
  return {spell, scroll, value, gp};
}

// City-market fixture, not a standard reward or an addition to normal wealth.
export function equipment(rule, {kit, level}) {
  if (!kit || level < 17) return [];
  const {spell, scroll, gp} = market(rule);
  return [
    {id:'exp:' + scrollKey, kind:'spell-scroll', holder:vendor, uid:uid(scroll.row),
      label:SCROLL + ': ' + LEGEND, spellUid:uid(spell.row), scrollLevel:scroll.row.spellScrollLevel,
      sourceRef:scroll.ref, valueCp:gp * 100},
    {id:'exp:' + fundsKey, kind:'gold', holder:buyer, sourceRef:PROJECT,
      label:'档案采购专款', valueCp:100, quantity:gp},
  ];
}

// Separate memories per person and incident in the same world; nothing is
// pre-installed on a PC and no report from a different incident counts.
const histories = new WeakMap();
function scene(w, tier) {
  const journal = histories.get(w) ?? {serial:0, people:new Map()};
  histories.set(w, journal);
  const id = w.subject, serial = ++journal.serial, base = w.s(id).x;
  const hard = w.variant === 'structural', gate = tier === 3;
  const values = gate ? ['东门','北门','西门'] : ['铜闸','铁闸','石闸'];
  const name = gate ? '灰桥开门事件' : '星钟塔落锁事件';
  const site = gate ? '灰桥' : '星钟塔';
  const field = gate ? '开启的位面门址' : '先行落下的闸门';
  const index = w.dice.die(values.length)-1;
  const event = {name, site, field, value:values[index]};
  const evidence = {x:base+24, trace: gate && hard
    ? {name:'灰桥演练', site, field, value:values[(index+1)%values.length]} : {...event},
    skill:gate ? 'Arcana' : 'Investigation', dc:gate ? 14 : 16};
  const interviewDesk = base+42, marketDesk = base+12, reportDesk = base+65;
  const witness = 'history:watcher', informant = 'history:collector';
  const patron = 'history:other-side-watcher', planarSage = 'history:planar-sage';
  // Smoke spoils the T3 public imprint and exterior sight lines. The inside
  // witness still sees, but must file at a different desk that the collector
  // cannot hear from. T4 has physical marks, but only public major lore is in
  // the legendary account; in the structural case the registrar is absent.
  const registrar = {x:reportDesk, present:gate || !hard};
  const lore = gate ? null : {famousSite:site, records:hard
    ? [{name:'星钟塔建成', site, field:'建筑用途', value:'港务报时'}] : [{...event}]};

  function remember(who, fact, {via, from, source}) {
    if (!journal.people.has(who)) journal.people.set(who, new Map());
    const record = Object.freeze({...fact, via, from, source, learnedAt:w.at(), serial});
    journal.people.get(who).set(serial, record);
    w.emit('history-learned', {who, ...record});
  }
  const recall = who => journal.people.get(who)?.get(serial);
  const matching = fact => fact?.site === site && fact.name === name && fact.field === field;
  function transfer(from, to, via, source=PROJECT) {
    const record = recall(from);
    if (!matching(record)) return false;
    const {site, name, field, value} = record;
    remember(to, {site, name, field, value}, {via, from, source});
    return true;
  }
  const turn = fn => w.round({[id]:fn});
  const near = x => Math.abs(w.s(id).x-x) <= 5;
  const use = (name, details) => w.useMain(id, name, details);
  const speak = () => w.member(id).io.snapshot().state.inventory.canSpeak;
  function visit(x, fn) {
    while (w.able(id)) {
      const from = w.s(id).x;
      let acted = false;
      turn(() => {
        if (!near(x)) w.walk(id, x-Math.sign(x-w.s(id).x)*5);
        if (near(x)) {acted = true; fn();}
      });
      if (acted) return true;
      if (from === w.s(id).x) break;
    }
    return false;
  }
  function study() {
    const source = w.rule(key('Study')).ref, object = site+'现场记录';
    return visit(evidence.x, () => {
      if (!use('Study', {object, source}) || !w.rollCheck(id, evidence.skill, 3, evidence.dc, name)) return;
      const trace = evidence.trace;
      w.emit('history-evidence', {id, object, traceName:trace.name, relevant:matching(trace)});
      if (matching(trace)) remember(id, trace, {via:'物证', from:object, source});
    });
  }
  function deposit() {
    // Retrospective world state: only the actual observers have memories.
    // Their testimony is then given (or missed) in the current clock.
    for (const who of hard ? [witness] : [witness, patron, planarSage])
      remember(who, event, {via:'开门时在视线内亲历', from:site, source:PROJECT});
    w.round({}, () => {
      const speakerX = interviewDesk + (hard ? 60 : 0), listenerX = interviewDesk;
      const heard = Math.abs(speakerX-listenerX) <= 5;
      const received = heard && transfer(witness, informant, '当面亲取证词');
      w.emit('history-deposition', {from:witness, to:informant, speakerX, listenerX, heard, received});
    });
  }
  function interview() {
    const source = w.rule(key('Influence')).ref;
    return visit(interviewDesk, () => {
      if (!speak() || !use('Influence', {target:informant, request:name+'的亲听证词', source})) return;
      const received = transfer(informant, id, '问询已接证词者', source);
      w.emit('history-interview', {id, from:informant, willing:true, received});
    });
  }
  function report() {
    let attempted = false;
    visit(registrar.x, () => {
      if (!speak() || !use('report', {recipient, event:name, field})) return;
      attempted = true;
      const received = registrar.present && transfer(id, recipient, '当面口述交付');
      w.emit('history-delivery', {id, to:recipient, event:name, field, received});
    });
    return {attempted, correct:recall(recipient)?.value === event.value};
  }
  return {w, id, name, site, field, values, evidence, interviewDesk, marketDesk, reportDesk, lore, patron, planarSage,
    matching, remember, recall, transfer, turn, use, visit, speak, deposit, study, interview, report};
}

const matches = (ref, rule) => ref && `${ref.path}#${ref.pointer}` === rule.ref && ref.sha256 === rule.documentSha256;
function patronGrant(c) {
  const {w,id} = c, a = w.actor(id), feature = w.rule(key(PATRON));
  if (a.p.cls !== feature.row.className || a.p.level < feature.row.level || !a.prepared.has(CONTACT)) return null;
  return w.member(id).sourceInventory.find(g => g.resource === CONTACT && g.basis === 'always' &&
    matches(g.ruleRef, feature) && matches(g.printRef, w.rule(key(CONTACT))));
}
const useKey = key(PATRON);
const patronReady = c => !!patronGrant(c) && !c.w.actor(c.id).used.has(useKey) && c.speak();
function contactQuote(c, route) {
  const rule = c.w.rule(key(CONTACT));
  return c.w.options(c.id, CONTACT, route).find(q => q.ticket.cost.channel === 'exclusive' &&
    matches(q.ticket.cost.printRef, rule));
}
const secondsFor = row => row.time[0].number * ({minute:60, hour:3600}[row.time[0].unit]);
function longCast(c, {spell, route, duration, ready, pay}) {
  const {w,id} = c, a = w.actor(id), readyNow = () => w.able(id) && ready();
  if (a.con || !readyNow()) return 'unavailable'; // policy preserves existing concentration
  if (!Number.isInteger(duration/6) || duration < 60) throw Error('unreviewed history cast time');
  const marker = `${PROJECT}:casting:${spell}`, start = w.at();
  const source = w.rule('Longer Casting Times').ref;
  let paid = false;
  try {
    for (let i=0; i<duration/6; i++) {
      let worked = false;
      c.turn(() => {
        if (!readyNow() || (i ? a.con !== marker : !!a.con)) return;
        if (!c.use('Magic: history casting', {spell, route, source})) return;
        if (!i) a.con = marker;
        worked = true;
        if (i+1 === duration/6) paid = !!pay();
      });
      if (!worked) break;
    }
  } finally {
    if (a.con === marker) a.con = '';
  }
  w.emit('history-cast', {id, spell, route, started:start, completed:paid, elapsed:w.at()-start});
  return paid ? 'cast' : 'interrupted';
}

function contact(c, route) {
  const {w,id} = c, rule = w.rule(key(CONTACT)), patron = route === 'patron';
  const ordinary = route === 'contact-slot' ? 'slot' : 'ritual';
  const grant = patron ? patronGrant(c) : null;
  const initial = patron ? null : contactQuote(c, ordinary);
  if (patron ? !grant : !initial) return 'unavailable';
  const duration = patron ? secondsFor(rule.row) : initial.ticket.cost.duration;
  const outcome = longCast(c, {spell:CONTACT, route, duration,
    ready:() => patron ? patronReady(c) : c.speak(),
    pay() {
      if (patron) {
        if (!patronReady(c)) return false;
        w.actor(id).used.add(useKey);
        w.emit('payment', {id, spell:CONTACT, route, uses:1, remaining:0,
          grant:grant.grantId, source:rule.ref, authority:w.rule(key(PATRON)).ref});
        return true;
      }
      const q = contactQuote(c, ordinary);
      if (!q || q.ticket.cost.duration !== duration || !w.member(id).io.commit(q.req, q.ticket)) return false;
      w.emit('payment', {id, spell:CONTACT, route:ordinary, rank:q.ticket.cost.rank, channel:'exclusive',
        grant:q.ticket.cost.grantId, source:rule.ref});
      return true;
    },
  });
  if (outcome !== 'cast') return outcome;
  const cause = CONTACT+' 联系';
  if (patron) w.emit('history-contact-save', {id, auto:true, source:w.rule(key(PATRON)).ref});
  else if (!w.save(id, 3, 15, cause)) {
    w.hit(id, w.dice.sum(6, 6), cause);
    w.actor(id).special.incapacitated = true;
    w.emit('history-condition', {id, condition:'Incapacitated', until:'Long Rest or Greater Restoration',
      source:rule.ref, conditionSource:w.rule(key('Incapacitated')).ref});
    return 'cast';
  }
  const expires = w.at()+60, entity = patron ? c.patron : c.planarSage;
  c.turn(() => {
    if (w.at() >= expires || !c.use('ask contacted entity', {spell:CONTACT, event:c.name, entity})) return;
    const known = c.recall(entity), answer = c.matching(known) ? known.value : '不明';
    w.emit('history-answer', {id, spell:CONTACT, from:entity, answer});
    if (c.matching(known)) c.transfer(entity, id, '异界问询', rule.ref);
  });
  return 'cast';
}

function canRead(c, spell) {
  const p = c.w.actor(c.id).p;
  return c.w.rule(key('Legend Lore list')).row.class.some(r => r.name === p.cls && r.source === 'XPHB') &&
    p.slots.slice(spell.row.level-1).some(n => n > 0); // normal maximum, not today's remaining slots
}
function scrollReady(c, holder, {spell, scroll}) {
  const item = c.w.civil.read(scrollKey);
  return !!item && item.holder === holder && item.kind === 'spell-scroll' && item.quantity === 1 &&
    item.spellUid === uid(spell.row) && item.uid === uid(scroll.row) && item.sourceRef === scroll.ref;
}
function budget(c, gp) {
  const gold = c.w.civil.read(fundsKey);
  return !!gold && gold.holder === c.id && gold.kind === 'gold' && gold.valueCp === 100 && gold.quantity >= gp;
}
function scrollPayable(c, offer) {
  return canRead(c, offer.spell) && (c.w.civil.read(scrollKey)?.held || c.w.civil.free(c.id) > 0) &&
    (scrollReady(c,c.id,offer) || scrollReady(c,vendor,offer) && budget(c, offer.gp));
}
function buyAndCast(c, offer) {
  const {w,id} = c, {spell, scroll, gp, value} = offer;
  if (!scrollPayable(c, offer) || w.actor(id).con) return 'unavailable';
  if (!scrollReady(c, id, offer)) {
    c.visit(c.marketDesk, () => {
      if (!scrollReady(c,vendor,offer) || !budget(c,gp) || w.civil.free(id) < 1 || !c.speak() ||
          !c.use('purchase history scroll', {vendor, item:'exp:'+scrollKey})) return;
      // Both holdings rechecked on the actual purchase turn. Transfer the one
      // scroll and the actual coins; later spending cannot duplicate either.
      w.civil.update(fundsKey, id, x => {x.quantity -= gp; if (!x.quantity) x.alive = false;});
      w.civil.update(scrollKey, vendor, x => {x.holder = id; x.held = true;});
      w.emit('history-purchase', {id, vendor, item:'exp:'+scrollKey, gp, source:value.ref});
    });
    if (!scrollReady(c,id,offer)) return 'interrupted';
  } else if (!w.civil.read(scrollKey).held) {
    w.civil.update(scrollKey, id, x => {x.held = true;});
  }
  let outcome;
  try {
    outcome = longCast(c, {spell:LEGEND, route:'legend-scroll', duration:secondsFor(spell.row),
      ready:() => canRead(c,spell) && scrollReady(c,id,offer) && w.civil.read(scrollKey).held,
      pay() {
        if (!w.civil.update(scrollKey, id, x => {x.quantity = 0; x.alive = false; x.held = false; x.holder = null;})) return false;
        w.emit('item-cast', {id, item:'exp:'+scrollKey, spell:LEGEND, remaining:0,
          source:scroll.ref, print:spell.ref, inherited:w.rule('Spells Cast from Items').ref});
        return true;
      },
    });
  } finally {
    if (scrollReady(c,id,offer)) w.civil.update(scrollKey, id, x => {x.held = false;});
  }
  if (outcome === 'cast') {
    const named = c.site; // the target is a famous place, not an arbitrary event
    const summary = c.lore.famousSite === named ? c.lore.records.filter(r => r.site === named) : [];
    const fact = summary.find(c.matching);
    w.emit('history-lore', {id, named, subjects:summary.map(r => r.name), relevant:!!fact, source:spell.ref});
    if (fact) c.remember(id, fact, {via:'通晓传奇提供的相关史实', from:named, source:spell.ref});
  }
  return outcome;
}

export function perform(w, {tier, option, scenario}) {
  if (scenario !== '6.2') throw Error('wrong history trial scenario');
  if (tier <= 2) {
    const r = civilPerform(w, scenario, tier, option);
    return {...r, attempt:r.observed === null ? 'unimplemented' : 'performed', gap:civilRoutes[scenario].gap};
  }
  const id = w.subject;
  if (!w.acting.includes(id) || !w.able(id)) return result(tier, null, '指定席当前不能行动，未发动取证或报送。', 'no-opportunity');
  const c = scene(w, tier), gate = tier === 3;
  const offer = gate ? null : market(w.rule);
  const preference = option === 'alternate' ? (gate ? 'ask' : 'lore') : 'local';
  const opportunities = gate ? ['study','interview','patron','contact-slot','contact-ritual'] : ['study','legend-scroll'];
  w.emit('history-brief', {id, event:c.name, site:c.site, field:c.field, candidates:c.values, recipient,
    desk:c.reportDesk, evidenceDesk:c.evidence.x, inquiryDesk:gate ? c.interviewDesk : null, source:PROJECT});
  const attempted = [];
  let interrupted = false;
  while (w.able(id)) {
    const magic = !w.actor(id).con;
    const payable = ['study'];
    if (gate) {
      payable.push('interview');
      if (magic && patronReady(c)) payable.push('patron');
      for (const route of ['slot','ritual']) if (magic && contactQuote(c,route)) payable.push('contact-'+route);
    } else if (magic && scrollPayable(c,offer)) payable.push('legend-scroll');
    const view = {preference, opportunities, payable, attempted:[...attempted], remembers:!!c.recall(id)};
    const declared = chooseHistory(view);
    w.emit('history-intent', {id, view, declared});
    if (declared === 'report') {
      const delivery = c.report();
      return result(tier, delivery.attempted ? delivery.correct : null,
        delivery.correct ? '取得与具名事件相符的实据，指定登记人已实际接收。' : '已取得该事实，但未能交到指定登记人。',
        delivery.attempted ? 'performed' : 'interrupted');
    }
    if (!declared) break;
    if (gate && !attempted.length) c.deposit();
    attempted.push(declared);
    const cut = declared === 'study' ? !c.study() : declared === 'interview' ? !c.interview() :
      (declared === 'legend-scroll' ? buyAndCast(c,offer) : contact(c,declared)) === 'interrupted';
    interrupted ||= cut;
  }
  return attempted.length ? result(tier, interrupted ? null : false,
    interrupted ? '取证过程中断，未证明交付。' : '已执行当前候选，但没有取得能报送的相符事实。',
    interrupted ? 'interrupted' : 'performed') : result(tier, null, '没有可执行的取证路径。', 'no-route');
}
