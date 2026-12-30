// 2D has a safe exterior, not a duty to keep people standing there for the rest of the day.
// Scene adapters own the rescue and the live, admitted crossing. Do not generalize this to
// a staging zone, a refuge still under attack, or a continuing escort duty.
const isDeepStrictEqual = (a, b) => JSON.stringify(a) === JSON.stringify(b);

const admitted = id => ['ever',['all',['arrive',id,'fire-safe'],['state',id,'vitality','alive']]];
const people = ['pinned','unconscious','kitchen'];

export function fireRescue(card) {
  const [rescue, vane] = card.parts;
  const before = ['mean', ...people.map(id =>
    ['all',admitted(id),['at',id,'fire-safe'],['state',id,'vitality','alive']])];
  if (card.id !== '2D' || card.parts.length !== 2 || rescue.id !== 'rescues' ||
      !isDeepStrictEqual(rescue.weight,[65,1]) || vane.id !== 'vane' ||
      !isDeepStrictEqual(vane.weight,[35,1]) || !isDeepStrictEqual(rescue.test,before)) {
    throw Error('unexpected rescue conditions');
  }
  return {...card, counterconditions:'Count each living rescue at admission to safety. Do not require a later stay. Both gems still need installation.',
    parts:[{...rescue,test:['mean',...people.map(admitted)]},vane]};
}
