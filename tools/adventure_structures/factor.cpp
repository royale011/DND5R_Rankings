// Compare the same decisions and the same units, without reevaluating the
// three helpers for every candidate. All ranges and totals are integer.
#define main reference_mine_main
#include "mine.cpp"
#undef main
#include <cstring>
#include <tuple>

struct Landing {
  int seen, first, late, mob, reach;
};
struct Offer {
  int sight, mob, talk, proof;
  Landing path;
};
using Signature = std::array<int, 8>;
Offer offer(const Card &c, const Condition &s) {
  const int down = s.down ? std::clamp(15 - c.dex, 0, 20) : 0;
  const int move =
      (20 - down) * reaches(c, s, false) + down * reaches(c, s, true);
  const int m = mobility(c, s);
  return {c.lead,
          m,
          c.talk,
          c.proof,
          {c.hits * 400, c.hits * 20 * move, c.late, m, reaches(c, s, false)}};
}
struct Helper {
  // If this helper leads, the candidate may replace the other two as backup.
  int seen, first, late, backupMob, backupReach;
};
struct Line {
  int lead, mob, talk, proof, reach, ties, weight;
  std::array<Helper, 3> choice;
};
Line line(const Helpers &team, const Condition &s) {
  const Offer p[] = {offer(*team.one, s), offer(*team.two, s),
                     offer(*team.three, s)};
  int speaker = 0, leader = 0, backup = 0;
  for (int i = 1; i < 3; i++) {
    if (p[i].talk > p[speaker].talk)
      speaker = i;
    if (p[i].mob > p[backup].mob)
      backup = i;
    if (std::tie(p[i].sight, p[i].mob) >
        std::tie(p[leader].sight, p[leader].mob))
      leader = i;
  }
  Line row{p[leader].sight,      p[leader].mob,
           p[speaker].talk,      p[speaker].proof,
           p[backup].path.reach, 0,
           team.weight,          {}};
  for (int i = 0; i < 3; ++i) {
    if (p[i].sight != row.lead || p[i].mob != row.mob)
      continue;
    int second = i == 0 ? 1 : 0;
    for (int k = 0; k < 3; ++k)
      if (k != i && p[k].mob > p[second].mob)
        second = k;
    const auto &a = p[i].path;
    row.choice[row.ties++] = {a.seen, a.first, a.late, p[second].mob,
                              p[second].path.reach};
  }
  return row;
}
void pay(Accum &v, int seen, int first, int bonus, bool reach, int proof,
         Weight w) {
  const int pair = reach ? seen : first;
  const int late = seen / 20 * bonus,
            follow = pair + (seen - pair) / 20 * bonus;
  // Factor out proof and the common weight. Keep sums in 64 bits.
  const Weight q = w * proof, u = w * 400;
  v[0] += seen * u;
  v[1] += first * u;
  v[2] += pair * u;
  v[3] += 160000 * q;
  v[4] += first * q;
  v[5] += pair * q;
  v[6] += late * u;
  v[7] += follow * u;
  v[8] += late * q;
  v[9] += follow * q;
}
void combine(const Offer &a, const Line &b, Accum &v) {
  const int proof = a.talk >= b.talk ? a.proof : b.proof;
  const int diff = a.sight == b.lead ? a.mob - b.mob : a.sight - b.lead;
  const int count = (diff >= 0) + (diff <= 0 ? b.ties : 0);
  const Weight weight = b.weight * (12 / count);
  if (diff >= 0)
    pay(v, a.path.seen, a.path.first, a.path.late, b.reach, proof, weight);
  if (diff <= 0)
    for (int i = 0; i < b.ties; ++i) {
      const auto &h = b.choice[i];
      pay(v, h.seen, h.first, h.late,
          a.mob >= h.backupMob ? a.path.reach : h.backupReach, proof, weight);
    }
}
struct Board {
  std::vector<Condition> scenes;
  std::array<int, S> order{};
  std::vector<std::vector<Line>> helpers;
  std::vector<std::vector<std::pair<int, Weight>>> plans;
  std::vector<std::pair<int, Offer>> slots;
  std::array<int, 3> cuts;
  std::vector<std::array<int, 3>> boundary;
  using Key = std::array<int, 21>;
  static Key shape(const Line &x) {
    Key k{x.lead, x.mob, x.talk, x.proof, x.reach, x.ties};
    std::array<std::array<int, 5>, 3> variants{};
    for (int j = 0; j < x.ties; ++j) {
      const auto &a = x.choice[j];
      variants[j] = {a.seen, a.first, a.late, a.backupMob, a.backupReach};
    }
    if (x.ties > 1)
      std::sort(variants.begin(), variants.end());
    for (int j = 0; j < 3; ++j)
      std::copy(variants[j].begin(), variants[j].end(), k.begin() + 6 + 5 * j);
    return k;
  }
  explicit Board(const Study &d, bool grouped = false) : cuts(d.cuts) {
    std::map<std::array<int, 4>, int> keys;
    for (int j = 0; j < S; ++j) {
      auto z = d.cases[j];
      auto entry =
          keys.emplace(std::array<int, 4>{z.feet, z.bonus, z.spare, z.down},
                       int(keys.size()));
      order[j] = entry.first->second;
      if (entry.second)
        scenes.push_back(z);
    }
    for (auto s : scenes) {
      auto &v = helpers.emplace_back();
      v.reserve(d.back.size());
      if (!grouped) {
        boundary.push_back(cuts);
        for (auto h : d.back)
          v.push_back(line(h, s));
        continue;
      }
      auto &ends = boundary.emplace_back();
      int start = 0;
      for (int group = 0; group < 3; ++group) {
        std::map<Key, int> seen;
        for (; start < d.cuts[group]; ++start) {
          Line r = line(d.back[start], s);
          auto pos = seen.emplace(shape(r), int(v.size()));
          if (pos.second)
            v.push_back(r);
          else
            v[pos.first->second].weight += r.weight;
        }
        ends[group] = int(v.size());
      }
    }
    std::map<Signature, int> once;
    const int na = 1 + *std::max_element(d.ids.begin(), d.ids.begin() + R);
    for (int q = 0; q < na; ++q)
      for (int i = 0; i < int(scenes.size()); ++i) {
        auto &list = plans.emplace_back();
        for (auto &c : d.roster[q].cards) {
          auto a = offer(c, scenes[i]);
          Signature key{i,       a.sight,     a.mob,        a.talk,
                        a.proof, a.path.seen, a.path.first, a.path.late};
          // The unpenalised reach bit may differ even with equal expected
          // movement. Include it, since the candidate can be backup.
          key[7] = key[7] * 2 + a.path.reach;
          auto entry = once.emplace(key, int(slots.size()));
          if (entry.second)
            slots.emplace_back(i, a);
          list.emplace_back(entry.first->second, c.weight);
        }
      }
  }
  using Sum = std::array<Accum, 3>;
  void solve(int ix, Sum &out) const {
    const auto &[scene, actor] = slots[ix];
    const auto &rows = helpers[scene];
    int k = 0;
    for (int i = 0; i < 3; ++i)
      for (; k < boundary[scene][i]; ++k)
        combine(actor, rows[k], out[i]);
  }
};
#ifndef D5_MINE_DELTA
int main(int argc, char **argv) {
  try {
    check(argc == 6 || argc == 7);
    const std::string strategy = argc == 7 ? argv[6] : "plain";
    check(strategy == "plain" || strategy == "fold" || strategy == "auto");
    const int workers = std::stoi(argv[1]), batch = std::stoi(argv[2]);
    const std::string mode = argv[5];
    check(workers > 0 && workers <= 16 && batch > 0 && batch <= 32 &&
          (mode == "full" || mode == "packed"));
    auto start = Clock::now();
    const Study d(argv[3]);
    // Only dispatch automatically at measured budgets. A new budget keeps
    // direct evaluation unless a new paired calibration warrants folding.
    const bool fold =
        strategy == "fold" ||
        (strategy == "auto" &&
         ((workers == 1 && batch == 1) ||
          (batch == 16 && (workers == 1 || workers == 8 || workers == 16))));
    const Board b(d, fold);
    const int w = int(b.slots.size()), n = int(b.plans.size()),
              sc = int(b.scenes.size());
    std::vector<Board::Sum> values(w * batch);
    std::vector<Cells> result(n * batch);
    std::atomic<int> cursor{0};
    auto run = [&]() {
      for (;;) {
        int i = cursor.fetch_add(1, std::memory_order_relaxed);
        if (i >= w * batch)
          break;
        b.solve(i % w, values[i]);
      }
    };
    auto ready = ms(start);
    std::vector<std::thread> pool;
    for (int i = 1; i < workers; ++i)
      pool.emplace_back(run);
    run();
    for (auto &t : pool)
      t.join();
    auto reduced = ms(start);
    for (int r = 0; r < batch; ++r)
      for (int j = 0; j < n; ++j) {
        auto &cell = result[r * n + j];
        for (auto [id, weight] : b.plans[j]) {
          const auto &v = values[r * w + id];
          for (int k = 0; k < 3; ++k)
            for (int c = 0; c < C; ++c)
              cell[k * C + c] += Wide(v[k][c]) * weight;
        }
      }
    auto solved = ms(start);
    std::ofstream stream(argv[4], std::ios::binary);
    stream.exceptions(std::ios::badbit | std::ios::failbit);
    if (mode == "full") {
      std::vector<Cells> block(R * S);
      for (int r = 0; r < batch; ++r) {
        for (int i = 0; i < R; ++i)
          for (int j = 0; j < S; ++j)
            block[i * S + j] = result[r * n + d.ids[i] * sc + b.order[j]];
        stream.write(reinterpret_cast<const char *>(block.data()),
                     block.size() * sizeof(Cells));
      }
    } else {
      std::vector<std::uint16_t> indexes{R, S, std::uint16_t(n / sc),
                                         std::uint16_t(sc)};
      for (int i = 0; i < R; ++i)
        indexes.push_back(d.ids[i]);
      for (int j : b.order)
        indexes.push_back(j);
      for (int r = 0; r < batch; ++r) {
        stream.write(reinterpret_cast<const char *>(indexes.data()),
                     indexes.size() * sizeof(indexes[0]));
        stream.write(reinterpret_cast<const char *>(result.data() + n * r),
                     n * sizeof(Cells));
      }
    }
    stream.close();
    auto total = ms(start);
    std::size_t combined = 0;
    for (auto &entry : b.slots)
      combined += b.helpers[entry.first].size();
    int cards = 0;
    for (const auto &g : d.roster)
      cards += int(g.cards.size());
    std::cout << "{\"cards\":" << n / sc << ",\"lookups\":" << w
              << ",\"solutions\":" << n
              << ",\"before\":" << cards * S * d.back.size()
              << ",\"after\":" << combined << ",\"rows\":" << d.back.size()
              << ",\"load\":" << ready << ",\"work\":" << solved - ready
              << ",\"reduce\":" << solved - reduced
              << ",\"save\":" << total - solved << ",\"total\":" << total
              << "}\n";
    return 0;
  } catch (const std::exception &e) {
    std::cerr << e.what() << "\n";
    return 2;
  }
}
#endif
