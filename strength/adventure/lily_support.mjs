// One assisted check at a time, with all named actors already at the portrait.
// Preserve an active cast first. Otherwise avoid spending the puller's action
// and avoid taking the only qualified helper off that check.
import { canMaintain } from './lily_focus.mjs'

export function assign(crew, actor, room, now) {
  const guides=crew.filter(c=>Object.hasOwn(c.card.access,'Guidance'))
  const helpers=crew.filter(c=>c!==actor && c.card.trained.includes('Athletics'))
  const retained=guides.find(g=>canMaintain(room,g,actor,now))
  if(retained)return {owner:retained,workers:crew}
  const free=guides.find(g=>g!==actor && (!helpers.length||helpers.some(h=>h!==g)))
  const owner=free??guides.find(g=>g!==actor)??guides[0]
  if(!free||helpers[0]!==free)return {owner,workers:crew}
  // The first qualified worker in the action resolver assists.
  return {owner,workers:[...crew.filter(h=>h!==owner),owner]}
}
