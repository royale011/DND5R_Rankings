// A separate window, after the assignment but before approaching the lock.
// The table must allow preparation, touch, components and communication.
// Never rely on this window to expand the number of attempts at the door.
import assert from 'node:assert/strict';
import { book } from './lily_mind.mjs';
export const modes = ['plain', 'force', 'skill', 'psi', 'song', 'pool', 'repeat'];
export function counters() {
  return {
    spell: 0,
    forceGuide: 0,
    lockGuide: 0,
    guideHit: 0,
    guideRoll: 0,
    song: 0,
    spentSong: 0,
    songHit: 0,
    carried: 0,
    psiCheck: 0,
    psiRoll: 0,
    psiHit: 0,
    prep: 0,
    enteredPsi: 0,
    enteredSong: 0,
    expired: 0,
    received: 0,
  };
}
export function support(arm, base, chosen, engine) {
  assert.ok(modes.includes(arm));
  const original = book(arm === 'repeat' ? 'team3' : 'team');
  const tally = counters();
  const compatible = chosen.map((q, i) => {
    assert.equal(q.proof, base[i].proof);
    const soul = engine.actors[q.proof].short === 'Soulknife' && q.levels.Rogue === 5;
    return { soul, die: soul ? 6 : 0 };
  });
  let actor = null,
    combat = null,
    bard = null,
    guide = null;
  const liberal = ['skill', 'pool', 'repeat'].includes(arm);
  const inspiration = ['song', 'pool', 'repeat'].includes(arm);
  const psychic = ['psi', 'pool', 'repeat'].includes(arm);
  const pay = (c) => {
    assert.ok(c.spend(6));
    tally.prep += 6;
  };
  const method = {
    get stats() {
      return { ...original.stats, ...tally };
    },
    get payer() {
      return original.payer;
    },
    extra: original.extra,
    attempts: original.attempts,
    prepare(c, task, tools, open) {
      // Hold the role fixed for this test. Other decisions may be modelled separately.
      assert.ok(!actor && typeof open === 'boolean');
      const who = (actor = task.who);
      const key =
        who.card.lock ??
        Object.keys(who.card.levels)
          .map((k) => tools[k])
          .find((v) => v?.trained && v.held);
      if (task.method === 'Tools') assert.ok(key?.held && key.trained);
      const strength = task.method === 'Athletics';
      const dex = task.method === 'Tools' && key.sleight;
      if (inspiration) {
        const issuer = c.actors.find((a) => a !== who && a.hp > 0 && a.stock.song > 0);
        if (issuer) {
          pay(c);
          issuer.stock.song--;
          issuer.rev++;
          bard = {
            issuer: issuer.id,
            holder: who.id,
            size: issuer.card.levels.Bard >= 5 ? 8 : 6,
            until: c.now + 3600,
          };
          c.note('inspire-before', issuer.id, who.id);
          tally.song++;
        }
      }
      // Vocal casting only with a separate, safe opportunity. The discreet
      // lock approach behind the guard's back has no such receipt by default.
      if ((arm === 'force' || liberal) && (strength || (liberal && dex)) && open) {
        const caster = c.actors.find((a) => a.hp > 0 && Object.hasOwn(chosen[a.id].access, 'Guidance'));
        if (caster) {
          pay(c);
          guide = { until: c.now + 60 };
          c.note('guide-before', caster.id, who.id, strength ? 'Athletics' : 'Sleight of Hand');
          tally.spell++;
          tally[strength ? 'forceGuide' : 'lockGuide']++;
        }
      }
      const match = compatible[who.id];
      if (
        psychic &&
        match.soul &&
        (strength ? who.card.trained.includes('Athletics') : key?.trained && key.held)
      ) {
        tally.psiCheck++;
      }
    },
    test(c, a, k, x, dc) {
      if (k !== 'door') return original.test(c, a, k, x, dc);
      assert.equal(a, actor);
      if (guide && c.now < guide.until) {
        const prev = x;
        x += c.roll('T13-guided', a, 4);
        tally.guideRoll++;
        tally.guideHit += Number(prev < dc && x >= dc);
      }
      if (x >= dc) return x;
      const psi = compatible[a.id];
      if (tally.psiCheck && psi.die > 0) {
        x += c.roll('T13-knack', a, 8);
        tally.psiRoll++;
        if (x >= dc) {
          psi.die--;
          tally.psiHit++;
        }
        return x;
      }
      // One intervention per failed check. Do not assume that combining
      // two failure triggers is legal. Use a personal feature before the gift.
      if (a.card.levels.Fighter >= 2 && a.stock.wind > 0) return original.test(c, a, k, x, dc);
      if (bard && c.now < bard.until) {
        x += c.roll('T13-inspiration', a, bard.size);
        tally.spentSong++;
        tally.songHit += Number(x >= dc);
        bard.used = true;
        c.note('used-song', a.id, bard.size);
        bard = null;
      }
      return x;
    },
    handoff() {
      assert.ok(!combat);
      tally.enteredPsi = tally.psiHit;
      tally.enteredSong = tally.song;
      tally.carried = Number(!!bard);
      guide = null;
      combat = { compatible, bard, tally };
      return combat;
    },
  };
  return method;
}

export function charge(day, opening) {
  const gear = opening.benefit;
  for (const [i, x] of day.party.entries()) {
    const left = opening.snapshot[i].stock.song;
    if (left !== x.inspire) {
      assert.ok(gear.tally.enteredSong && x.inspire === left + 1);
      x.inspire = left;
    }
    const m = gear.compatible[i];
    if (m.soul) {
      assert.equal(x.psi, 6);
      x.psi = m.die;
    }
  }
}

export function carry(session, gift) {
  if (!gift?.bard) return;
  const { holder, until, size } = gift.bard;
  const live = session.actors.find((x) => x.id === holder);
  if (!live || session.now >= until) {
    gift.tally.expired++;
    return;
  }
  assert.ok(!live.inspired);
  live.inspired = size;
  live.expires = until;
  session.note('still-inspired', holder, until);
  gift.tally.received++;
}
