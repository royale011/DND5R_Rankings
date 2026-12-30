// Node-API. Bounded weighted search with both diagonal phases. No V8 callbacks
// in the expansion loop; replay every requested distance in the controller.
#include <algorithm>
#include <array>
#include <cmath>
#include <cstdint>
#include <node_api.h>
#include <vector>

namespace {
constexpr int cap = 24, states = 2 * (2 * cap + 1) * (2 * cap + 1);
using Cell = std::uint16_t;
using Mask = std::uint8_t;
using Query = std::array<double, 12>;
constexpr int occupied = 1, slow = 2, hard = 4;
napi_value reject(napi_env env) {
  napi_throw_type_error(env, nullptr, "unsupported movement input");
  return nullptr;
}
std::vector<std::int32_t> plan(const Mask *bits, const Query &q) {
  const int n = int(q[0]), width = 2 * n + 1,
            start = (n * width + n) * 2 + int(q[1]);
  const bool alt = q[2] != 0;
  const double gx = q[3], gy = q[4], desired = q[5], px = q[6], py = q[7];
  const double extra = (q[8] + q[9]) / 2 - 5, z = std::abs(q[10] - q[11]);
  std::array<Cell, states> parent;
  std::array<Mask, states> cost;
  std::fill_n(cost.begin(), width * width * 2, 255);
  std::array<std::vector<Cell>, cap + 1> layers;
  layers[0].push_back(start);
  cost[start] = 0;
  double score = INFINITY, nearest = INFINITY;
  int best = -1;
  std::vector<int32_t> answer{0};
  for (int spent = 0; spent <= n; ++spent) {
    auto &current = layers[spent];
    std::sort(current.begin(), current.end());
    for (const int here : current) {
      if (cost[here] != spent)
        continue;
      const int i = here / 2, x = 5 * (i / width - n), y = 5 * (i % width - n);
      answer.push_back(i);
      if (bits[i] & occupied)
        continue;
      const double dx = std::max(0., std::abs(x - px) - extra);
      const double dy = std::max(0., std::abs(y - py) - extra);
      const double far = std::max({dx, dy, z}),
                   mid = dx + dy + z - far - std::min({dx, dy, z});
      const double err =
          std::max(0., far + (alt ? 5 * std::floor(mid / 10) : 0) - desired);
      const double distance = std::abs(x - gx) + std::abs(y - gy);
      if (best < 0 || err < score ||
          (err == score &&
           (spent < cost[best] ||
            (spent == cost[best] &&
             (distance < nearest || (distance == nearest && here < best)))))) {
        best = here;
        score = err;
        nearest = distance;
      }
    }
    if (score == 0 || spent == n)
      break;
    for (const int here : current) {
      if (cost[here] != spent)
        continue;
      const int i = here / 2, carry = here & 1;
      for (int a = -1; a <= 1; ++a)
        for (int b = -1; b <= 1; ++b) {
          if (!(a || b) || i / width + a < 0 || i / width + a >= width ||
              i % width + b < 0 || i % width + b >= width)
            continue;
          const int j = i + a * width + b;
          if (bits[j] & hard)
            continue;
          if (a && b && ((bits[i + a * width] | bits[i + b]) & hard))
            continue;
          const bool charged = alt && a && b;
          const int target = 2 * j + (charged ? 1 - carry : carry);
          const int price =
              spent + (charged && carry ? 2 : 1) * ((bits[j] & slow) ? 2 : 1);
          if (price > n || price >= cost[target])
            continue;
          parent[target] = here;
          cost[target] = price;
          layers[price].push_back(target);
        }
    }
  }
  answer[0] = int(answer.size() - 1);
  for (int j = best; j >= 0 && j != start; j = parent[j]) {
    answer.push_back(j / 2);
    answer.push_back(5 * (cost[j] - cost[parent[j]]));
  }
  return answer;
}
napi_value solve(napi_env env, napi_callback_info args) {
  napi_value argv[2];
  size_t argc = 2;
  if (napi_get_cb_info(env, args, &argc, argv, nullptr, nullptr) != napi_ok ||
      argc != 2)
    return reject(env);
  Query q{};
  uint32_t len = 0;
  if (napi_get_array_length(env, argv[1], &len) != napi_ok || len != q.size())
    return reject(env);
  for (uint32_t i = 0; i < len; i++) {
    napi_value v;
    if (napi_get_element(env, argv[1], i, &v) != napi_ok ||
        napi_get_value_double(env, v, &q[i]) != napi_ok ||
        !std::isfinite(q[i]) || std::abs(q[i]) > 65536 ||
        2 * q[i] != std::trunc(2 * q[i]))
      return reject(env);
  }
  for (int i = 0; i < 3; ++i)
    if (q[i] != std::trunc(q[i]) || q[i] < 0 || q[i] > (i == 0 ? cap : 1))
      return reject(env);
  size_t length;
  void *ptr = nullptr;
  napi_typedarray_type ty;
  const auto width = size_t(2 * q[0] + 1);
  if (napi_get_typedarray_info(env, argv[0], &ty, &length, &ptr, nullptr,
                               nullptr) != napi_ok ||
      ty != napi_uint8_array || !ptr || length != width * width)
    return reject(env);
  try {
    const auto result = plan(static_cast<const Mask *>(ptr), q);
    napi_value answer;
    if (napi_create_buffer_copy(env, result.size() * sizeof(int32_t),
                                result.data(), nullptr, &answer) != napi_ok)
      return reject(env);
    return answer;
  } catch (...) {
    return reject(env);
  }
}
napi_value init(napi_env env, napi_value exports) {
  napi_value f;
  if (napi_create_function(env, "search", NAPI_AUTO_LENGTH, solve, nullptr,
                           &f) != napi_ok ||
      napi_set_named_property(env, exports, "search", f) != napi_ok)
    return reject(env);
  return exports;
}
} // namespace
NAPI_MODULE(street, init)
