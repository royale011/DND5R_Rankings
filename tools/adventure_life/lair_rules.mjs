// Only the printed creature, chapter victory conditions and agreed 5R
// initiative differ here. No hidden threshold feeds the party's decisions.
import { feet, at } from "./den_board.mjs";
export const behind = (p) => p[0] >= 24 && p[1] >= 13;
export const caughtOffGuard = (alarm, w) =>
  alarm && 10 + w.a.p.mod.Perception < 14;
export const inCover = (a, b) => behind(b) && !behind(a);
export function kitFor(g, modern, feet, held, melee) {
  if (!modern)
    return melee
      ? "Morningstar"
      : g.budget > 0 && feet <= 120
        ? "Javelin"
        : null;
  if (feet <= 10) return held && g.budget > 0 ? "Light Hammer" : "Grab";
  return feet <= 60 && g.budget > 1 ? "Light Hammer" : null;
}
export function chiefTurns(state) {
  const {
    guards,
    live,
    grid,
    seen,
    move,
    hit,
    choose,
    roll,
    emit,
    floor,
    board,
    release,
    held,
    left,
  } = state;
  const exit = { attempts: 0, escaped: false, bound: false };
  function escape(g) {
    if (held()) release("withdraw");
    if (!exit.bound && !at(g.pos, floor.crack)) {
      const possible = board.walk({
        start: g.pos,
        remain: left(),
        allies: [],
        enemy: state.people.map((w) => w.pos),
        forbidden: [floor.pit],
        goal: (q) => feet(grid, q, floor.crack),
      });
      if (!possible.paid) {
        emit("blocked");
        return;
      }
      // Pay the Disengage action before leaving reach. An already
      // restrained creature instead spends its action trying to get loose.
      emit("break-away", possible.path, possible.paid, left());
      g.pos = possible.p;
    }
    if (!at(g.pos, floor.crack)) return;
    const n = roll(20, "chimney");
    const escaped = n + 2 >= 10;
    emit("squeeze", g.id, n, 2, exit.bound, escaped);
    exit.attempts++;
    exit.bound = g.bound = !escaped;
    if (escaped) {
      g.left = true;
      exit.escaped = true;
    }
  }
  function guard(g) {
    g.reaction = true;
    const main = g.id === "Klarg";
    if (main && guards().length === 1) {
      escape(g);
      return;
    }
    const captive = main ? held() : null;
    const t = captive?.a.hp
      ? captive
      : choose(
          live().filter((w) => seen(g, w)),
          "step",
          (w) => feet(grid, w.pos, g.pos) - 5 * Number(!!w.attackSeen),
        );
    const reach = main && state.modern ? 10 : 5;
    const range = t && feet(grid, t.pos, g.pos);
    if (
      !t ||
      (range > reach &&
        (g.label === "Wolf" ||
          main ||
          (!g.budget && g.budget !== null) ||
          range <= 10))
    ) {
      const goal = t?.pos ?? [22, 11, 0];
      if (main && captive) release("move");
      if (move(g, (q) => Math.max(0, feet(grid, q, goal) - reach)))
        g.hiding = false;
    }
    if (live().some((w) => seen(g, w))) hit(g, 0);
  }
  return { guard, exit };
}
