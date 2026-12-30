// Move toward the objective even if an orog stops to attack.
// These classifications refer to the visible groups on this open street.
export function mayPursue({objective, observed}) {
  if (observed === 'unknown') return false;
  if (observed === 'resisting') return true;
  return objective === 'hunt-residents' && observed === 'fleeing';
}

export function mayStrikeInPassing({role, covering, mainSpent, overlap, defending, witness}) {
  return role === 'Orog' && !covering && !mainSpent && !overlap && !defending &&
    witness.seen && witness.standing && witness.distance === 5;
}

export function identify(t) {
  if (t.job === 'civilian') return 'fleeing';
  if (t.job === 'uncommitted-mount') return 'unridden';
  return 'resisting';
}
