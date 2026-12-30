// The controller still plays the actual approach. Stop after bargaining
// but before the next poll commits an offer. Do not share live characters.
const address = JSON.parse(process.argv[4]);
const native = await import(pathToFileURL(join(root, '..', address[2], 'adventure', 'native.mjs')));
const roll = native.Dice.prototype.uniform;
let draws = 0;
native.Dice.prototype.uniform = function (...args) {
  draws++;
  return roll.apply(this, args);
};
const cache = new Map();
const checking = process.argv[5] === 'audit';
const together = process.argv[6] === 'group';
const normal = (x) => {
  let row = JSON.stringify(x);
  for (const [i, name] of address.entries()) row = row.replaceAll(name, '<bundle-' + (i === 3 ? 1 : i) + '>');
  return row;
};
function rows(list) {
  return list
    .map((x) => {
      const row = normal(x);
      return String(row.length) + ':' + row;
    })
    .join('');
}
function compatible(history) {
  // The clerk uses the new price. The exact roll and total stay in that
  // branch's own event history, including the mutation before completion.
  return history.map((event) => {
    if (event.adapterId !== 'bargain' || !event.information?.length) return event;
    return {
      ...event,
      information: event.information.map((row) => {
        if (row.skill !== 'Charisma (Persuasion)') return row;
        const { total, faces, ...rest } = row;
        assert.equal(faces.length, 1);
        assert.equal(total, Math.max(row.minimum, ...faces) + row.modifier - 2 * row.exhaustion);
        assert.equal(total >= row.dc, row.success);
        return rest;
      }),
    };
  });
}
function execute(q) {
  draws = 0;
  const { term, spokesperson, feet, seed } = q;
  const e = openColumn({
      seed,
      authorizer: spokesperson,
      mealPolicy: term === 'bargain' ? 'none' : 'dragon',
    }),
    a = e.authority;
  const members = a.party.actors;
  const copy = () =>
    Object.fromEntries(
      members.map(({ id, actor: b }) => [
        id,
        [
          b.hp,
          b.p.hp,
          b.hd,
          b.slots.slice(),
          b.di,
          !!b.used.has('recovery'),
          id === 'warlock' ? members.find((m) => m.id === id).magicalCunning.view().usage : null,
        ],
      ]),
    );
  const start = copy(),
    order = a.session.audit().find((r) => r.adapterId === 'order' && r.type === 'world').at;
  const t = order + Math.ceil(feet / 20) * 6;
  a.advance(t);
  const flow = schedule(e, { terms: term, until: t + 9600 });
  const atCut = flow.next();
  assert(!atCut.done && a.session.now === t + 36);
  const prefix = a.session.audit();
  const price = prefix.find((r) => r.type === 'completion' && r.adapterId === 'bargain')?.information[0];
  assert.equal(!!price, term === 'bargain');
  assert.equal(draws, price ? 1 : 0);
  const key = JSON.stringify([
    term,
    spokesperson,
    feet,
    atCut.value,
    start,
    copy(),
    a.session.verificationHeader(),
    compatible(prefix),
    a.inspect(),
  ]);
  // Session state is private, and unchanged by reading the complete inspector.
  // Only terminal, immutable output may follow this memoization route.
  const joint = together && cache.has(key);
  if (!joint) {
    const paid = draws;
    assert(flow.next().done);
    a.advance(a.session.verificationHeader().deadline.at);
    assert.equal(draws, paid, 'post-cut randomness disables the entire comparison');
    assert.deepEqual(a.session.assessment().executionFaults, []);
    const r = a.inspect(),
      history = a.session.audit();
    const terms = history.filter(
      (v) =>
        v.type === 'completion' &&
        ['hail', 'bargain', 'accept-price', 'promise-dragon'].includes(v.adapterId),
    );
    const admissions = r.firstAdmissions;
    const guards = r.guards.filter((g) => g.safe).length;
    const delivered = r.accepted.delivered.length;
    const score = a.contract().value;
    assert.equal(
      new Set([...r.guards.flatMap((g) => g.members.map((m) => m.id)), ...r.eaten, ...r.accepted.delivered])
        .size,
      1008,
    );
    assert.ok(Math.abs(score - (guards * 0.275 + (0.45 * delivered) / 1000)) < 1e-8);
    const outcome = {
      order,
      t,
      paid: r.eaten.length,
      delivered,
      guards,
      debt: !!r.debt?.outstanding,
      score,
      start,
      end: Math.max(...admissions.map((x) => x[1])),
      spellPassengers: r.spellPassengers.length,
      opened: r.openedAt,
      rolls: terms.map((x) => [x.adapterId, x.at]),
      receipt: createHash('sha256')
        .update(JSON.stringify([r.firstAdmissions, r.guards, r.eaten]))
        .digest('hex'),
      rankEligible: false,
    };
    assert(r.closed);
    assert.deepEqual(start, copy());
    const tail = checking
      ? rows([
          ...history.slice(prefix.length),
          [a.session.totals(), r, a.contract(), copy(), a.session.assessment()],
        ])
      : null;
    cache.set(key, { result: JSON.stringify(outcome), count: history.length, tail, owner: seed });
  }
  const item = cache.get(key);
  const proof = checking
    ? [
        item.count,
        createHash('sha256')
          .update(rows([a.session.verificationHeader(), ...prefix]))
          .update(item.tail)
          .digest('hex'),
      ]
    : null;
  return [{ q, price, ...JSON.parse(item.result) }, proof, item.owner, +joint];
}
for (const q of JSON.parse(process.argv[2])) console.log(JSON.stringify(execute(q)));
