// Replace only the seed and per-block starting words of reviewed fixed-draw
// plans. Tables come verbatim from local_dice.plan.jump_table. Never use this
// shortcut for attacks whose consumption depends on a previous die roll.
#include <algorithm>
#include <cstdint>
using U = uint32_t;
#ifdef _WIN32
#define API extern "C" __declspec(dllexport)
#else
#define API extern "C" __attribute__((visibility("default")))
#endif
API int seed_rows(U *raw, U length, const U *seeds, U count, const U *tabs) {
  if (!raw || !seeds || !tabs || length < 5 || raw[0] != 0x31505244 || !count ||
      count > 384 || raw[1] != 16 * count || raw[2] % 20 || raw[3] % 3 ||
      raw[4] % 4 || 5ull + raw[1] + raw[2] + raw[3] + raw[4] != length)
    return 1;
  U *jobs = raw + 5, *events = jobs + raw[1],
    *blocks = events + raw[2] + raw[3];
  for (U i = 0; i < count; i++) {
    U *j = jobs + 16 * i;
    if (j[14] || j[15] || j[1] < 1 || j[1] > 3 || j[3] >= j[6] ||
        j[6] > raw[2] / 20 || !j[13] || uint64_t(j[12]) + j[13] > raw[4] / 4 ||
        32ull * j[13] != j[7])
      return 2;
    U stride = 0;
    for (U k = j[3]; k < j[6]; k++) {
      const U *e = events + k * 20;
      if (e[0] > 1 || e[1] > 2 || e[2] < 1 || e[2] > 3 || e[6] == 0)
        return 3;
      stride += e[6] > 1;
      if (e[0])
        for (U v = e[1]; v < std::min(e[1] + e[2], j[1]); ++v)
          stride += !(e[8] & (1u << v));
    }
    if (stride < 2 || stride > 5)
      return 4;
    const auto tab = tabs + 1024 * (stride - 2);
    j[8] = seeds[i];
    U state = j[8] ^ (2654435761u * j[9]);
    if (!state)
      state = 17;
    for (U k = 0; k < j[13]; k++) {
      U *b = blocks + 4 * (j[12] + k);
      if (b[0] != i || b[1] != 32 * k || b[2] != 32)
        return 5;
      b[3] = state;
      state = tab[state & 255] ^ tab[256 + ((state >> 8) & 255)] ^
              tab[512 + ((state >> 16) & 255)] ^ tab[768 + (state >> 24)];
    }
  }
  return 0;
}
