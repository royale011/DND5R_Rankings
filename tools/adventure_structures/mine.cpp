// Full seven-level mine comparison from immutable card attributes. C++17.
// All ten readings have denominator 20^6 * 12. Partner probabilities use
// a common 5000; the candidate's denominator may be as large as 10^18.
#include <algorithm>
#include <array>
#include <atomic>
#include <chrono>
#include <cstdint>
#include <fstream>
#include <iostream>
#include <map>
#include <sstream>
#include <stdexcept>
#include <string>
#include <thread>
#include <vector>

using Wide = unsigned __int128;
using Weight = std::uint64_t;
using Clock = std::chrono::steady_clock;
using Cells = std::array<Wide, 30>;
constexpr int R = 566, S = 12, C = 10, W = 5000;
static_assert(sizeof(Cells) == 480);
double ms(Clock::time_point start) {
  return std::chrono::duration<double, std::milli>(Clock::now() - start)
      .count();
}
void check(bool pass) {
  if (!pass)
    throw std::runtime_error("input outside registered mine");
}

struct Skill {
  int mod, floor, trained;
  int fail(int dc) const {
    int threshold = dc - mod - 1;
    return threshold < floor ? 0 : std::min(20, threshold);
  }
  int rank() const {
    return (40 * mod + floor * (floor - 1)) * 160 + mod + floor;
  }
};
struct Card {
  Weight weight;
  Skill eye, speak, press, sleight;
  int speed, quick, dex;
  int lead, talk, hits, proof, late;
};
struct Deck {
  Weight denominator;
  std::vector<Card> cards;
};
struct Condition {
  int feet, bonus, spare, down;
};
struct Helpers {
  const Card *one, *two, *three;
  int weight;
};
struct Study {
  std::array<Condition, S> cases;
  std::vector<Deck> roster;
  std::vector<int> ids;
  std::vector<Helpers> back;
  void party(int a, int b, int c) {
    const auto &x = roster[ids[a]];
    const auto &y = roster[ids[b]];
    const auto &z = roster[ids[c]];
    check(x.denominator <= W && y.denominator <= W && z.denominator <= W);
    Weight d = x.denominator * y.denominator * z.denominator;
    check(d <= W && W % d == 0);
    for (auto &i : x.cards)
      for (auto &j : y.cards)
        for (auto &k : z.cards)
          back.push_back(
              {&i, &j, &k, int(W / d * i.weight * j.weight * k.weight)});
  }
  std::array<int, 3> cuts{};
  explicit Study(const char *path) {
    std::ifstream src(path);
    src.exceptions(std::ios::badbit | std::ios::failbit);
    int n, s, ref, bard;
    src >> n >> s >> ref >> bard;
    check(n == R + 2 && s == S && ref >= 0 && ref < R && bard >= 0 && bard < R);
    std::array<int, 13> base;
    for (int &b : base) {
      src >> b;
      check(b >= 0 && b < R);
    }
    for (auto &o : cases) {
      src >> o.feet >> o.bonus >> o.spare >> o.down;
      check(o.feet >= 0 && o.feet <= 100 && o.bonus >= 0 && o.bonus <= 1 &&
            o.spare >= 0 && o.spare <= 1 && o.down >= 0 && o.down <= 1);
    }
    std::string line;
    std::getline(src, line);
    std::map<std::string, int> present;
    for (int i = 0; i < n; ++i) {
      std::getline(src, line);
      auto slot = present.emplace(line, int(roster.size()));
      ids.push_back(slot.first->second);
      if (!slot.second)
        continue;
      std::istringstream read(line);
      read.exceptions(std::ios::badbit | std::ios::failbit);
      int count;
      Deck deck{};
      read >> count >> deck.denominator;
      check(count > 0 && count <= 9 && deck.denominator > 0 &&
            deck.denominator < (1ull << 60));
      Weight left = deck.denominator;
      for (int j = 0; j < count; ++j) {
        Card hand{};
        read >> hand.weight;
        check(hand.weight > 0 && hand.weight <= left);
        left -= hand.weight;
        for (auto *sk : {&hand.eye, &hand.speak, &hand.press, &hand.sleight}) {
          read >> sk->mod >> sk->floor >> sk->trained;
          check(sk->mod >= -40 && sk->mod <= 80 &&
                (sk->floor == 1 || sk->floor == 10));
        }
        read >> hand.speed >> hand.quick >> hand.dex;
        check(hand.speed > 0 && hand.speed <= 200 && hand.quick >= 0 &&
              hand.quick <= 1 && hand.dex >= -40 && hand.dex <= 80);
        hand.lead = hand.eye.rank();
        auto &answer =
            hand.speak.rank() >= hand.press.rank() ? hand.speak : hand.press;
        hand.talk = answer.rank();
        hand.proof = 400 - answer.fail(14) * answer.fail(14);
        hand.hits = 14 * (20 - hand.eye.fail(12));
        hand.late = 20 - hand.sleight.fail(14);
        deck.cards.push_back(hand);
      }
      check(!left);
      roster.push_back(std::move(deck));
    }
    party(R, R + 1, ref);
    cuts[0] = int(back.size());
    party(R, R + 1, bard);
    cuts[1] = int(back.size());
    for (int a = 0; a < 13; ++a)
      for (int b = a + 1; b < 13; ++b)
        for (int c = b + 1; c < 13; ++c)
          party(base[a], base[b], base[c]);
    cuts[2] = int(back.size());
    check(cuts[2] * Weight(W) * 768000000ull < (1ull << 53));
  }
};

