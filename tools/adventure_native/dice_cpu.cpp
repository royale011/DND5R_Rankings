// Use only a packet produced locally by the checked fixture adapter.
// One persistent team for all request sizes. Narrow blocks share no reductions.
#include "native_time.hpp"
#include "roll_shared.h"
#include <limits>
#ifdef _WIN32
#define EXPORT extern "C" __declspec(dllexport)
#else
#define EXPORT extern "C" __attribute__((visibility("default")))
#endif

// No constant draw stride on a hit. Checkpoint only the original starting
// state every 32 trials, including the skipped attack damage on a miss.
EXPORT void starts(u32 seed, u32 salt, u32 targets, u32 *out) {
  u32 rng = seed ^ (salt * 2654435761u);
  if (!rng)
    rng = 17;
  for (u32 i = 0; i < 8192; i++) {
    if (i % 32 == 0)
      out[i / 32] = rng;
    const u32 a = (u32)(((u64)step_base(&rng) * 20) >> 32);
    const u32 b = (u32)(((u64)step_base(&rng) * 20) >> 32);
    if (a >= 7 || b >= 7)
      step_base(&rng);
    step_base(&rng);
    for (u32 k = 0; k < targets; k++)
      step_base(&rng);
  }
}

struct Team {
  int n;
  Gate group;
  std::vector<std::thread> pool;
  std::vector<u64> totals;
  const u32 *jobs = nullptr, *events = nullptr, *tables = nullptr,
            *blocks = nullptr;
  u32 count = 0;
  std::atomic<u32> cursor{0};
  bool stop = false;
  void work() {
    for (;;) {
      group.meet();
      if (stop)
        return;
      for (;;) {
        u32 at = cursor.fetch_add(32, std::memory_order_relaxed);
        if (at >= count)
          break;
        for (u32 i = at; i < std::min(count, at + 32); ++i)
          block_roll(jobs, events, tables, blocks, totals.data(), i);
      }
      group.meet();
    }
  }
  explicit Team(int workers) : n(workers), group(n + 1) {
    for (int i = 0; i < n; i++)
      pool.emplace_back([this] { work(); });
  }
  ~Team() {
    stop = true;
    group.meet();
    for (auto &t : pool)
      t.join();
  }
  bool run(const u32 *frame, size_t words, u64 *output, size_t size) {
    if (!frame || !output || words < 5 || frame[0] != 0x31505244 ||
        frame[1] % 16 || frame[2] % 20 || frame[3] % 3 || frame[4] % 4)
      return false;
    if (5ull + frame[1] + frame[2] + frame[3] + frame[4] != words ||
        size != 15ull * (frame[1] / 16))
      return false;
    jobs = frame + 5;
    events = jobs + frame[1];
    tables = events + frame[2];
    blocks = tables + frame[3];
    count = frame[4] / 4;
    if (!count || count > 500000)
      return false;
    for (u32 k = 0; k < frame[1] / 16; k++) {
      const u32 *r = jobs + 16 * k;
      if (!r[0] || r[1] < 1 || r[1] > 3 || r[2] < 1 || r[2] > 3 ||
          r[3] > r[4] || r[4] > r[5] || r[5] > r[6] || r[6] > frame[2] / 20 ||
          u64(r[12]) + r[13] > count || !r[13] ||
          (r[14] &&
           (u64(r[14]) + 10 > frame[3] / 3 || u64(r[15]) + 21 > frame[3] / 3)))
        return false;
    }
    for (u32 k = 0; k < frame[2] / 20; k++) {
      const u32 *e = events + 20 * k;
      if (!e[6] || u64(e[5]) + e[6] > frame[3] / 3 || e[1] > 2 || e[2] > 3)
        return false;
    }
    for (u32 i = 0; i < count; i++) {
      const u32 *b = blocks + 4 * i;
      if (b[0] >= frame[1] / 16 || u64(b[1]) + b[2] > jobs[b[0] * 16 + 7])
        return false;
    }
    totals.resize(15ull * count);
    cursor = 0;
    group.meet();
    group.meet();
    for (u32 k = 0; k < frame[1] / 16; k++) {
      const u32 *j = jobs + k * 16;
      auto *out = output + 15 * k;
      std::fill(out, out + 15, u64(0));
      for (u32 i = j[12]; i < j[12] + j[13]; i++)
        for (int field = 0; field < 15; field++)
          out[field] += totals[15 * i + field];
    }
    return true;
  }
};
EXPORT Team *team_create(int n) {
  if (n <= 0 || n > 16)
    return nullptr;
  return new Team(n);
}
EXPORT void team_close(Team *v) { delete v; }
EXPORT int team_run(Team *v, const u32 *in, size_t n, u64 *out, size_t len) {
  try {
    return v && v->run(in, n, out, len);
  } catch (...) {
    return 0;
  }
}
