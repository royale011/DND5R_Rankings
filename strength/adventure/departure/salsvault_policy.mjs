// Receives commitments and observations only. No chamber ID, hidden trigger, scores or future rolls.
export function chooseReading(o) {
  if (!o.wantsText) return 'pass';
  if (o.visible === false) return 'defer';
  const fits = (seconds) => o.remaining === null || o.remaining >= seconds;
  if (o.reader && fits(o.studySeconds)) return 'reader';
  if (o.touch === false) return 'defer';
  if (o.frontLoaded && o.canRitual && fits(606 + o.walk + 60)) return 'ritual';
  if (o.frontLoaded && o.canCast && fits(6 + o.walk + 60)) return 'slot';
  if (o.frontLoaded) return 'wait';
  const detour = o.quiet ? 2 * o.walk : 0;
  if (o.quiet && !o.canReturn) return 'defer';
  if (o.canRitual && fits(606 + detour + 60)) return 'ritual';
  if (o.canCast && fits(6 + detour + 60)) return 'slot';
  return 'defer';
}