int mobility(const Card &a, const Condition &s) {
  return ((a.speed * (1 + (a.quick && s.bonus))) * 256 + a.speed) * 256 +
         (s.down ? a.dex : 0);
}
bool reaches(const Card &c, const Condition &s, bool fell) {
  return s.feet + (fell ? c.speed / 2 : 0) <=
         c.speed * (1 + (c.quick && s.bonus) + s.spare);
}
using Accum = std::array<Weight, C>;
void resolve(const Card &a, const Helpers &h, const Condition &s, Accum &acc) {
  const Card *p[4] = {&a, h.one, h.two, h.three};
  int speak = 0, lead = 0, tied = 1;
  int mob[4];
  for (int i = 0; i < 4; ++i) {
    mob[i] = mobility(*p[i], s);
    if (p[i]->talk > p[speak]->talk)
      speak = i;
    if (!i)
      continue;
    if (p[i]->lead > p[lead]->lead ||
        (p[i]->lead == p[lead]->lead && mob[i] > mob[lead])) {
      lead = i;
      tied = 1;
    } else if (p[i]->lead == p[lead]->lead && mob[i] == mob[lead])
      ++tied;
  }
  const int proof = p[speak]->proof;
  for (int i = 0; i < 4; ++i) {
    if (p[i]->lead != p[lead]->lead || mob[i] != mob[lead])
      continue;
    int second = i == 0 ? 1 : 0;
    for (int j = 0; j < 4; ++j)
      if (j != i && mob[j] > mob[second])
        second = j;
    const Card &c = *p[i];
    const int down = s.down ? std::clamp(15 - c.dex, 0, 20) : 0;
    const int move =
        (20 - down) * reaches(c, s, false) + down * reaches(c, s, true);
    const int seen = c.hits * 400, first = c.hits * move * 20;
    const int pair = reaches(*p[second], s, false) ? seen : first;
    const int late = seen / 20 * c.late,
              follow = pair + (seen - pair) / 20 * c.late;
    const int values[C] = {seen * 400,     first * 400,   pair * 400,
                           160000 * proof, proof * first, proof * pair,
                           late * 400,     follow * 400,  proof * late,
                           proof * follow};
    const int w = h.weight * (12 / tied);
    for (int k = 0; k < C; ++k)
      acc[k] += Weight(values[k]) * w;
  }
}

Cells execute(const Study &input, int ix, int scene) {
  Cells answers{};
  for (const auto &card : input.roster[ix].cards) {
    int pos = 0;
    for (int j = 0; j < 3; ++j) {
      Accum sums{};
      for (; pos < input.cuts[j]; ++pos)
        resolve(card, input.back[pos], input.cases[scene], sums);
      for (int k = 0; k < C; ++k)
        answers[j * C + k] += Wide(sums[k]) * card.weight;
    }
  }
  return answers;
}
int main(int argc, char **argv) {
  try {
    check(argc == 5);
    const int workers = std::stoi(argv[1]), batch = std::stoi(argv[2]);
    check(workers >= 1 && workers <= 16 && batch >= 1 && batch <= 32);
    const auto start = Clock::now();
    const Study deck(argv[3]);
    const auto copies = int(deck.roster.size());
    const int width = copies * S;
    std::vector<Cells> bank(batch * width);
    const double ready = ms(start);
    std::atomic<int> next{0};
    auto run = [&]() {
      for (;;) {
        const int i = next.fetch_add(1, std::memory_order_relaxed);
        if (i >= batch * width)
          break;
        const int key = i % width;
        bank[i] = execute(deck, key / S, key % S);
      }
    };
    std::vector<std::thread> threads;
    for (int i = 1; i < workers; i++)
      threads.emplace_back(run);
    run();
    for (auto &t : threads)
      t.join();
    const double solved = ms(start);
    // One packed write, including all aliases. The evaluator alone owns
    // the comparisons. No table of precomputed decisions is supplied.
    std::vector<Cells> block(R * S);
    std::ofstream file(argv[4], std::ios::binary);
    file.exceptions(std::ios::badbit | std::ios::failbit);
    for (int repeat = 0; repeat < batch; ++repeat) {
      for (int who = 0; who < R; ++who)
        for (int j = 0; j < S; ++j)
          block[who * S + j] = bank[repeat * width + deck.ids[who] * S + j];
      file.write(reinterpret_cast<const char *>(block.data()),
                 block.size() * sizeof(Cells));
    }
    file.close();
    const double total = ms(start);
    std::cout << "{\"cards\":" << copies << ",\"load\":" << ready
              << ",\"work\":" << solved - ready
              << ",\"save\":" << total - solved << ",\"total\":" << total
              << "}\n";
    return 0;
  } catch (const std::exception &e) {
    std::cerr << e.what() << "\n";
    return 2;
  }
}
