// Pure choice: no referee variant, dice, source contents or addressee presence.
// One ordinary channel per source: use a ritual if no slot route is payable,
// not to re-query an entity that has already said it doesn't know.
const orders = Object.freeze({
  local:['study','interview','patron','contact-slot','contact-ritual','legend-scroll'],
  ask:['patron','contact-slot','contact-ritual','interview','study'],
  lore:['legend-scroll','study'],
});
const ordinary = route => route === 'contact-slot' || route === 'contact-ritual';

export function chooseHistory({preference, opportunities, payable, attempted, remembers}) {
  if (remembers) return 'report';
  return orders[preference].find(route => opportunities.includes(route) && payable.includes(route) &&
    !attempted.includes(route) && !(ordinary(route) && attempted.some(ordinary))) ?? null;
}
