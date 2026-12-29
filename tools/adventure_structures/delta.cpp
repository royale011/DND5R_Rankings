// In-process, immutable old and new editions. No table of scores is loaded.
// Reconcile the complete pending assignments, including inactive helpers.
#define D5_MINE_DELTA
#include "factor.cpp"
#include <limits>
using ByTeam = std::array<std::vector<int>, 3>;
using Test = std::array<int, 4>;
auto distinct(const Board &b, int ix) {
  auto [scene, a] = b.slots[ix];
  const auto &t = b.scenes[scene];
  return std::make_tuple(t.feet, t.bonus, t.spare, t.down, a.sight, a.mob,
                         a.talk, a.proof, a.path.seen, a.path.first,
                         a.path.late, a.path.reach);
}
bool equal(const Line &a, const Line &b) {
  if (a.lead != b.lead || a.mob != b.mob || a.talk != b.talk ||
      a.proof != b.proof || a.reach != b.reach || a.ties != b.ties ||
      a.weight != b.weight)
    return false;
  for (int i = 0; i < a.ties; i++) {
    auto x = a.choice[i], y = b.choice[i];
    if (x.seen != y.seen || x.first != y.first || x.late != y.late ||
        x.backupMob != y.backupMob || x.backupReach != y.backupReach)
      return false;
  }
  return true;
}

struct Base {
  std::map<decltype(distinct(std::declval<const Board &>(), 0)), int> index;
  std::vector<Board::Sum> bank;
  explicit Base(const Board &old) : bank(old.slots.size()) {
    for (int i = 0; i < int(old.slots.size()); ++i) {
      index.emplace(distinct(old, i), i);
      old.solve(i, bank[i]);
    }
  }
};

struct Count {
  std::uint64_t full = 0, steps = 0, hit = 0, miss = 0;
};
void update(const Board &old, const Base &orig, const Board &now,
            std::vector<Board::Sum> &values, Count &count) {
  const auto width = now.cuts[2];
  count.full = values.size() * width;
  std::vector<ByTeam> dirty(now.scenes.size());
  bool same = old.cuts == now.cuts && old.scenes.size() == now.scenes.size();
  if (same)
    for (int i = 0; i < int(now.scenes.size()); ++i) {
      auto a = old.scenes[i], b = now.scenes[i];
      if (std::tie(a.feet, a.bonus, a.spare, a.down) !=
          std::tie(b.feet, b.bonus, b.spare, b.down)) {
        same = false;
        break;
      }
      int j = 0;
      for (int h = 0; h < 3; h++)
        for (; j < now.cuts[h]; ++j)
          if (!equal(old.helpers[i][j], now.helpers[i][j]))
            dirty[i][h].push_back(j);
    }
  for (int i = 0; i < int(values.size()); ++i) {
    const auto &[s, actor] = now.slots[i];
    const auto &edits = dirty[s];
    auto q = orig.index.find(distinct(now, i));
    const size_t visits =
        2 * (edits[0].size() + edits[1].size() + edits[2].size());
    // Updating requires both subtraction and addition. If more work than
    // solving from scratch, or the partitions changed, take the direct path.
    if (!same || q == orig.index.end() || visits >= size_t(width)) {
      now.solve(i, values[i]);
      count.steps += width;
      ++count.miss;
      continue;
    }
    values[i] = orig.bank[q->second];
    ++count.hit;
    count.steps += visits;
    for (int k = 0; k < 3; ++k) {
      if (edits[k].empty())
        continue;
      Accum minus{}, plus{};
      for (int j : edits[k]) {
        combine(actor, old.helpers[s][j], minus);
        combine(actor, now.helpers[s][j], plus);
      }
      auto &total = values[i][k];
      for (int c = 0; c < C; ++c) {
        check(total[c] >= minus[c]);
        total[c] = total[c] - minus[c] + plus[c];
      }
    }
  }
}
void save(const Board &b, const Study &study, const std::vector<Board::Sum> &v,
          const char *file) {
  std::ofstream out(file, std::ios::binary);
  out.exceptions(std::ios::failbit | std::ios::badbit);
  for (int r = 0; r < R; ++r)
    for (int s = 0; s < S; ++s) {
      Cells sums{};
      for (auto [slot, w] :
           b.plans[study.ids[r] * b.scenes.size() + b.order[s]]) {
        for (int i = 0; i < 3; ++i)
          for (int k = 0; k < C; ++k)
            sums[C * i + k] += Wide(v[slot][i][k]) * w;
      }
      out.write(reinterpret_cast<const char *>(sums.data()), sizeof(sums));
    }
  out.close();
}
int main(int argc, char **argv) {
  try {
    check(argc == 4);
    const Study prev(argv[1]);
    const Board before(prev);
    const Base orig(before);
    const Study next(argv[2]);
    const Board after(next);
    for (int r = 0; r < 7; ++r) {
      Count x;
      std::vector<Board::Sum> patch(after.slots.size()),
          full(after.slots.size());
      double a = 0, b = 0;
      auto edit = [&]() {
        auto t = Clock::now();
        update(before, orig, after, patch, x);
        a = ms(t);
      };
      auto redo = [&]() {
        auto t = Clock::now();
        for (int i = 0; i < int(full.size()); ++i)
          after.solve(i, full[i]);
        b = ms(t);
      };
      if (r % 2) {
        redo();
        edit();
      } else {
        edit();
        redo();
      }
      check(full == patch);
      if (r)
        std::cout << "[" << a << "," << b << "," << x.steps << "," << x.full
                  << "," << x.hit << "," << x.miss << "]\n";
      if (r == 6)
        save(after, next, patch, argv[3]);
    }
    return 0;
  } catch (const std::exception &e) {
    std::cerr << e.what() << "\n";
    return 2;
  }
}
