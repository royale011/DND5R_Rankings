// Only Ilmar's observations go into the decision. Never pass in an actor sheet,
// the party's plans, the GM's knowledge, or the later outcome of the mission.
import assert from 'node:assert/strict';

const events = new Set([
  'trust-earned',
  'offer-heard',
  'accusation-heard',
  'victim-account-heard',
  'witness-backs-offer',
  'observed-aid',
  'accepted-appeal',
  'contradiction-known',
  'contradiction-resolved',
  'offer-withdrawn',
]);
export function reception(log, at) {
  assert.ok(Array.isArray(log) && Number.isSafeInteger(at) && at >= 0);
  let last = 0,
    trust = false,
    promise = false,
    conflict = false,
    voucher = false,
    action = false,
    accepted = false;
  for (const event of log) {
    assert.ok(Array.isArray(event) && event.length === 2);
    const [when, what] = event;
    assert.ok(Number.isSafeInteger(when) && when >= last && events.has(what));
    last = when;
    if (when > at) continue;
    switch (what) {
      case 'trust-earned':
        trust = true;
        break;
      case 'offer-heard':
        promise = true;
        break;
      case 'witness-backs-offer':
        voucher = true;
        break;
      case 'observed-aid':
        action = true;
        break;
      case 'accepted-appeal':
        assert.ok(promise && !conflict);
        accepted = true;
        break;
      case 'offer-withdrawn':
        promise = voucher = action = accepted = false;
        break;
      case 'contradiction-known':
        conflict = true;
        accepted = voucher = action = promise = false;
        break;
      case 'contradiction-resolved':
        assert.ok(conflict);
        conflict = false;
        break;
    }
  }
  // A report proves somebody is in trouble; it need not prove who will help.
  const reason = conflict
    ? 'conflict'
    : action
      ? 'observed'
      : !promise
        ? 'no-offer'
        : trust
          ? 'trusted'
          : voucher
            ? 'witness'
            : accepted
              ? 'appeal'
              : 'uncertain';
  return {
    reason,
    offer: ['trusted', 'witness', 'observed', 'appeal'].includes(reason),
    // Previously disclosed information is never erased by later bad news.
    identityKnown: trust,
    willShare: trust && !conflict,
  };
}

export function channel(session) {
  const log = [];
  return {
    note(type) {
      log.push([session.now, type]);
      session.note('ilmar-received', type);
    },
    read() {
      return reception(log, session.now);
    },
  };
}

// XPHB Influence. A separate, modest request only after a new account.
// No repeat within this exchange and no third die from a second source of advantage.
export function appeal(c, { skill = 'Persuasion', attitude = 'indifferent', speakers, helpers }) {
  assert.ok(['Persuasion', 'Deception'].includes(skill));
  assert.ok(['indifferent', 'hostile', 'friendly'].includes(attitude));
  assert.ok(Array.isArray(speakers) && Array.isArray(helpers));
  const index = skill === 'Persuasion' ? 8 : 9;
  const party = c.actors.filter((a) => a.hp > 0 && speakers.includes(a.id));
  const score = (a) => a.card.skill[index] + (a.card.silver ? 2.25 : 0);
  const who = party.sort((a, b) => score(b) - score(a))[0];
  if (!who || !c.spend(60)) return null;
  const helper = c.actors.find(
    (b) => b !== who && b.hp > 0 && helpers.includes(b.id) && b.card.trained.includes(skill),
  );
  const advantage = !!helper || attitude === 'friendly',
    disadvantage = attitude === 'hostile';
  const first = c.roll('ilmar-cover', who, 20);
  const second = advantage === disadvantage ? first : c.roll('ilmar-cover-edge', who, 20);
  const die = advantage ? Math.max(first, second) : Math.min(first, second);
  const total = (who.card.silver ? Math.max(10, die) : die) + who.card.skill[index];
  c.note('ilmar-appeal', who.id, skill, helper?.id ?? null, total, total >= 15);
  return total >= 15;
}

