// Local observation driver: load the addressed editions; grant the policies
// individual seat/clock APIs only. Audit, authority and scoring stay outside.
import {readFileSync} from 'node:fs';
import {pathToFileURL} from 'node:url';
import {resolve} from 'node:path';
import assert from 'node:assert/strict';

const [day, bundle] = process.argv.slice(2);
const plan = JSON.parse(readFileSync(0, 'utf8'));
assert.equal(day, plan.day);
const load = name => import(pathToFileURL(resolve(bundle, 'adventure', name + '.mjs')));
const {cardContract} = await load(day==='3D'?'breach_contract':'card_contracts');
const contract = cardContract(day);

function enrolled(h) {
  return h.party.actors.map(({id, selection, actor, io}) => ({
    id, selection, level:actor.p.level, initial:io.snapshot().state,
  }));
}

function observations(h, roster) {
  return Object.fromEntries(roster.map(({id}) => {
    const {now, visible, facts, own} = h.seat(id).view();
    return [id, {now, visible, facts, state:own.state}];
  }));
}

function breachDriver({openBreach, openRestoration}, {runProtectedTrip}) {
  return function play(c) {
    const alternate = c.policy === 'conditional-C6';
    const h = (alternate ? openRestoration : openBreach)(c.world);
    const roster = enrolled(h), calls = [];
    const seat = id => {
      const s = h.seat(id);
      return Object.freeze({view:s.view, act(d) {
        const at = s.view().now;
        // Withhold just the named optional action; all other decisions still
        // come from runProtectedTrip and its separate seat observations.
        if ((c.policy === 'without-screen' && id === 'Fighter' && d.adapterId === 'screen') ||
            (c.policy === 'without-fourth' && id === 'Rogue' && d.adapterId === 'cross') ||
            (c.policy === 'without-fold' && id === 'Melecio' && d.adapterId === 'fold')) {
          calls.push({at, id, action:d, withheld:true});
          return null;
        }
        const receipt = s.act(d);
        calls.push({at, id, action:d, receipt});
        return receipt;
      }});
    };
    if (alternate) {
      // Existing conditional C6 entry, not a full fragment quest.
      seat('Rogue').act({adapterId:'restore-fragment'});
      h.advance(h.deadline);
    } else {
      runProtectedTrip(Object.freeze({seat, advance:h.advance, deadline:h.deadline}));
    }
    return {roster, calls, observations:observations(h, roster), report:h.report(),
      audit:h.authority.session.audit(), header:h.authority.session.verificationHeader(),
      assessment:h.authority.session.assessment(), inventory:h.inventory.history()};
  };
}

function parleyDriver({openParley, times}, {runParleyPlan}) {
  return function play(c) {
    const h = openParley(c.world), roster = enrolled(h), calls = [], tickets = new WeakMap();
    const cut = Symbol('predeclared observation cutoff');
    const hPolicy = Object.freeze({now:h.now, advance(to, stopOnAlarm) {
      if (c.horizon === 'before-inspection' && to >= times['next-day']) {
        assert.equal(h.advance(times['next-day'] - 1, stopOnAlarm), times['next-day'] - 1);
        throw cut;
      }
      return h.advance(to, stopOnAlarm);
    }, seat(id) {
      const s = h.seat(id);
      return Object.freeze({view:s.view,
        quote(d) {
          const q = s.quote(d);
          tickets.set(q, structuredClone(d));
          return q;
        }, start(q) {
          const at = h.now(), receipt = s.start(q);
          calls.push({at, id, action:tickets.get(q), receipt});
          return receipt;
        }, prepare(names) {
          s.prepare(names);
          calls.push({at:h.now(), id, prepare:names});
        }, abandonRest() {
          s.abandonRest();
          calls.push({at:h.now(), id, abandonRest:true});
        }});
    }});
    let decisions = null;
    try { decisions = runParleyPlan(hPolicy, times, {visitor:c.visitor,bringBonds:c.bringBonds}); }
    catch (error) { if (error !== cut) throw error; }
    return {roster, calls, decisions, times, observedThrough:h.now(),
      observations:observations(h, roster), report:h.report(), audit:h.audit(),
      inventory:h.inventory.history()};
  };
}

const play = day === '3D'
  ? breachDriver(await load('breach'), await load('breach_policy'))
  : parleyDriver(await load('parley'), await load('parley_policy'));
for (const c of plan.cases) console.log(JSON.stringify({case:c, ...play(c)}));
console.log(JSON.stringify({contract}));
