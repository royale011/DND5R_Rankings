// Split preparation and device submission away from the ordered, host-side
// verifier. Never start a dependent case. Reuse a slot only after acceptance.
#include "buffers.cpp"

API int stages(Handle *func, Handle *v, U depth, U count, const U *shape,
               U words, const U *seeds, const U *table, const Bytes *truth,
               Bytes *dst, Q *ticks, int fault, Check verify, int maker,
               int sender) {
  if (!func || !v || !shape || !seeds || !table || !truth || !dst || !ticks ||
      depth < 1 || depth > 3 || count < 1 || count > 1024 || words < 5 ||
      words > 256 * 1024 || shape[0] != 0x31505244 || shape[1] != 16 * 73 ||
      shape[4] != 73 * 256 * 4 ||
      5ull + shape[1] + shape[2] + shape[3] + shape[4] != words || !verify)
    return 1;
  constexpr size_t width = 73 * 15 * 8;
  size_t blocks = shape[4] / 4, cells = 73 * 15;
  Ops api(func);
  std::mutex mutex;
  std::condition_variable changed;
  U ready = 0, returned = 0, done = 0;
  int error = 0;
  std::array<Slot, 3> ring;
  for (U i = 0; i < depth; i++)
    ring[i].frame.resize(words);
  auto start = clockNS();
  auto wait = [&](U &cursor, U goal) {
    std::unique_lock<std::mutex> lock(mutex);
    changed.wait(lock, [&] { return error || cursor >= goal; });
    return error == 0;
  };
  auto fail = [&](int code) {
    std::lock_guard<std::mutex> lock(mutex);
    if (!error)
      error = code;
    changed.notify_all();
  };
  auto advance = [&](U &cursor) {
    std::lock_guard<std::mutex> lock(mutex);
    cursor++;
    changed.notify_all();
  };
  auto create = [&] {
    try {
      pin(maker);
      for (U i = 0; i < count; i++) {
        auto before = clockNS();
        if (!wait(done, i < depth ? 0 : i + 1 - depth))
          break;
        auto &r = ring[i % depth];
        auto x = ticks + 16 * i;
        r.start = clockNS();
        x[0] = r.start - start;
        x[6] = r.start - before;
        std::memcpy(r.frame.data(), shape, size_t(words) * 4);
        ok(seed_rows(r.frame.data(), words, seeds + 73 * (i % 4), 73, table));
        x[1] = clockNS() - r.start;
        advance(ready);
      }
    } catch (...) {
      fail(2);
    }
  };
  auto submit = [&] {
    try {
      pin(sender);
      for (U i = 0; i < count; i++) {
        auto before = clockNS();
        if (!wait(ready, i + 1))
          break;
        auto &r = ring[i % depth];
        auto x = ticks + 16 * i;
        auto begun = clockNS();
        x[7] = begun - before;
        x[4] = begun - r.start - x[1];
        auto b = v + 3 + 6 * (i % depth);
        U offset = 5;
        for (int k = 0; k < 4; k++) {
          ok(api.upload(v[0], b[k], 0, 0, shape[k + 1] * 4ULL,
                        r.frame.data() + offset, 0, nullptr, nullptr));
          offset += shape[k + 1];
        }
        for (U k = 0; k < 5; k++)
          ok(api.arg(v[1], k, sizeof(Handle), b + k));
        ok(api.kernel(v[0], v[1], 1, nullptr, &blocks, nullptr, 0, nullptr,
                      nullptr));
        for (U k = 0; k < 3; k++)
          ok(api.arg(v[2], k, sizeof(Handle), b + (k ? k + 3 : 0)));
        ok(api.kernel(v[0], v[2], 1, nullptr, &cells, nullptr, 0, nullptr,
                      nullptr));
        auto read = clockNS();
        x[2] = read - begun;
        ok(api.download(v[0], b[5], 1, 0, width, dst + width * i, 0, nullptr,
                        nullptr));
        auto stop = clockNS();
        x[3] = stop - read;
        x[14] = stop - start;
        advance(returned);
      }
    } catch (...) {
      fail(2);
    }
  };
  std::thread producer, device;
  try {
    producer = std::thread(create);
    device = std::thread(submit);
    for (U i = 0; i < count; i++) {
      auto before = clockNS();
      if (!wait(returned, i + 1))
        break;
      auto x = ticks + 16 * i;
      auto checkStart = clockNS();
      x[8] = checkStart - before;
      x[5] = checkStart - start - x[14];
      if (int(i) == fault)
        dst[i * width] ^= 1;
      if (std::memcmp(dst + i * width, truth + (i % 4) * width, width)) {
        fail(3);
        break;
      }
      if (verify(i, dst + width * i, width) != 1) {
        fail(4);
        break;
      }
      auto end = clockNS();
      x[11] = end - checkStart;
      x[12] = end - start;
      x[13] = end - ring[i % depth].start;
      advance(done);
    }
  } catch (...) {
    fail(2);
  }
  if (producer.joinable())
    producer.join();
  if (device.joinable())
    device.join();
  if (api.finish(v[0]) != 0)
    return 2;
  if (error)
    return error;
  ticks[15] = clockNS() - start - ticks[16 * (count - 1) + 14];
  return 0;
}
