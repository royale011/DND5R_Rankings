// Join complete, already checked fixed-draw frames. No random numbers are
// generated here. Only table/row addresses move. Attack extensions stay apart.
#include <algorithm>
#include <array>
#include <cstdint>
#include <cstring>
using U = uint32_t;
#ifdef _WIN32
#define API extern "C" __declspec(dllexport)
#else
#define API extern "C" __attribute__((visibility("default")))
#endif
using Frame = std::array<U, 5>;
constexpr U bound = 64u << 20;
API int assemble(U count, const char **src, const U *sizes, char *dst,
                 U bytes) {
  if (!src || !sizes || !dst || count < 2 || count > 32 || bytes > bound ||
      bytes < 20)
    return 1;
  Frame head{0x31505244, 0, 0, 0, 0};
  std::array<Frame, 32> hdr{};
  uint64_t expected = 20;
  for (U i = 0; i < count; ++i) {
    if (sizes[i] < 20 || sizes[i] > bound || !src[i])
      return 2;
    auto &f = hdr[i];
    std::memcpy(f.data(), src[i], 20);
    if (f[0] != head[0] || f[1] % 16 || f[2] % 20 || f[3] % 3 || f[4] % 4 ||
        20 + 4ull * (uint64_t(f[1]) + f[2] + f[3] + f[4]) != sizes[i])
      return 3;
    for (U k = 1; k < 5; k++)
      head[k] += f[k];
    expected += sizes[i] - 20;
  }
  if (expected != bytes ||
      expected + 120ull * (head[1] / 16 + head[4] / 4) > bound)
    return 4;
  std::memcpy(dst, head.data(), 20);
  U offset = 20;
  Frame pos{};
  for (U k = 1; k < 5; k++) {
    pos[k] = offset;
    offset += 4 * head[k];
  }
  U jobs = 0, events = 0, pools = 0, blocks = 0;
  auto add = [](char *p, U n, U size) {
    U v;
    std::memcpy(&v, p, 4);
    if (v >= size)
      return false;
    v += n;
    std::memcpy(p, &v, 4);
    return true;
  };
  for (U i = 0; i < count; i++) {
    const auto &f = hdr[i];
    U start = 20;
    for (U k = 1; k < 5; k++) {
      char *rows = dst + pos[k];
      std::memcpy(rows, src[i] + start, f[k] * 4);
      switch (k) {
      case 1:
        for (U v = 0; v < f[k]; v += 16) {
          U extra[2];
          std::memcpy(extra, rows + 4 * (v + 14), 8);
          if (extra[0] || extra[1])
            return 5;
          for (U j = 3; j <= 6; j++)
            if (!add(rows + 4 * (v + j), events, 1 + f[2] / 20))
              return 6;
          if (!add(rows + 4 * (v + 12), blocks, f[4] / 4))
            return 7;
        }
        break;
      case 2:
        for (U v = 5; v < f[k]; v += 20)
          if (!add(rows + 4 * v, pools, f[3] / 3))
            return 8;
        break;
      case 4:
        for (U v = 0; v < f[k]; v += 4)
          if (!add(rows + 4 * v, jobs, f[1] / 16))
            return 9;
        break;
      }
      pos[k] += 4 * f[k];
      start += 4 * f[k];
    }
    jobs += f[1] / 16;
    events += f[2] / 20;
    pools += f[3] / 3;
    blocks += f[4] / 4;
  }
  return 0;
}
