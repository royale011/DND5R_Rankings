// Public proposals only. A player cannot ask for the location from the map,
// a detection roll, or an answer about whether the exit will be safe.
import { spot, loot, scout, gem, readyId, transport } from './reach_contact.mjs';
import { walkLeg } from './horizon_map.mjs';
import assert from 'node:assert/strict';
export function finishTrip(s, { id, at, turn, when, path, action, owns, pending, perform, rank, method }) {
  assert.ok(['walk', 'pace', 'consider', 'wait'].includes(method));
  const scene = () => s.view(id).observation.visible.coveDay.reach;
  const alarm = () => scene().alert;
  if (!action(scout, readyId, (q) => q.to === id)) return false;
  const back = () => {
    if (!pending()) return false;
    const ok = turn(
      id,
      when(transport, (d) => d.companion === scout && d.to === 'cove' && d.rank === rank),
    );
    return ok && at(id) === 'cove' && at(scout) === 'cove' && owns(scout, gem);
  };
  const take = () =>
    turn(
      scout,
      when('take', (d) => d.item === gem && d.channel === 'free'),
    );
  {
    if (
      !turn(
        id,
        when('inspect-hoard', () => true),
      )
    )
      return false;
    // A visible opportunity is not a spell grant. Only a paid proposal can
    // start the hand. Otherwise the same guide can still take the old path.
    const survey = scene().inspection;
    if (
      !['walk', 'pace'].includes(method) &&
      survey?.finding === 'loose' &&
      survey.feet <= 30 &&
      scene().learned
    ) {
      if (
        !turn(
          id,
          when('cast:Mage Hand', (d) => d.target === gem),
        )
      )
        return false;
      if (alarm()) return back();
      if (scene().ready) {
        if (method === 'wait') s.session.advanceTo(s.session.now + 60);
        if (
          scene().ready &&
          turn(
            id,
            when('draw-sapphire', () => true),
          )
        )
          take();
        return back();
      }
    }
  }
  if (!perform(scout, 'hide', 'main')) return false;
  if (method !== 'walk') {
    // Same declared corridor. Ask only for visible steps. Do not Dash or
    // assume the next corner is clear just because we can afford it.
    const outward = walkLeg(spot, loot),
      home = walkLeg(loot, spot);
    const itinerary = [...outward, 'collect', ...home];
    let cursor = 0;
    while (cursor < itinerary.length) {
      const start = cursor;
      const ok = turn(scout, (v) => {
        const next = itinerary[cursor];
        if (!next) return null;
        const offer = v.attempts.find((d) =>
          next === 'collect'
            ? d.adapterId === 'take' && d.item === gem && d.channel === 'free'
            : d.adapterId === 'move' && d.to === next,
        );
        if (offer) cursor++;
        return offer;
      });
      if (!ok) return false;
      if (alarm()) return back();
      if (start === cursor) return false;
    }
    return back();
  }
  if (!path(scout, 'B13-cover', 'B13-hoard') || alarm()) return alarm() ? back() : false;
  if (!take() || !path(scout, 'B13-cover', spot)) return false;
  return back();
}