export function terms(session, out, ctx) {
  const {
    entry,
    communicate,
    privacy,
    consent,
    pledge,
    available,
    independent,
    daylight,
    split,
    distraction,
    search,
    translated,
    advocate,
    contradiction,
    knowsMission,
    request,
    likeness,
  } = ctx;
  assert.ok(
    [
      communicate,
      privacy,
      consent,
      pledge,
      available,
      independent,
      daylight,
      split,
      distraction,
      search,
      translated,
      advocate,
      contradiction,
      knowsMission,
      request,
      likeness,
    ].every((x) => typeof x === 'boolean'),
  );
  assert.ok(['testimony', 'spring', 'none'].includes(entry));
  const ear = channel(session);
  Object.assign(out, {
    first: out.ilmar,
    found: 0,
    contact: 0,
    appeal: 0,
    appealWon: 0,
    witness: 0,
    limited: 0,
    solo: 0,
    offered: 0,
    diversion: 0,
    recognized: 0,
    transfer: 0,
  });
  if (out.ilmar) ear.note('trust-earned');
  const pay = (n, tag) => {
    if (!session.spend(n)) return false;
    session.note(tag);
    return true;
  };
  // T5: a separate condition, not a grant for having a class or knowing a name.
  const spring = entry === 'spring';
  let lead = false;
  if (!out.first && spring && daylight) {
    if (!pay(60, 'spring-request')) return false;
    lead = knowsMission;
  }
  if (!out.first && entry === 'testimony' && out.heard && daylight && search) {
    if (!pay(60, 'go-T6')) return false;
    const agents = session.actors.filter((a) => a.hp > 0);
    const guide = agents.slice().sort((a, b) => b.card.skill[3] - a.card.skill[3])[0];
    if (!guide || !pay(6, 'check-cupboard')) return false;
    const help = agents.some((a) => a !== guide && a.card.trained.includes('Investigation'));
    const d = session.roll('T6-cupboard', guide, 20);
    const value = Math.max(d, help ? session.roll('T6-help', guide, 20) : 0) + guide.card.skill[3];
    session.note('T6-search', guide.id, value);
    if (value >= 15) {
      out.found = 1;
      if (!pay(60, 'T6-accusation')) return false;
      lead = true;
    }
  }
  // The initial visitor may already have learned the request from Ilmar.
  // A second conversation needs a reason and a real channel; simply
  // possessing a clue or a witness's consent does not transmit anything.
  const canTalk = available && privacy && (communicate || translated);
  if ((out.first || lead) && canTalk) {
    if (!pay(60, 'visit-Ilmar')) return false;
    if (!communicate) {
      if (!pay(60, 'interpret-terms')) return false;
      out.transfer = 1;
    }
    out.contact = 1;
    if (!out.first && !spring) ear.note('accusation-heard');
    const canRelate = !!out.heard && consent;
    if (!out.first && canRelate) {
      // Same established identity check as the former strong-account control.
      // The commission is a different request and has its own action cost.
      const who = session.actors
        .filter((a) => a.hp > 0)
        .sort(
          (a, b) =>
            b.card.skill[8] + (b.card.silver ? 2.25 : 0) - (a.card.skill[8] + (a.card.silver ? 2.25 : 0)),
        )[0];
      if (!who || !pay(60, 'give-authorized-account')) return false;
      ear.note('victim-account-heard');
      const die = Math.max(
        session.roll('speak-Ilmar-new-account', who, 20),
        session.roll('speak-Ilmar-new-account-help', who, 20),
      );
      const total = (who.card.silver ? Math.max(die, 10) : die) + who.card.skill[8];
      session.note('speak', 'Ilmar-new-account', who.id, total, total >= 17);
      if (total >= 17) {
        out.ilmar = 1;
        ear.note('trust-earned');
      }
    }
    // The open offer concerns the missing priest, not Ilmar's hidden past.
    if (pledge && ((knowsMission && (out.heard || spring)) || out.ilmar)) {
      if (!pay(6, 'agree-to-investigate')) return false;
      ear.note('offer-heard');
      if (!out.ilmar && canRelate && advocate) {
        if (!pay(60, 'witness-in-person')) return false;
        ear.note('witness-backs-offer');
        out.witness = 1;
      }
    }
    if (ctx.observedAssistance === true) ear.note('observed-aid');
    if (contradiction) ear.note('contradiction-known');
    if (request && ear.read().reason === 'uncertain') {
      const ids = session.actors.map((a) => a.id);
      const ok = appeal(session, { speakers: ids, helpers: ids });
      if (ok === null) return false;
      out.appeal = 1;
      out.appealWon = Number(ok);
      if (ok) ear.note('accepted-appeal');
    }
  }
  const choice = ear.read();
  out.reasonToHelp = choice.reason;
  out.offered = Number(choice.offer);
  out.recognized = Number(choice.identityKnown && likeness && canTalk);
  if (choice.offer && daylight && distraction) {
    // Only the opportunity is tested. A prior refusal does not undo the
    // guard's actual reaction and a willing NPC cannot order the guards apart.
    out.diversion = 1;
    out.limited = Number(!choice.identityKnown);
    session.note('diversion-arranged', choice.reason);
  }
  // Accounts and costs above survive even if the desired window never opens.
  if (!daylight || (!out.heard && !out.ilmar && !spring)) return false;
  if (!out.diversion && !independent) return false;
  if (!pay(60, 'observe-tower')) return false;
  if (!split) return false;
  out.solo = Number(!out.diversion);
  return true;
}
