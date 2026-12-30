// Conditional experiment, separate from the translation benchmark.
// Enrol a specific speaker, one available helper, and an independently
// established, paid cantrip choice. No access to the result when assigning.
struct Inputs {
  int first, second, guidance, uniform;
  int die(int faces) const {
    require((faces == 10 || faces == 12) && uniform >= 0 && uniform < 60,
            "pairing");
    return 1 + uniform * faces / 60;
  }
};
struct Reading {
  // [first d20, second d20, d4, before Knack, psionic face, uses spent,
  // total, negotiated price, delivered, guard groups, opened, last receipt]
  std::array<int, 12> v{};
  bool operator==(const Reading &o) const { return v == o.v; }
};
struct Support {
  Inputs rolls;
  int size;
  bool hero, help, guide;
  int helpAt = -1, through = -1;
  Reading row{};
  int check(int who, const Member &actor, int now) {
    require(who == (hero ? 3 : 2) && actor.hp > 0 && actor.exhaust == 0 &&
                actor.mod == (hero ? 6 : 11) && actor.floor == (hero ? 10 : 1),
            "unknown speaker");
    require(!help || helpAt == now - 6, "help expired");
    require(!guide || now < through, "concentration ended");
    int one = rolls.first, two = help ? rolls.second : 0,
        spell = guide ? rolls.guidance : 0;
    int raw = std::max({one, two, actor.floor}) + actor.mod + spell;
    int die = hero && raw < 20 ? rolls.die(size) : 0;
    int sum = raw + die;
    row.v = {one,   two,
             spell, raw,
             die,   int(die && sum >= 20),
             sum,   sum >= 20 ? 250 : 500};
    return row.v[7];
  }
  void finish(int paid, int admitted, int guards, int opened, int last) {
    require(row.v[7] == paid && admitted + paid == 1000 && guards == 2,
            "unsettled experiment");
    row.v[8] = admitted;
    row.v[9] = guards;
    row.v[10] = opened;
    row.v[11] = last;
  }
};
