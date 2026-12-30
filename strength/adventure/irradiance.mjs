// Conditional feature layer. A continuing world owns turn order, sight,
// willingness, the HP pool, resistances and actual save/attack resolution.
function requireThat(ok, reason) {
  if (!ok) throw new Error(reason);
}
const integer = Number.isSafeInteger;
function roll(count, die) {
  const faces = Array.from({ length: count }, () => die(6));
  requireThat(
    faces.every((x) => integer(x) && x >= 1 && x <= 6),
    "invalid d6",
  );
  return { faces, sum: faces.reduce((a, b) => a + b, 0) };
}
export const oldSource = "XUA2026UnderdarkOptions";
export const newSource = "XUA2026UnderdarkOptions3";

export function invigorate(actor, target, die) {
  const { level, printing, intelligence, hitDice, uses, bonus } = actor;
  requireThat(
    integer(level) && level >= 3 && level <= 20 && integer(intelligence),
    "invalid wizard",
  );
  const current = printing === newSource;
  requireThat(current || printing === oldSource, "unsupported source");
  const count = current ? 3 : actor.spend;
  requireThat(current || count === 1 || count === 2, "invalid hit-die payment");
  requireThat(
    integer(hitDice) &&
      hitDice >= 0 &&
      integer(uses) &&
      uses >= 0 &&
      uses <= 2 + Math.floor((level - 1) / 4),
    "invalid budget",
  );
  requireThat(
    typeof bonus === "boolean" &&
      Number.isFinite(target.feet) &&
      target.feet >= 0 &&
      integer(target.temp) &&
      target.temp >= 0,
    "unknown cost or location",
  );
  if (
    !bonus ||
    actor.incapacitated ||
    !target.willing ||
    !target.visible ||
    target.feet > 30 ||
    (current ? uses === 0 : hitDice < count)
  )
    return null;
  const { faces, sum } = roll(count, die);
  const amount = Math.max(0, sum + intelligence),
    keep =
      target.temp > amount || (target.temp === amount && !target.replaceEqual);
  const active = !keep && amount > 0;
  return {
    faces,
    amount,
    after: {
      ...actor,
      bonus: false,
      hitDice: hitDice - (current ? 0 : count),
      uses: uses - Number(current),
    },
    temp: keep ? target.temp : amount,
    accepted: active,
    brightFeet: active ? 10 : 0,
    strengthChecks: active && !current,
    extraStrengthDamage: active && current ? intelligence : 0,
  };
}

// Only a hit with this still-active temporary HP grant can trigger the rider.
// The caller distinguishes the target's own turns and off-turn attacks.
export function empoweredStrike(
  grant,
  { sameGrant, temp, hit, strength, usedThisTurn },
) {
  return grant?.accepted &&
    sameGrant &&
    temp > 0 &&
    hit &&
    strength &&
    !usedThisTurn
    ? grant.extraStrengthDamage
    : 0;
}

const TYPES = new Set([
  "acid",
  "cold",
  "fire",
  "lightning",
  "poison",
  "thunder",
]);
export function adept({ level, printing, spell, type, convert }) {
  requireThat(
    [newSource, oldSource].includes(printing) &&
      integer(level) &&
      level > 0 &&
      level <= 20,
    "unknown release",
  );
  const active = level >= 3 && spell;
  const radiant =
    active &&
    convert &&
    TYPES.has(type) &&
    (type !== "poison" || printing === newSource);
  const outcome = radiant ? "radiant" : type;
  return {
    type: outcome,
    ignoreResistance: Boolean(
      active && printing === newSource && level >= 10 && outcome === "radiant",
    ),
  };
}

// A trigger is an observed reduction to zero, including a nonlethal one.
// Everyone in the area makes a save. There is no ally exclusion.
export function explosive(actor, event, die) {
  if (
    actor.printing !== newSource ||
    actor.level < 6 ||
    !actor.reaction ||
    actor.incapacitated ||
    actor.exploded ||
    !event.seen ||
    event.before <= 0 ||
    event.after !== 0 ||
    !(event.feet >= 0 && event.feet <= 60)
  )
    return null;
  requireThat(
    integer(actor.level) &&
      actor.level <= 20 &&
      integer(actor.dc) &&
      Array.isArray(event.area),
    "incomplete explosion",
  );
  const visit = new Set();
  for (const t of event.area) {
    requireThat(
      t.id &&
        !visit.has(t.id) &&
        Number.isFinite(t.feet) &&
        t.feet >= 0 &&
        typeof t.inArea === "boolean",
      "invalid geometry",
    );
    visit.add(t.id);
    if (t.inArea)
      requireThat(t.feet <= 10 && typeof t.saved === "boolean", "missing save");
  }
  const { faces, sum } = roll(Math.floor(actor.level / 2), die);
  return {
    faces,
    after: { ...actor, reaction: false, exploded: true },
    hits: event.area
      .filter((t) => t.inArea)
      .map((t) => ({
        id: t.id,
        type: "radiant",
        beforeResistance: t.saved ? 0 : sum,
      })),
  };
}
