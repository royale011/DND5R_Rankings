// The bridge scout, pool guards, and the messenger on the stairs are
// different individuals. No archer can warn Klarg by damaging a PC.
import assert from "node:assert/strict";
import { feet, at } from "./den_board.mjs";

export function poolTurns(state) {
  const {
    start,
    emit,
    dice,
    roll,
    day,
    guards,
    live,
    seen,
    neighbors,
    choose,
    turn,
    move,
    hit,
    now,
    grid,
    board,
    damage,
    modern,
    clock,
  } = state;
  const alert = {
    bridge: null,
    watchSeen: false,
    run: null,
    reported: null,
    poolSight: false,
    opposition: false,
  };
  function retreat(g, target, why) {
    const before = g.pos,
      free = turn.left();
    const leg = board.walk({
      start: g.pos,
      remain: free,
      allies: guards()
        .filter((k) => k !== g)
        .map((w) => w.pos),
      enemy: state.people.map((w) => w.pos),
      forbidden: [],
      goal: (q) => feet(grid, q, target),
    });
    if (leg.paid) {
      // Nimble Escape explicitly covers leaving a threatened square.
      emit(
        "run",
        why,
        leg.path,
        leg.paid,
        free,
        live()
          .filter((w) => seen(w, g))
          .map((w) => w.id),
      );
      g.pos = leg.p;
    }
    if (!at(g.pos, target)) return false;
    assert.ok(leg.paid <= free);
    if (why === "watch") {
      alert.bridge = now();
      emit("alert-pools", g.id, before, g.pos, alert.bridge);
    } else {
      alert.run = {
        by: g.id,
        depart: now(),
        due: now() + 6,
        hp: g.hp,
        budget: g.budget,
      };
      g.left = true;
      emit("on-stairs", g.id, g.pos, alert.run);
    }
    return true;
  }
  function update() {
    if (alert.run && alert.run.due <= now() && alert.reported === null) {
      alert.reported = alert.run.due;
      emit("alert-chief", alert.run.by, alert.reported);
    }
    if (!alert.poolSight) {
      const active = guards().filter(
        (g) => g.id !== "bridge" && live().some((q) => seen(g, q)),
      );
      if (active.length) {
        alert.poolSight = true;
        emit(
          "spotted",
          active.map((q) => q.id),
        );
      }
    }
  }
  function startFight(g, how) {
    if (g.id !== "bridge" && !alert.opposition) {
      alert.opposition = true;
      emit("pools-contact", g.id, how);
    }
  }
  function guard(g) {
    g.reaction = true;
    if (g.id === "bridge" && alert.bridge === null) {
      const sight = live()
        .filter((w) => seen(g, w))
        .map((w) => w.id);
      if (!alert.watchSeen && !sight.length) return;
      if (!alert.watchSeen) {
        alert.watchSeen = true;
        emit("watch-sees", sight);
      }
      g.revealed = true;
      retreat(g, [19, 7, 0], "watch");
      return;
    }
    if (!alert.poolSight && !alert.opposition && alert.bridge === null) return;
    if (
      g.id === (start.emissary ?? "courier") &&
      (alert.opposition ||
        (!start.awaitClash && live().some((w) => seen(g, w))))
    ) {
      if (!alert.opposition) startFight(g, "confronting");
      retreat(g, [22, 9, 0], "courier");
      return;
    }
    const target = choose(
      live().filter((w) => seen(g, w)),
      "step",
      (w) => feet(grid, w.pos, g.pos),
    );
    if (!target) {
      // No one has reported an exact target in the dark. Only move as
      // far as the reported doorway until a target is actually seen.
      if (alert.bridge !== null || alert.opposition)
        move(g, (q) => feet(grid, q, [19, 6, 0]));
    } else if (g.label === "Wolf" || feet(grid, target.pos, g.pos) <= 10) {
      move(g, (q) => feet(grid, q, target.pos));
    }
    const possible = live().some(
      (w) => seen(g, w) && (g.label !== "Wolf" || neighbors(g, w)),
    );
    if (!possible) return;
    startFight(g, "hostile");
    hit(g, 0);
  }
  return { guard, alert, update, startFight };
}
