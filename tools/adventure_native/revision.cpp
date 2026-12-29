// Matched rehearsal on a frozen role assignment. The spell loadout contrast
// and the diagnostic d12-to-d10 edit are independent experiments.
#define T5_LIBRARY
#define T5_INTERVENTION
#include "column.cpp"
#include <chrono>
#include <mutex>

using Timer = std::chrono::steady_clock;
double elapsed(Timer::time_point t) {
  return std::chrono::duration<double>(Timer::now() - t).count();
}
struct Scenario {
  int inventory;
  bool candidate;
  Inputs dice;
};
struct Receipt {
  Reading value;
  int motion;
  bool operator==(const Receipt &v) const {
    return value == v.value && motion == v.motion;
  }
};
using Records = std::vector<Receipt>;
constexpr int panel = 2 * 2 * 20 * 20 * 60;
constexpr int buckets = 32;
using RecordsByRoute = std::array<string, buckets>;

Scenario describe(int ix) {
  int u = ix % 60;
  ix /= 60;
  int y = 1 + ix % 20;
  ix /= 20;
  int x = 1 + ix % 20;
  ix /= 20;
  return {ix / 2, bool(ix % 2), {x, y, 0, u}};
}
int cohort(int old, bool hero, bool aid, bool guide, bool cheaper) {
  return ((((old * 2 + int(hero)) * 2 + int(aid)) * 2 + int(guide)) * 2 +
          int(cheaper));
}

struct Run {
  Cards heroes, ref;
  // We retain the exact physical receipt for every reachable equivalence
  // class. Per-check dice, spell and class resource debits stay disaggregated.
  RecordsByRoute outputs;
  std::array<std::once_flag, buckets> created;
  explicit Run(Cards base, Member replacement) : heroes(base), ref(base) {
    require(replacement.mod == 2 && replacement.floor == 1 &&
                replacement.speed == 30 && replacement.hp > 3,
            "different reference");
    for (int i = 0; i < 2; ++i) {
      ref[i][3] = replacement;
      if (i) {
        ref[i][3].hp -= 3;
        auto &m = ref[i][3];
        m.raw = "3 " + num(m.hp) + " " + num(m.maximum) + " 17 2 1 0 0 30";
      }
    }
  }
  Receipt one(Scenario s, int sides, bool aid = true, bool guide = false) {
    // Seat 3 is either a Soulknife or the ordinary replacement. The latter
    // party declares the Warlock with +11, never the reserve with +2.
    int speaker = s.candidate ? 3 : 2;
    Case q({0, s.inventory, 1, speaker, 1, 60, 1000, 0, 9600, 72000, 1, -1, 0,
            0, 0, 0, 1, 18});
    Support support{s.dice, sides, s.candidate, aid, guide};
    const auto &hand = (s.candidate ? heroes : ref)[s.inventory];
    auto record = Mission(q, hand, support).run("registered-intervention");
    int route =
        cohort(s.inventory, s.candidate, aid, guide, support.row.v[7] == 250);
    std::call_once(created[route], [&] { outputs[route] = record; });
    require(outputs[route] == record, "different physical continuation");
    return {support.row, route};
  }
};

