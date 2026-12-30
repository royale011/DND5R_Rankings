// A scout knows the walk back, the sentries it saw and the harm it
// already took. This module never sees a die stream or a referee record.
import assert from 'node:assert/strict';

export function decide(
  { hp, buffer, charges, boost, loss, peak, homeward, seen, path, marked },
  { reserve, caution },
) {
  assert.ok(hp > 0 && buffer >= 0 && charges >= 0 && loss >= 0 && peak >= loss && path >= 0);
  assert.ok([0, 1, 2].includes(caution) && [0, 1, 2].includes(reserve));
  // Normally protect the last use for a later emergency. If the worst
  // round so far could drop us now, it is already an emergency.
  const exposed = peak > 0 && hp + buffer <= peak;
  const renew =
    !buffer && charges > 0 && peak > 0 && (reserve === 2 || (reserve === 1 && (charges > 1 || exposed)));
  const left = hp + (renew ? boost : buffer);
  const urgent = peak > 0 && left <= peak;
  const retreat = !homeward && !marked && peak > 0 && left <= caution * peak;
  // "Near" means at most one known Dash back to the last visible
  // guard line, not knowledge of the sound table or a guard's position now.
  const near = seen !== null && path - seen <= 120;
  return { renew, urgent, retreat, near };
}

export function speak({ mode, known, injured, urgent, urgentBefore, returning, near, atEnd }) {
  if (!injured || mode === 'quiet') return false;
  if (mode === 'first') return !atEnd;
  if (mode === 'last') return atEnd && returning;
  assert.equal(mode, 'judged');
  // Use a chance before another enemy turn if another comparable hit
  // could knock us out. Otherwise, stay quiet near an observed post.
  if (!atEnd) return !returning && urgent;
  return returning && (urgent || (urgentBefore && (!known || near)));
}
