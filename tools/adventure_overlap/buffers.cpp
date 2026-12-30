// A single in-order OpenCL queue. D slots own their source, device blocks,
// event handles and destination until the oldest read finishes. Only complete
// receipts can be published. The context and kernels belong to the caller.
#include "native_time.hpp"
#include "seed_rows.cpp"
#include <stdexcept>
using Handle = void *;
using Q = uint64_t;
using Bytes = unsigned char;
using Check = int (*)(U, const void *, U);
using IO = int (*)(Handle, Handle, U, size_t, size_t, void *, U, Handle *,
                   Handle *);
using Launch = int (*)(Handle, Handle, U, const size_t *, const size_t *,
                       const size_t *, U, Handle *, Handle *);
struct Ops {
  IO upload, download;
  Launch kernel;
  int (*arg)(Handle, U, size_t, const void *);
  int (*flush)(Handle);
  int (*wait)(U, Handle *);
  int (*finish)(Handle);
  int (*stamp)(Handle, U, size_t, void *, size_t *);
  int (*release)(Handle);
  explicit Ops(Handle *func)
      : upload(reinterpret_cast<IO>(func[0])),
        download(reinterpret_cast<IO>(func[1])),
        kernel(reinterpret_cast<Launch>(func[2])),
        arg(reinterpret_cast<decltype(arg)>(func[3])),
        flush(reinterpret_cast<decltype(flush)>(func[4])),
        wait(reinterpret_cast<decltype(wait)>(func[5])),
        finish(reinterpret_cast<decltype(finish)>(func[6])),
        stamp(reinterpret_cast<decltype(stamp)>(func[7])),
        release(reinterpret_cast<decltype(release)>(func[8])) {}
};
static void ok(int status) {
  if (status)
    throw std::runtime_error("device operation");
}
struct Slot {
  std::vector<U> frame;
  std::array<Handle, 7> events{};
  Q start = 0;
  void clear(const Ops &ops) {
    for (auto &ev : events)
      if (ev) {
        ops.release(ev);
        ev = nullptr;
      }
  }
};
static inline Q clockNS() { return static_cast<Q>(nowNS()); }
static Q field(const Ops &api, Handle event, U which) {
  Q v = 0;
  ok(api.stamp(event, which, sizeof(v), &v, nullptr));
  return v;
}
static_assert(sizeof(Handle) == 8);
// v[0..2]: in-order queue plus two compiled kernels, then six buffers per slot.
// Each wave contains exactly 73 jobs and one of four independent seed tables.
// The caller compares all decoded values, either at retirement or in order
// after the final event. Native output never depends on a reference value.
API int pipeline(Handle *func, Handle *v, U depth, U count, const U *shape,
                 U words, const U *seeds, const U *table, const Bytes *truth,
                 Bytes *dst, Q *times, int fault, Check verify) {
  if (!func || !v || !shape || !seeds || !table || !truth || !dst || !times ||
      depth < 1 || depth > 3 || count < 1 || count > 1024 || words < 5 ||
      shape[0] != 0x31505244 || shape[1] != 16 * 73 ||
      shape[4] != 73 * 256 * 4 ||
      5ull + shape[1] + shape[2] + shape[3] + shape[4] != words ||
      words > 256 * 1024)
    return 1;
  constexpr size_t width = 73 * 15 * 8;
  const size_t blocks = shape[4] / 4, cells = 73 * 15;
  Ops api(func);
  std::array<Slot, 3> slots;
  int ret = 0;
  try {
    for (U i = 0; i < depth; i++)
      slots[i].frame.resize(words);
    Q base = clockNS();
    auto end = [&](U i) {
      Slot &s = slots[i % depth];
      Q *r = times + 16 * i;
      Q t = clockNS();
      ok(api.wait(1, &s.events[6]));
      r[3] = clockNS() - t;
      const Q after = clockNS();
      if (api.stamp)
        for (int j = 0; j < 7; j++) {
          Q a = field(api, s.events[j], 0x1282),
            b = field(api, s.events[j], 0x1283);
          if (b < a)
            throw std::runtime_error("device timestamp");
          r[j < 4 ? 4 : j + 1] += b - a;
          if (j == 0)
            r[8] = a;
          if (j == 6)
            r[9] = b;
        }
      s.clear(api);
      r[10] = clockNS() - after;
      const Q proof = clockNS();
      if (int(i) == fault)
        dst[i * width] ^= 1;
      if (std::memcmp(dst + i * width, truth + (i % 4) * width, width) != 0) {
        ret = 3;
        throw std::runtime_error("rejected");
      }
      if (verify && verify(i, dst + i * width, width) != 1) {
        ret = 4;
        throw std::runtime_error("decode");
      }
      r[11] = clockNS() - proof;
      r[12] = clockNS() - base;
      r[13] = clockNS() - s.start;
    };
    for (U i = 0; i < count; i++) {
      if (i >= depth)
        end(i - depth);
      Slot &s = slots[i % depth];
      Q *r = times + 16 * i;
      s.start = clockNS();
      r[0] = s.start - base;
      std::memcpy(s.frame.data(), shape, size_t(words) * 4);
      ok(seed_rows(s.frame.data(), words, seeds + (i % 4) * 73, 73, table));
      r[1] = clockNS() - s.start;
      auto buffers = v + 3 + (i % depth) * 6;
      U offset = 5;
      Q start = clockNS();
      for (int k = 0; k < 4; ++k) {
        ok(api.upload(v[0], buffers[k], 0, 0, shape[k + 1] * 4ULL,
                      s.frame.data() + offset, 0, nullptr,
                      api.stamp ? &s.events[k] : nullptr));
        offset += shape[k + 1];
      }
      for (U k = 0; k < 5; k++)
        ok(api.arg(v[1], k, sizeof(Handle), buffers + k));
      ok(api.kernel(v[0], v[1], 1, nullptr, &blocks, nullptr, 0, nullptr,
                    api.stamp ? &s.events[4] : nullptr));
      for (U k = 0; k < 3; k++)
        ok(api.arg(v[2], k, sizeof(Handle), buffers + (k ? k + 3 : 0)));
      ok(api.kernel(v[0], v[2], 1, nullptr, &cells, nullptr, 0, nullptr,
                    api.stamp ? &s.events[5] : nullptr));
      ok(api.download(v[0], buffers[5], 0, 0, width, dst + i * width, 0,
                      nullptr, &s.events[6]));
      ok(api.flush(v[0]));
      r[2] = clockNS() - start;
      r[14] = clockNS() - base;
    }
    const Q draining = clockNS();
    for (U i = count - std::min(count, depth); i < count; i++)
      end(i);
    ok(api.finish(v[0]));
    times[15] = clockNS() - draining;
  } catch (...) {
    // Commands may still reference ring inputs. Wait before freeing.
    api.finish(v[0]);
    for (auto &s : slots)
      s.clear(api);
    if (!ret)
      ret = 2;
  }
  return ret;
}
API size_t process_peak() { return peak(); }
