// Optional finite-grid engines. The Python reference supplies the exact graph
// and validates the paid motion. Vertex numbers follow (x,y) order.
#include <algorithm>
#include <array>
#include <cmath>
#include <functional>
#include <queue>
#include <vector>

namespace {
constexpr int stride = 86;
using Line = std::array<int, 6>;
using Heap = std::priority_queue<Line, std::vector<Line>, std::greater<Line>>;
constexpr int unseen = 100000000;
struct Trail {
  int cell, prev;
};
int finish(const std::vector<Trail> &log, int last, int *out, int room) {
  int size = 0;
  while (last >= 0) {
    if (size >= room)
      return -2;
    auto p = log.at(last);
    out[size++] = p.cell;
    last = p.prev;
  }
  std::reverse(out, out + size);
  return size;
}
struct Map {
  int n;
  const int *cells;
  const int *flags;
  const int *node(int i) const {
    if (i < 0 || i >= n)
      throw i;
    return cells + i * stride;
  }
  bool touches(const int *set, int len, int state) const {
    for (int i = 0; i < len && set[i] >= 0; i++) {
      if (set[i] >= n)
        throw set[i];
      if (flags[set[i]] & state)
        return true;
    }
    return false;
  }
  int left(int i, int width, int target, int other, int reach, bool alt) const {
    auto p = node(i), q = node(target);
    auto x = std::max({0, p[0] - q[0] - other + 1, q[0] - p[0] - width + 1});
    auto y = std::max({0, p[1] - q[1] - other + 1, q[1] - p[1] - width + 1});
    return std::max(0, 5 * (std::max(x, y) + (alt ? std::min(x, y) / 2 : 0)) -
                           reach);
  }
};
} // namespace

// flags: 1 transit blocked, 2 stopping prohibited, 4 approved rescue end.
// Graph: x y, four occupied cells, eight rows of (to,diag,rubble,access,six
// swept cells). Negative return means native execution is unavailable. Zero
// means unreachable.
extern "C" int route5(int count, const int *graph, const int *flags, int start,
                      int width, int goal, int other, int reach, int alt,
                      int carry, int limit, int *out, int room) noexcept {
  try {
    if (count < 1 || count > 2048 || limit < 0 || limit > 2000 || carry < 0 ||
        carry > 1 || width < 1 || width > 2 || other < 1 || other > 2 ||
        reach < 0 || reach > 500)
      return -1;
    Map board{count, graph, flags};
    Heap todo;
    // Lower bound + paid, paid, steps, point, parity, predecessor. An equal
    // price never replaces the first route already discovered for a state.
    todo.push({board.left(start, width, goal, other, reach, alt), 0, 0, start,
               carry, -1});
    std::vector<Trail> log;
    std::vector<int> best(count * 2, limit + 1);
    best[start * 2 + carry] = 0;
    while (!todo.empty()) {
      auto [sum, cost, steps, at, phase, prev] = todo.top();
      todo.pop();
      if (best[at * 2 + phase] != cost)
        continue;
      auto cell = board.node(at);
      const int id = static_cast<int>(log.size());
      log.push_back({at, prev});
      if (sum == cost && (!steps || !board.touches(cell + 2, 4, 3)))
        return finish(log, id, out, room);
      for (int j = 6; j < stride; j += 10) {
        auto edge = cell + j;
        int dest = edge[0];
        if (dest < 0)
          break;
        if (board.touches(edge + 4, 6, 1))
          continue;
        int inc = alt && edge[1];
        int price = cost + 5 * (1 + (edge[2] != 0) + (inc && phase));
        int newphase = phase ^ inc;
        if (price > limit)
          continue;
        auto rest = board.left(dest, width, goal, other, reach, alt);
        int key = dest * 2 + newphase;
        if (price + rest > limit || price >= best[key])
          continue;
        best[key] = price;
        todo.push({price + rest, price, steps + 1, dest, newphase, id});
      }
    }
    return 0;
  } catch (...) {
    return -1;
  }
}

// A label may be discarded only at the same position, same remaining motion
// and same diagonal phase. Keep the cheapest arrival for that exact state.
extern "C" int rescue5(int count, const int *graph, const int *flags, int start,
                       int goal, int exact, int speed, int rise, int alt,
                       int *out, int room) noexcept {
  try {
    if (count < 1 || count > 2048 || speed < 5 || speed > 120 || rise < 0 ||
        rise > speed)
      return -1;
    Map board{count, graph, flags};
    board.node(start);
    board.node(goal);
    Heap todo;
    std::vector<Trail> log;
    using Pair = std::array<int, 2>;
    std::vector<Pair> best(2 * count * (speed + 1), Pair{unseen, unseen});
    const auto key = [speed](int at, int parity, int used) {
      return (at * 2 + parity) * (speed + 1) + used;
    };
    auto offer = [&](int turn, int used, int cost, int dest, int phase,
                     int last) {
      board.node(dest);
      auto &record = best[key(dest, phase, used)];
      if (Pair{turn, cost} >= record)
        return;
      record = {turn, cost};
      todo.push({turn, used, cost, dest, phase, last});
    };
    offer(1, rise, 0, start, 0, -1);
    while (!todo.empty()) {
      auto [turn, used, cost, at, phase, prev] = todo.top();
      todo.pop();
      if (best[key(at, phase, used)] != Pair{turn, cost})
        continue;
      auto cell = board.node(at);
      const int id = static_cast<int>(log.size());
      // Repeated vertex marks the start of a later turn.
      log.push_back({at, prev});
      if (flags[at] & 4)
        return finish(log, id, out, room);
      if (used && !(flags[at] & 2))
        offer(turn + 1, 0, cost, at, 0, id);
      if (used + 5 > speed)
        continue;
      for (int j = 6; j < stride; j += 10) {
        auto edge = cell + j;
        int dest = edge[0];
        if (dest < 0)
          break;
        if ((dest == goal && !exact) || !edge[3])
          continue;
        int inc = alt && edge[1];
        int price = 5 * (1 + (edge[2] != 0) + (inc && phase));
        if (used + price <= speed)
          offer(turn, used + price, cost + price, dest, phase ^ inc, id);
      }
    }
    return 0;
  } catch (...) {
    return -1;
  }
}
