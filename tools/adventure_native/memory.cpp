// Worker-time and wall-time measurements on identical input schedules.
#include "native_time.hpp"
#include <fstream>
#include <numeric>
int multiplier = 1;
using Vec = std::array<double, 129>;
struct Query {
  unsigned row, field;
};
static_assert(sizeof(Vec) == 1032 && sizeof(unsigned) == 4);
struct alignas(64) Node {
  Node *next;
};
struct alignas(64) Meter {
  uint64_t cpu = 0;
  double start = 0, end = 0;
  volatile double sink = 0;
  volatile uintptr_t stamp = 0;
};
uint64_t bits(double v) {
  uint64_t n;
  std::memcpy(&n, &v, sizeof(n));
  return n;
}
struct Table {
  std::vector<Vec> d, p;
  std::vector<unsigned> index;
  explicit Table(const char *file) : d(48800), p(19299), index(d.size()) {
    std::ifstream src(file, std::ios::binary);
    src.read(reinterpret_cast<char *>(index.data()),
             index.size() * sizeof(unsigned));
    src.read(reinterpret_cast<char *>(d.data()), d.size() * sizeof(Vec));
    insist(src && src.peek() == EOF);
    std::vector<bool> used(p.size());
    for (size_t i = 0; i < d.size(); i++) {
      p.at(index[i]) = d[i];
      used[index[i]] = true;
    }
    insist(std::count(used.begin(), used.end(), true) == 19299);
    for (size_t i = 0; i < d.size(); i++)
      insist(std::memcmp(&p[index[i]], &d[i], sizeof(Vec)) == 0);
  }
};
template <bool Shared, bool All>
__attribute__((noinline)) double calc(const Table &t,
                                      const std::vector<Query> &queries) {
  const auto &data = Shared ? t.p : t.d;
  double total = 0;
  for (const auto &s : queries) {
    const auto &a = data[Shared ? t.index[s.row] : s.row];
    if (All) {
      double local = 0;
      for (double h : a)
        local += h;
      total += local;
    } else
      total += a[s.field];
  }
  return total;
}
void output(const char *mode, int series, int n, int pass, int which,
            uint64_t count, const std::vector<Meter> &samples, uint64_t proof) {
  uint64_t sum = 0;
  double a = samples[0].start, b = samples[0].end;
  for (auto &v : samples) {
    sum += v.cpu;
    a = std::min(a, v.start);
    b = std::max(b, v.end);
  }
  // Count includes all workers. CPU is thread user + system, wall covers
  // earliest start to latest finish, including preemption.
  std::cout << mode << ' ' << series << ' ' << n << ' ' << pass << ' ' << which
            << ' ' << count << ' ' << sum << ' ' << uint64_t(b - a) << ' '
            << proof << '\n';
}
template <bool All>
void study(const char *name, const Table &t, const std::vector<Query> &input,
           const std::vector<int> &cores, int loops) {
  loops = multiplier == 0 ? 1 : loops * multiplier;
  int n = int(cores.size());
  Gate gate(n);
  std::vector<Meter> samples(n);
  std::vector<uint64_t> sums(n);
  std::vector<std::thread> pool;
  for (int i = 0; i < n; ++i)
    pool.emplace_back([&, i] {
      pin(cores[i]);
      auto q = input;
      // Rotate the same queries so workers don't march in lockstep on a single
      // cache line.
      std::rotate(q.begin(), q.begin() + q.size() * i / n, q.end());
      auto one = calc<false, All>(t, q), two = calc<true, All>(t, q);
      insist(bits(one) == bits(two));
      sums[i] = bits(one);
      auto &measure = samples[i];
      for (int k = 0; k < 8; k++)
        for (int y = 0; y < 2; y++) {
          bool shared = (k + y) % 2;
          // Re-prime only the layout about to be measured.
          if (multiplier != 0)
            measure.sink =
                shared ? calc<true, All>(t, q) : calc<false, All>(t, q);
          gate.meet();
          measure.start = nowNS();
          auto begin = cpuNS();
          for (int j = 0; j < loops; j++) {
            asm volatile("" ::: "memory");
            double result =
                shared ? calc<true, All>(t, q) : calc<false, All>(t, q);
            measure.sink = result;
            insist(bits(result) == sums[i]);
          }
          measure.cpu = cpuNS() - begin;
          measure.end = nowNS();
          gate.meet();
          if (i == 0) {
            uint64_t proof = 0;
            for (uint64_t x : sums)
              proof = proof * 1000003u + x;
            output(name, 0, n, k, shared, uint64_t(n) * loops * q.size(),
                   samples, proof);
          }
          gate.meet();
        }
    });
  for (auto &t : pool)
    t.join();
}
void vectors(const Table &t, const std::vector<int> &cores) {
  std::mt19937 gen(543217);
  std::vector<Query> q;
  for (int j = 0; j < 3; j++)
    for (unsigned i = 0; i < t.d.size(); i++)
      q.push_back({i, 17});
  study<true>("scan_all", t, q, cores, 12);
  for (auto &s : q)
    s.row = gen() % t.d.size();
  study<true>("random_all", t, q, cores, 5);
  q.resize(524288);
  for (auto &s : q)
    s = {unsigned(gen() % t.d.size()), 17};
  study<false>("random_same_field", t, q, cores, 192);
  for (auto &s : q)
    s.field = gen() % 129;
  study<false>("random_arbitrary_field", t, q, cores, 24);
}
template <unsigned W>
void walk(const std::vector<Node> &rows, const std::vector<unsigned> &order,
          unsigned start, unsigned steps, Meter &m) {
  const Node *ptr[W];
  for (unsigned j = 0; j < W; j++)
    ptr[j] = &rows[order[(start + size_t(j) * rows.size() / W) % rows.size()]];
  m.start = nowNS();
  auto cpu = cpuNS();
  for (size_t i = 0; i < steps / W; i++)
    for (unsigned j = 0; j < W; j++)
      ptr[j] = ptr[j]->next;
  m.cpu = cpuNS() - cpu;
  m.end = nowNS();
  uintptr_t h = 0;
  for (unsigned j = 0; j < W; j++) {
    const size_t ix =
        (start + size_t(j) * rows.size() / W + steps / W) % rows.size();
    insist(ptr[j] == &rows[order[ix]]);
    h = h * 1000003 + order[ix];
  }
  m.stamp = h;
}
void chase(int core) {
  pin(core);
  std::mt19937 gen(2530);
  int series = 0;
  for (unsigned bytes : {524288u, 10088832u, 20115664u, 50361600u, 201326592u,
                         20115664u, 524288u}) {
    unsigned n = bytes / 64;
    std::vector<Node> rows(n);
    std::vector<unsigned> order(n);
    std::iota(order.begin(), order.end(), 0);
    std::shuffle(order.begin(), order.end(), gen);
    for (unsigned i = 0; i < n; i++)
      rows[order[i]].next = &rows[order[(i + 1) % n]];
    std::vector<Meter> v(1);
    auto &m = v[0];
    walk<1>(rows, order, 0, n, m);
    for (int k = 0; k < 7; k++)
      for (int y = 0; y < 2; y++) {
        bool multi = (k + y) % 2 == 0;
        unsigned at = (size_t(k) * 262144 + (multi ? n / 3 : 0)) % n;
        // Use integral blocks for CPU clocks with coarse granularity.
        unsigned blocks = (bytes <= 524288     ? 32
                           : bytes < 40000000  ? 16
                           : bytes < 100000000 ? 6
                                               : 3) *
                          (multi ? 4 : 1);
        unsigned count = 262144 * (multiplier == 0 ? 1 : blocks);
        if (multi)
          walk<8>(rows, order, at, count, m);
        else
          walk<1>(rows, order, at, count, m);
        output("linked", series, 1, k, multi ? 8 : 1, count, v, m.stamp);
      }
    ++series;
  }
}
int main(int argc, char **argv) {
  insist(argc >= 3);
  if (const char *p = std::getenv("T5_MEMORY_REPEAT"))
    multiplier = std::stoi(p);
  insist(multiplier == 0 || multiplier == 1 || multiplier == 5);
  std::vector<int> cpus;
  for (int i = 2; i < argc; i++)
    cpus.push_back(std::stoi(argv[i]));
  if (std::string(argv[1]) == "linked")
    chase(cpus[0]);
  else
    vectors(Table(argv[1]), cpus);
  return 0;
}
