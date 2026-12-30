// A trusted binary reference is supplied by the host, which has already
// checked all of its exact fractions and the canonical block checksum.
#include <chrono>
#include <cstring>
#include <fstream>
#include <iostream>
#include <vector>
int main(int argc, char **argv) {
  if (argc != 4)
    return 2;
  const auto n = std::stoul(argv[3]);
  const auto load = [&](const char *path, size_t size) {
    std::ifstream f(path, std::ios::binary);
    std::vector<char> data(size);
    f.read(data.data(), size);
    if (!f || f.peek() != EOF)
      throw std::runtime_error("wrong size");
    return data;
  };
  auto bytes = load(argv[1], n * 16), ref = load(argv[2], n);
  using C = std::chrono::steady_clock;
  std::cout << "[";
  for (int trial = 0; trial < 6; ++trial) {
    auto start = C::now();
    for (int i = 0; i < 16; ++i)
      if (std::memcmp(bytes.data() + i * n, ref.data(), n))
        return 1;
    double elapsed =
        std::chrono::duration<double, std::milli>(C::now() - start).count();
    if (trial)
      std::cout << (trial == 1 ? "" : ",") << elapsed;
  }
  std::cout << "]\n";
}
