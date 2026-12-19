// Pure, predeclared table behaviour. The only new personal signal is whether
// the acting character currently has at most half their usual maximum HP.
import { act, agreement as orders, leaveAfter as walk } from './table_policy.mjs';
export { assist } from './table_policy.mjs';

const last = Object.freeze({ cautious: 2, regular: 3, bold: 4 });
export function deadline(style) {
  if (!Object.hasOwn(last, style)) throw Error('unregistered inclination');
  return last[style];
}

export function agreement(input) {
  const { style, ...rest } = input;
  deadline(style);
  const order = orders(rest);
  if (order.firstAid || order.hold || order.waitRounds > 1) throw Error('different rescue or delay control');
  return Object.freeze({ ...order, style });
}

export function decide(prior, view, bloodied) {
  if (typeof bloodied !== 'boolean') throw Error('missing personal condition');
  const fallback = act(prior, view);
  const cutoff = deadline(prior.style);
  if (prior.style === 'regular' || view.carrying) return fallback;
  if (view.room === '11c') {
    // No remote signal. The second room keeps its own assignment.
    if (prior.style === 'cautious' && (bloodied || view.round >= 2)) return 'exit';
    return fallback;
  }
  if (view.room !== '13' || view.quiet || !view.humming) return fallback;
  if (view.round > cutoff || (prior.style === 'cautious' && bloodied)) return 'exit';
  if (view.round < prior.waitRounds) return 'wait';
  // A fourth-round failure leaves time for one last attempt only for a
  // volunteer who can actually work. The non-casting escort can still exit.
  if (!view.work) return view.round < Math.min(cutoff, 3) ? 'wait' : 'exit';
  return 'work';
}

export function leaveAfter(prior, round, stopped) {
  if (prior.style === 'regular') return walk(prior, round, stopped);
  const cutoff = deadline(prior.style);
  if (!Number.isInteger(round) || round < 0 || round > cutoff || typeof stopped !== 'boolean')
    throw Error('invalid turn');
  return stopped || round === cutoff;
}