template <class F> void parallel(int n, int jobs, F evaluate) {
  std::atomic<int> next{0};
  std::atomic<bool> stop{false};
  auto main = [&]() {
    try {
      while (!stop) {
        int k = next.fetch_add(1);
        if (k >= jobs)
          break;
        evaluate(k);
      }
    } catch (const std::exception &e) {
      stop = true;
      std::cerr << e.what() << "\n";
    }
  };
  std::vector<std::thread> pool;
  for (int i = 1; i < n; ++i)
    pool.emplace_back(main);
  main();
  for (auto &t : pool)
    t.join();
  require(!stop, "unverified intervention");
}
static_assert(sizeof(int) == 4 && sizeof(Receipt) == 52);
void save(const fs::path &file, const Records &out) {
  require(!fs::exists(file), "existing receipt");
  std::ofstream stream(file, std::ios::binary);
  stream.exceptions(std::ios::failbit | std::ios::badbit);
  stream.write(reinterpret_cast<const char *>(out.data()),
               out.size() * sizeof(Receipt));
  stream.close();
}
Records read(const fs::path &file, int n) {
  Records rows(n);
  std::ifstream in(file, std::ios::binary);
  in.read(reinterpret_cast<char *>(rows.data()), n * sizeof(Receipt));
  require(in && in.peek() == EOF, "bad record count");
  return rows;
}
void store(const fs::path &root, const RecordsByRoute &bank) {
  for (int i = 0; i < buckets; ++i)
    if (!bank[i].empty()) {
      std::ofstream f(root / (num(i) + ".trace"), std::ios::binary);
      f.exceptions(std::ios::badbit | std::ios::failbit);
      f << bank[i];
      f.close();
    }
}

void edit(Run &run, const fs::path &dir, int workers) {
  auto t = Timer::now();
  Records before(panel);
  parallel(workers, panel,
           [&](int ix) { before[ix] = run.one(describe(ix), 12); });
  auto basePath = dir / "before.bin";
  save(basePath, before);
  double initial = elapsed(t);
  const auto start = Timer::now();
  auto old = read(basePath, panel);
  require(old == before, "stale baseline");
  auto result = old;
  const double loaded = elapsed(start);
  int trigger = 0, changed = 0, paid = 0, first = -1;
  List pending;
  for (int j = 0; j < panel; j++) {
    auto &a = result[j].value.v;
    auto q = describe(j);
    if (!q.candidate || !a[4])
      continue;
    ++trigger;
    int face = q.dice.die(10);
    if (face == a[4])
      continue;
    ++changed;
    int sum = a[3] + face;
    if ((sum >= 20) != bool(a[5])) {
      pending.push_back(j);
      ++paid;
    } else {
      a[4] = face;
      a[6] = sum;
    }
  }
  const double filtered = elapsed(start);
  require(!pending.empty(), "no change in payment");
  // Deliver the first branch only after a second, independent full replay.
  first = pending.front();
  auto witness = describe(first);
  auto firstResult = run.one(witness, 10);
  Run check(run.heroes, run.ref[0][3]);
  auto other = check.one(witness, 10);
  require(firstResult == other &&
              firstResult.value.v[8] != before[first].value.v[8] &&
              check.outputs[other.motion] == run.outputs[firstResult.motion],
          "bad first difference");
  result[first] = firstResult;
  const double preview = elapsed(start);
  parallel(workers, int(pending.size()) - 1, [&](int k) {
    int i = pending[k + 1];
    result[i] = run.one(describe(i), 10);
  });
  const auto dst = dir / "updated.bin";
  save(dst, result);
  require(read(dst, panel) == result, "changed output");
  const double ready = elapsed(start);
  auto independent = Timer::now();
  Run fresh(run.heroes, run.ref[0][3]);
  Records full(panel);
  parallel(workers, panel,
           [&](int k) { full[k] = fresh.one(describe(k), 10); });
  save(dir / "independent.bin", full);
  require(result == full && fresh.outputs == run.outputs,
          "failed independent replay");
  const double actual = elapsed(independent);
  store(dir, run.outputs);
  std::cout << "{\"baseline\":" << initial << ",\"slots\":" << panel
            << ",\"eligible\":" << trigger << ",\"changedFaces\":" << changed
            << ",\"physical\":" << paid << ",\"first\":" << first
            << ",\"restore\":" << loaded << ",\"filtered\":" << filtered
            << ",\"preview\":" << preview << ",\"ready\":" << ready
            << ",\"independent\":" << actual
            << ",\"includingProof\":" << elapsed(start) << "}\n";
}

