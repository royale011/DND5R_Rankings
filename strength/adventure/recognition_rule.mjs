// Observations available to this actor. Clock, score, class and table label are
// intentionally not inputs. These are distinct questions with distinct costs.
export function identify({ accessible, sight, sample, description, obvious, hidden, located }) {
  if (!accessible || !sight) return 'no-view';
  if (hidden) return 'search';
  if (!sample && !description) return 'unknown';
  if (located || (obvious && sample)) return 'recognize';
  return 'compare';
}
