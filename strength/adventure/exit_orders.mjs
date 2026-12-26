// Only the active character's clock, offers and observations are passed here.
export const orders = Object.freeze([
  'early',
  'base',
  'conserve',
  'advance',
  'hold',
  'insist',
  'signal',
  'joint',
]);

export function route(order, round, id, room, pillars, carrying, available) {
  if (!orders.includes(order)) throw Error('unregistered instruction');
  if (carrying) return 'carry';
  const oldWork = round < (order === 'early' ? 2 : 3);
  if (oldWork && id === 'rogue' && room === '11c') return 'body';
  if (room !== '13' || !pillars.some((p) => p.humming)) return 'exit';
  const ringing = pillars.length === 3 && pillars.every((p) => p.humming);
  // Explicitly reproduce the previous choice, including expenditure after
  // another local pillar had already gone quiet. Conserve is a separate arm.
  if (oldWork) return (order === 'conserve' || order === 'joint') && !ringing ? 'exit' : 'work';
  if (!ringing || !available) return 'exit';
  if (round === 3 && (order === 'signal' || order === 'joint')) return 'work-and-listen';
  if (round === 3 && order === 'advance') return 'work-and-walk';
  if (round === 3 && (order === 'hold' || order === 'insist')) return 'work';
  if (round === 4 && order === 'insist') return 'work-and-walk';
  return 'exit';
}

export function stoppedHere(here) {
  return here.room === '13' && here.pillars?.length === 3 && here.pillars.some((p) => !p.humming);
}
