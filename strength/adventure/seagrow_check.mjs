import { readFileSync, writeFileSync } from 'node:fs';
import { pathToFileURL } from 'node:url';
import { resolve } from 'node:path';
import assert from 'node:assert/strict';
const folder = resolve(process.argv[2]),
  shard = Number(process.argv[3]),
  workers = Number(process.argv[4]);
const dirs = JSON.parse(readFileSync(folder + '/folders.json', 'utf8'));
const rows = [];
for (const key of ['regular', 'translation']) {
  const { openFungi, playFungi } = await import(pathToFileURL(resolve(folder, dirs[key], 'adventure/fungi.mjs')));
  let ordinal = 0;
  for (const geometry of ['near', 'deep'])
    for (const policy of ['sweep', 'rush'])
      for (const armor of [true, false]) {
        for (let i = 0; i < 128; i++) {
          if (ordinal++ % workers !== shard) continue;
          const seed = i < 64 ? 7051741 + i : 82013849 + i - 64;
          const t = openFungi({
            level: 2,
            seed,
            geometry,
            policy,
            pursuit: 'active',
            blockage: 'book',
            gift: 'book',
            observeUntil: 36 * 3600,
          });
          const r = playFungi(t, { armor, departure: 'stable' });
          const audit = t.session.audit();
          const work = audit.findIndex(
            (e) => e.type === 'completion' && e.detail?.action === 'Shatter Fire Crystal'
          );
          assert.equal(work >= 0, r.openedAt !== null);
          const arrived = [];
          for (let j = 0; j < audit.length; j++) {
            const a = audit[j];
            if (a.detail?.action !== 'approach' || !a.detail.arrived) continue;
            assert.ok(a.effects.some((s) => s.field === 'approach' && s.value === 'safe'));
            const id = a.detail.actorId;
            const move = audit[j - 1].detail;
            assert.equal(move.actorId, id);
            const at = audit[work];
            const next = audit
              .slice(j + 1)
              .find((e) => e.detail?.actorId === id && e.detail?.action === 'pc-decision');
            const relevant = audit.slice(j + 1, work >= 0 ? work + 1 : undefined);
            const hp0 = a.after[id].state.hp;
            arrived.push({
              id,
              at: a.at,
              sameTurn: at?.nativeStep === a.nativeStep && at?.actorId === id,
              paid: at?.actorId === id,
              low: hp0,
              delayed: next?.nativeStep !== a.nativeStep,
              lostHP: relevant.some((e) => e.after?.[id]?.state?.hp < hp0),
              fell: relevant.some((e) => e.after?.[id]?.state?.hp === 0),
              foes: move.observation.foes.length,
              main: move.observation.main,
            });
          }
          const states = audit
            .filter((e) => e.type === 'native-step')
            .map((e) => ({
              at: e.at,
              id: e.id,
              hp: t.player.ids.map((n) => e.after[n].state.hp),
              dead: t.player.ids.map((n) => e.after[n].state.dead),
            }));
          const index = states.findIndex((v) => v.hp.every((n) => n === 0) && v.dead.every((n) => !n));
          const fell = index === -1 ? null : states[index];
          const upAgain = fell && states.slice(index + 1).find((v) => v.hp.some((n) => n > 0));
          const finish = states.at(-1);
          const awarded =
            fell &&
            audit.find(
              (e) =>
                e.detail?.action === 'Shatter Fire Crystal' &&
                e.at <= fell.at &&
                audit.indexOf(e) <= audit.findLastIndex((z) => z.id === fell.id || z.nativeStep === fell.id)
            );
          rows.push({
            key,
            geometry,
            policy,
            armor,
            seed,
            arrived,
            opened: r.openedAt,
            delivery: r.tarakAt,
            first: fell?.at ?? null,
            back: upAgain?.at ?? null,
            openedAtCollapse: !!awarded,
            terminal: finish.hp.every((n) => n === 0) && finish.dead.every((n) => !n) && r.battle.verifiedFinish,
            remaining: r.battle.active.length,
            stable: t.day.party.map((m) => !!m.stable),
            unresolved: !r.battle.verifiedFinish,
            dead: r.dead,
          });
        }
      }
}
writeFileSync(resolve(folder, 'contact-check', shard + '.json'), JSON.stringify(rows), { flag: 'wx' });
