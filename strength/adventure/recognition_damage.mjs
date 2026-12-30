// Observe only changes to the courier's own HP between consecutive turns.
// If both rooms act in that interval, the spore log is already included.
export function losses() {
  let worst = 0;
  return {
    observe(before, after) {
      if (![before, after].every((x) => Number.isInteger(x) && x >= 0))
        throw new RangeError('invalid effective hit points');
      worst = Math.max(worst, before - after);
    },
    evaluate(view, options, decide) {
      const ordinary = decide(view, options);
      const peak = Math.max(view.peak, worst);
      // Isolate renewal. No retroactive rerouting, extra call or free use.
      const renew = decide({ ...view, peak }, options).renew;
      return { ...ordinary, renew, knownPeak: peak, earlierRenew: ordinary.renew };
    },
  };
}
