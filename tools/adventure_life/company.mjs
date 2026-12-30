// Fresh 1A party. One custody and resource account per person, including when
// the same class and the same sheet occur twice. Initial inventory only.
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { resolve } from "node:path";
import { pathToFileURL } from "node:url";
export const root = resolve(process.env.LC, "level-one");
export const edition = readFileSync(resolve(root, "address"), "utf8");
export const link = (k) =>
  import(pathToFileURL(resolve(root, edition, "adventure", k + ".mjs")));
const read = (k) =>
  JSON.parse(readFileSync(resolve(root, edition, "adventure", k + ".json")));
const { openParty } = await link("party_source");
const { createInformationState, createInformationResolver } =
  await link("information");
const { Dice } = await link("native");
export const data = read("supplies"),
  roster = read("lineup");
const channels = ["slot", "cantrip"];
const dancing = {
  level: 0,
  rule: "XPHB:5etools-src/data/spells/spells-xphb.json#/spell/87",
};
export function pricedSymbol(holder, item, component) {
  const priced = data.spells.Bless.components.m;
  return (
    !!item &&
    item.owner === holder &&
    item.print === data.symbol.hash &&
    item.cp === data.symbol.cp &&
    item.inHand &&
    component.text === priced.text &&
    component.minCp === priced.cost &&
    component.minCp <= item.cp &&
    !component.consumed
  );
}
export function company(j, role) {
  const [seed, slot, team] = roster.companions[j];
  const [[hero]] = roster.picks[role];
  const picks = team.with(slot, hero);
  const positions = [
    [-5, -5, 0],
    [-5, 5, 0],
    [0, -5, 0],
    [0, 5, 0],
  ];
  const ids = team.map((_, i) => "seat" + i);
  const kit = picks.map((k) => data.kits[k.split(":")[0]]);
  const clock = { now: 0, turn: null };
  const sources = kit.map((z, i) => {
    const have = new Map(z.items.map(([g, n]) => [g, n]));
    const held = (n) => have.get(n) > 0;
    const implementsMagic = z.cls === "Artificer" && held("Tinker's Tools");
    const focus = () =>
      held("Crystal") ||
      held("Flute") ||
      held("Orb") ||
      held("Spellbook") ||
      held("Sprig of Mistletoe") ||
      (z.cls === "Druid" && held("Quarterstaff"));
    const row = {
      have,
      held,
      revision: 0,
      ac: z.baseAC,
      ammo: 20 * (have.get("Arrows (20)") || 0),
      armorUntil: 0,
      freeHand: true,
      inHand: implementsMagic ? "Tinker's Tools" : null,
    };
    row.symbol = held("Amulet")
      ? {
          owner: ids[i],
          cp: data.symbol.cp,
          print: data.symbol.hash,
          inHand: true,
        }
      : null;
    row.inventory = {
      read: () => ({
        revision: row.revision,
        freeHand: row.freeHand,
        canSpeak: true,
        wearingArmor: !!z.armor && held(z.armor),
        wearingShield: z.shield && held("Shield"),
      }),
      allows: (spell, parts) =>
        (!parts.somatic ||
          row.freeHand ||
          (parts.materials.length > 0 && implementsMagic)) &&
        parts.materials.every(
          (m) =>
            pricedSymbol(ids[i], row.symbol, m) ||
            (!m.minCp &&
              !m.consumed &&
              ((m.focusOrPouchAllowed &&
                (focus() ||
                  implementsMagic ||
                  (row.symbol?.inHand && row.symbol.owner === ids[i]))) ||
                (m.text === "Artificer spellcasting tool in hand" &&
                  implementsMagic &&
                  row.inHand === "Tinker's Tools"))),
        ),
      artificerFocus: (id) =>
        id === ids[i] &&
        implementsMagic &&
        held("Tinker\x27s Tools") &&
        row.inHand === "Tinker's Tools"
          ? { uid: "Tinker's Tools|XPHB", held: true, proficient: true }
          : null,
    };
    return row;
  });
  const dice = new Dice(seed),
    rd = picks.map((_, i) => new Dice(seed ^ (0x94d0796 * (i + 1))));
  const members = picks.map((pick, i) => ({
    id: ids[i],
    pick,
    lastLongRestFinished: null,
    inventory: sources[i].inventory,
  }));
  const party = openParty({
    members,
    clock: () => clock.now,
    dice,
    createInformationState,
    currentTurn: (a) => (a === clock.turn?.a ? clock.turn : null),
    bindInformation: (state) =>
      createInformationResolver({ state, adapters: { now: () => clock.now } }),
  });
  const receipts = [],
    persons = party.actors.map((m, i) => {
      const a = m.actor,
        cls = kit[i].cls;
      assert.equal(cls, a.p.cls);
      assert.equal(a.p.level, 1);
      assert.equal(m.id, ids[i]);
      assert.equal(a.hd, 1);
      assert.deepEqual(a.slots, a.p.slots);
      return {
        a,
        i,
        cls,
        id: m.id,
        m,
        h: sources[i],
        kit: kit[i],
        pos: positions[i],
        alive: true,
        ko: 0,
        prone: false,
      };
    });
  function offer(who, name) {
    const { m, id, a } = who;
    const rule =
      name === "Dancing Lights"
        ? dancing
        : name === "Guidance"
          ? { level: 0 }
          : data.spells[name];
    assert.ok(rule);
    if (who.ko || a.dead || a.hp <= 0) return null;
    const lane = rule.level === 0 ? "cantrip" : "slot";
    const choices = m.sourceInventory.filter(
      (x) =>
        x.resource === name &&
        x.families?.includes(lane) &&
        x.basis !== "pact-tome",
    );
    for (const source of choices) {
      const request = {
        actorId: id,
        claim: {
          grantId: source.grantId,
          spell: name,
          route: lane,
          rank: rule.level,
        },
      };
      const before = m.io.snapshot();
      const quotes = m.io.enumerate(request, before);
      if (quotes.length) {
        const [choice] = quotes;
        assert.equal(choice.cost.rank, rule.level);
        assert.equal(choice.cost.duration, 6);
        const [owner, printed] = JSON.parse(source.grantId);
        assert.equal(owner, id);
        assert.equal(printed, m.selection);
        return {
          request,
          token: { ...choice, expectedVersion: before.version },
          before,
        };
      }
    }
    return null;
  }
  function act(who, name, target) {
    const { m, a, id } = who;
    assert.equal(clock.turn?.a, a);
    const q = offer(who, name);
    if (!q) return false;
    const { token, before, request } = q,
      cost = token.cost;
    assert.ok(channels.includes(cost.route));
    if (name === "Guidance")
      assert.equal(
        cost.printRef.sourceId,
        "XPHB:5etools-src/data/spells/spells-xphb.json#/spell/171",
      );
    else
      assert.equal(
        cost.printRef.sourceId,
        name === "Dancing Lights" ? dancing.rule : data.spells[name].rule,
      );
    assert.ok(!clock.turn[cost.channel]);
    assert.ok(cost.route !== "slot" || !a.slotTurn);
    assert.ok(m.io.commit(request, token));
    const after = m.io.snapshot().state,
      rank = cost.slotRank;
    assert.deepEqual(
      after.slots,
      before.state.slots.map((v, i) => v - Number(rank === i + 1)),
    );
    assert.equal(
      !!after.bonus,
      cost.channel === "bonus" ? false : !!before.state.bonus,
    );
    clock.turn[cost.channel] = true;
    receipts.push([
      clock.now,
      id,
      target,
      name,
      cost.route,
      rank,
      before.state.slots,
      after.slots,
      cost.grantId,
      cost.channel,
    ]);
    return true;
  }
  function next(who) {
    who.a.round();
    clock.turn = { a: who.a, main: false, bonus: false };
  }
  function leave() {
    for (const w of persons) {
      if (w.kit.armor || !w.a.prepared.has("Mage Armor")) continue;
      next(w);
      assert.ok(w.h.held("Spellbook"));
      assert.ok(act(w, "Mage Armor", w.id));
      w.h.armorUntil = clock.now + 28800;
      w.h.ac = 13 + w.a.p.stat[1];
      clock.now += 6;
      clock.turn = null;
    }
    clock.now += 4 * 3600;
    for (const w of persons) if (w.a.slotTurn) w.a.slotTurn = false;
  }
  return {
    j,
    seed,
    role,
    slot,
    picks,
    persons,
    party,
    clock,
    receipts,
    next,
    offer,
    act,
    leave,
    day: { r: dice, rd },
    ids,
  };
}
