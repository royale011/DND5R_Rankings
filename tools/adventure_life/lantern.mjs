// A lit object and its fuel are unique. Surrendering it to another carrier
// never grants an extra action or a second copy of the light.
import assert from "node:assert/strict";
export function lamp(p, fuel, now) {
  let physical = ["Torch", "Lamp", "Hooded Lantern"].includes(fuel.method);
  const origin = p.find((w) => w.id === fuel.id);
  let holder = origin,
    ground = null,
    extinct = false;
  let until = fuel.until,
    name = fuel.method,
    range = fuel.dim,
    primary = fuel.bright;
  let points = null;
  const knownWet = new Set();
  const events = [];
  const note = (what, ...extra) => events.push([now(), what, ...extra]);
  const carriedBy = (w) => physical && holder === w && !extinct;
  const location = () => holder?.pos ?? ground;
  const reserve = (w) =>
    w.h.held("Shield") ||
    w.h.held("Greataxe") ||
    (w.h.ammo > 0 && (w.h.held("Shortbow") || w.h.held("Longbow")));
  const available = (w) => !reserve(w) && w.a.hp > 0 && !w.a.dead;
  // At the staging area the travelers can meet before they enter the
  // corridor. One deliberate transfer takes a complete turn. They have
  // not seen the snake, bridge runner, or a future saving throw.
  function arrange(clock, first) {
    if (!physical || !reserve(origin)) return;
    const supplier =
      p
        .filter(available)
        .sort(
          (a, b) =>
            Number(!!a.h.inHand) - Number(!!b.h.inHand) ||
            b.a.hp / b.a.p.hp - a.a.hp / a.a.p.hp,
        )[0] ?? first;
    if (!supplier || supplier === origin) return;
    assert.ok(!supplier.a.dead && supplier.a.hp && origin.a.hp > 0);
    clock.now += 6;
    holder = supplier;
    note("handover", origin.id, holder.id, 6);
  }
  function down(w) {
    if (!carriedBy(w)) return;
    ground = w.pos;
    holder = null;
    note("dropped", w.id, ground);
  }
  function surge(risk) {
    for (const x of risk) knownWet.add(x.id);
    if (!physical || extinct) return;
    const point = location();
    if (
      (holder && risk.includes(holder)) ||
      (!holder && point[0] >= 11 && point[1] < 12)
    ) {
      extinct = true;
      note("water", holder?.id ?? null, point);
    }
  }
  function release(w, turn, why) {
    if (!carriedBy(w)) return true;
    if (!turn || turn.interaction || w.pos[0] > 10 || w.pos[1] > 6)
      return false;
    turn.interaction = true;
    ground = w.pos;
    holder = null;
    note("set-down", w.id, ground, why);
    return true;
  }
  function active() {
    return (
      !extinct &&
      now() < until &&
      (!points || holder.a.con === "Dancing Lights")
    );
  }
  function visible(distance, point, bright) {
    if (!active()) return false;
    if (points)
      return (
        !bright &&
        points.some(
          (p) => distance(p, point) <= 10 && distance(p, holder.pos) <= 120,
        )
      );
    return distance(location(), point) <= (bright ? primary : range);
  }
  // After observation of a real lighting loss, one legal recovery per owner.
  // Only an unexposed bundle can prove a dry spare and a working tinderbox.
  const attempted = new Set();
  function restore(u, w, turn) {
    if (active() || attempted.has(w.id) || (!extinct && !points)) return false;
    if (!w.a.hp || w.a.dead) return false;
    const dry = !knownWet.has(w.id);
    const pack =
      ["Explorer's Pack", "Dungeoneer's Pack"].find((q) => w.h.held(q)) ??
      (w.h.have.get("Torch") === 10 && w.h.held("Tinderbox") ? "Torch" : null);
    const offer = (spell, concentration = false) => {
      if (concentration && w.a.con) return null;
      return u.offer(w, spell);
    };
    const flame = offer("Produce Flame"),
      dance = offer("Dancing Lights", true);
    let how, extras;
    if (flame || dance) {
      const ticket = flame ?? dance;
      how = flame ? "Produce Flame" : "Dancing Lights";
      assert.ok(
        ticket.token.cost.rank === 0 &&
          ticket.token.cost.duration === 6 &&
          ticket.token.cost.slotRank === null,
      );
      if (!u.act(w, how, w.id)) throw Error("missing cantrip");
      until = now() + (flame ? 600 : 60);
      if (flame) w.flame = true;
      if (dance && !flame) assert.equal(w.a.con, "Dancing Lights");
      physical = false;
      points = flame
        ? null
        : [
            [10, 6],
            [11, 6],
            [11, 8],
            [11, 10],
          ];
      extras = [
        ticket.request.claim.grantId,
        points,
        ticket.token.cost.channel,
      ];
      range = flame ? 40 : 10;
      primary = flame ? 20 : 0;
    } else if (dry && pack && w.a.bonus && !w.h.inHand && !w.h.held("Shield")) {
      w.spentLight ??= new Map();
      const before = 10 - (w.spentLight.get("Torch") ?? 0);
      if (!before) return false;
      w.spentLight.set("Torch", 11 - before);
      w.h.revision++;
      turn.interaction = true;
      // Recover the two real objects and ignite a dry torch. The owner
      // is no longer shooting, casting or administering aid this turn.
      u.clock.turn.main = true;
      u.clock.turn.bonus = true;
      w.a.bonus = false;
      how = "Torch";
      extras = [pack, before, before - 1];
      until = now() + 3600;
      points = null;
      physical = true;
      range = 40;
      primary = 20;
    } else return false;
    holder = w;
    ground = null;
    name = how;
    extinct = false;
    attempted.add(w.id);
    note("relit", w.id, w.pos, how, extras, until);
    return true;
  }
  return {
    arrange,
    carriedBy,
    location,
    down,
    surge,
    release,
    active,
    restore,
    visible,
    flame: (w) => active() && name === "Produce Flame" && holder === w,
    report: () => ({
      method: fuel.method,
      physical,
      initial: origin.id,
      holder: holder?.id ?? null,
      ground,
      extinct,
      events,
    }),
  };
}