void tactics(Run &run, const fs::path &dir, int workers) {
  const auto tick = Timer::now();
  // Register the complete chain once per physically distinct suffix. The
  // independent verification below expands fresh draws without this table.
  std::array<Receipt, buckets> sample{};
  for (int old = 0; old < 2; old++)
    for (bool hero : {false, true})
      for (bool aid : {false, true})
        for (bool guide : {false, true})
          for (bool succeed : {false, true}) {
            auto v = run.one({old, hero, {succeed ? 20 : 1, 1, 1, 0}}, 12, aid,
                             guide);
            require(v.motion == cohort(old, hero, aid, guide, succeed),
                    "invalid anchor");
            sample[v.motion] = v;
          }
  Records all(panel * 4 * 2);
  parallel(workers, panel, [&](int i) {
    for (int g = 0; g < 4; g++)
      for (int acting = 0; acting < 2; acting++) {
        auto q = describe(i);
        q.dice.guidance = g + 1;
        Support ledger{q.dice, 12, q.candidate, true, bool(acting)};
        ledger.helpAt = 36;
        ledger.through = acting ? 84 : -1;
        const int who = q.candidate ? 3 : 2;
        int payment = ledger.check(who, run.heroes[q.inventory][who], 42);
        int route = cohort(q.inventory, q.candidate, true, bool(acting),
                           payment == 250);
        Receipt row = sample[route];
        std::copy_n(ledger.row.v.begin(), 8, row.value.v.begin());
        all[8 * i + 2 * g + acting] = row;
      }
  });
  save(dir / "policy.bin", all);
  auto expanded = elapsed(tick);
  // Additional draws not used to choose the policy. Vary whether assistance
  // and the cantrip are available; an unused option never changes the roll.
  Records hold(256 * 2 * 2 * 2 * 2);
  parallel(workers, 256, [&](int j) {
    Dice rng(2500293u + uint32_t(j) * 317u);
    int u = 0;
    do {
      u = rng.d20();
    } while (u > 18);
    Inputs dice{rng.d20(), rng.d20(), 1 + (rng.d20() - 1) / 5,
                (rng.d20() - 1) * 3 + (u - 1) % 3};
    for (int v = 0; v < 16; v++) {
      Scenario q{v / 8, bool(v & 4), dice};
      auto r = run.one(q, 12, v & 2, v & 1);
      hold[j * 16 + v] = r;
      require(r.value.v[8] == sample[r.motion].value.v[8],
              "different transfer");
    }
  });
  save(dir / "held.bin", hold);
  store(dir, run.outputs);
  std::cout << "{\"positions\":" << all.size() << ",\"held\":" << hold.size()
            << ",\"expandS\":" << expanded << ",\"totalS\":" << elapsed(tick)
            << "}\n";
}
int main(int argc, char **argv) {
  try {
    require(argc == 5, "use revision workers cards work edit|strategy");
    int n = std::stoi(argv[1]);
    require(n > 0 && n <= 16, "workers");
    const fs::path out(argv[3]);
    require(fs::create_directory(out), "new destination");
    auto roster = cards(argv[2]);
    std::ifstream fin(fs::path(argv[2]).parent_path() / "replacement.txt");
    string line;
    require(bool(getline(fin, line)), "missing replacement");
    auto v = parse(line);
    require(v.size() == 9 && v[0] == 3 && v[1] == v[2] && v[3] == 17 &&
                v[5] == 1 && v[6] == 0 && v[7] == 0,
            "replacement");
    Run r(roster,
          Member{v[1], v[2], v[3], v[4], v[5], v[6], v[7], v[8], {}, line});
    if (string(argv[4]) == "edit")
      edit(r, out, n);
    else if (string(argv[4]) == "strategy")
      tactics(r, out, n);
    else
      throw std::runtime_error("unrecognized experiment");
    return 0;
  } catch (const std::exception &e) {
    std::cerr << e.what() << "\n";
    return 2;
  }
}
