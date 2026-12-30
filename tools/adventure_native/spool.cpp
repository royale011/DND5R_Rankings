// The solver owns all state. Only completed, immutable trace blocks enter
// the queue. An explicit error poisons this run: restart from verified files.
#define T5_LIBRARY
#include "column.cpp"
#include "native_time.hpp"
#include <deque>
#ifdef _WIN32
#include <io.h>
#else
#include <fcntl.h>
#include <unistd.h>
#endif
namespace {
using Chunk = std::vector<string>;
void sync_file(const fs::path &path, const Chunk &chunk) {
  auto pending = path;
  pending += ".part";
  require(!fs::exists(pending) && !fs::exists(path), "output collision");
  FILE *file = std::fopen(pending.string().c_str(), "wb");
  require(file, "cannot open spool");
  bool ok = true;
  for (const auto &s : chunk) {
    insist(s.size() < 1u << 25 && !s.empty());
    const uint32_t n = uint32_t(s.size());
    unsigned char header[] = {static_cast<unsigned char>(n),
                              static_cast<unsigned char>(n >> 8),
                              static_cast<unsigned char>(n >> 16),
                              static_cast<unsigned char>(n >> 24)};
    ok = ok && std::fwrite(header, 1, 4, file) == 4 &&
         std::fwrite(s.data(), 1, n, file) == n;
  }
  ok = ok && !std::fflush(file);
#ifdef _WIN32
  ok = ok && !_commit(_fileno(file));
#else
  ok = ok && !fsync(fileno(file));
#endif
  ok = !std::fclose(file) && ok;
  require(ok, "write or flush failed");
#ifdef _WIN32
  require(MoveFileExW(pending.c_str(), path.c_str(), MOVEFILE_WRITE_THROUGH),
          "rename");
#else
  fs::rename(pending, path);
  int dir = open(path.parent_path().c_str(), O_RDONLY | O_DIRECTORY);
  require(dir >= 0, "directory unavailable");
  bool durable = fsync(dir) == 0;
  close(dir);
  require(durable, "directory flush failed");
#endif
}
struct Item {
  size_t id, bytes;
  Chunk records;
};
class Journal {
  const fs::path dir;
  const size_t bound;
  const int fault;
  std::mutex mutex;
  std::condition_variable changed;
  std::deque<Item> backlog;
  std::thread worker;
  bool drained = false;
  size_t enqueued = 0, outstanding = 0;
  std::atomic<bool> stopped{false};
  std::atomic<int> published{0};
  std::mutex stamps;
  // Time the interior of a long run in actual commit order.
  size_t finished = 0;
  double early = 0, late = 0;
  void commit(const Item &item) {
    if (int(item.id) == fault)
      throw std::runtime_error("injected interruption");
    sync_file(dir / (std::to_string(item.id) + ".dat"), item.records);
    std::lock_guard<std::mutex> stamp(stamps);
    finished += item.records.size();
    if (finished == 32)
      early = nowNS();
    if (finished == 192)
      late = nowNS();
    if (published.fetch_add(1) == 0)
      std::cout << "published " << item.id << " " << item.records.size()
                << std::endl;
  }
  void writer(int cpu) {
    pin(cpu);
    for (;;) {
      std::unique_lock<std::mutex> lock(mutex);
      changed.wait(lock,
                   [&] { return drained || stopped || !backlog.empty(); });
      if (stopped || backlog.empty())
        return;
      Item item = std::move(backlog.front());
      backlog.pop_front();
      lock.unlock();
      try {
        commit(item);
      } catch (...) {
        lock.lock();
        stopped = true;
        lock.unlock();
        changed.notify_all();
        return;
      }
      lock.lock();
      --enqueued;
      outstanding -= item.bytes;
      changed.notify_all();
    }
  }

public:
  double blocked = 0;
  size_t maximum = 0, bytes = 0;
  Journal(fs::path dst, int cpu, size_t capacity, int failure)
      : dir(std::move(dst)), bound(capacity), fault(failure) {
    if (bound)
      worker = std::thread(&Journal::writer, this, cpu);
  }
  void push(size_t id, Chunk data) {
    size_t n = 0;
    for (auto &x : data)
      n += x.size() + 4;
    Item item{id, n, std::move(data)};
    if (!bound) {
      commit(item);
      return;
    }
    require(n <= (32u << 20), "batch too large");
    std::unique_lock<std::mutex> latch(mutex);
    if (enqueued >= bound) {
      auto start = nowNS();
      changed.wait(latch, [&] { return enqueued < bound || stopped; });
      blocked += nowNS() - start;
    }
    if (stopped)
      return;
    backlog.push_back(std::move(item));
    ++enqueued;
    outstanding += n;
    maximum = std::max(maximum, enqueued);
    bytes = std::max(bytes, outstanding);
    changed.notify_all();
  }
  void close() {
    {
      std::lock_guard<std::mutex> latch(mutex);
      drained = true;
    }
    changed.notify_all();
    if (worker.joinable())
      worker.join();
  }
  ~Journal() { close(); }
  bool bad() const { return stopped; }
  int count() const { return published; }
  double interiorMS() const {
    return late > early && early > 0 ? (late - early) / 1e6 : 0;
  }
};
} // namespace
int main(int argc, char **argv) {
  try {
    require(argc >= 7, "spool cases actors output mode fault cpus...");
    const double origin = nowNS();
    std::ifstream src(argv[1]);
    auto stock = cards(argv[2]);
    fs::path dst(argv[3]);
    string mode(argv[4]);
    const bool single = mode == "files", async = mode == "background";
    require(single || async || mode == "group", "unsupported journal");
    const int fault = std::stoi(argv[5]);
    List cores;
    for (int i = 6; i < argc; ++i)
      cores.push_back(std::stoi(argv[i]));
    const int count = int(cores.size()) - int(async);
    require(count > 0 && cores.size() <= 16 && fs::is_directory(dst),
            "core count or folder");
    std::vector<std::pair<Case, string>> cases;
    string row;
    while (getline(src, row))
      cases.emplace_back(Case(parse(row)), row);
    require(src.eof() && !cases.empty() && cases.size() <= 2048,
            "outside measured volume");
    const int width =
        16; // same wave size, entries and record format for both grouped arms
    Journal writer(dst, cores.back(), async ? 2 : 0, fault);
    Gate turn(count + 1);
    Chunk todo(width);
    std::atomic<int> at{0};
    std::atomic<bool> failed{false};
    std::once_flag announced;
    int from = 0, limit = 0;
    std::vector<std::thread> pool;
    for (int k = 0; k < count; k++)
      pool.emplace_back([&, k] {
        pin(cores[k]);
        for (;;) {
          turn.meet();
          if (limit < 0)
            return;
          try {
            for (;;) {
              auto i = at.fetch_add(1, std::memory_order_relaxed);
              if (i >= limit)
                break;
              const auto &[q, text] = cases[i];
              string content = Mission(q, stock[q.old]).run(text);
              std::call_once(announced,
                             [&] { std::cout << "ready " << i << std::endl; });
              if (single)
                writer.push(size_t(i), Chunk{std::move(content)});
              else
                todo[i - from] = std::move(content);
            }
          } catch (...) {
            failed = true;
          }
          turn.meet();
        }
      });
    for (from = 0; from < int(cases.size()); from += width) {
      limit = std::min(int(cases.size()), from + width);
      at = from;
      todo.resize(limit - from);
      turn.meet();
      turn.meet();
      if (!single && !failed) {
        try {
          writer.push(from, std::move(todo));
        } catch (...) {
          failed = true;
        }
      }
      if (failed || writer.bad())
        break;
    }
    limit = -1;
    turn.meet();
    for (auto &w : pool)
      w.join();
    double submitted = nowNS();
    writer.close();
    double end = nowNS();
    require(
        !failed && !writer.bad(),
        "output incomplete: validate completed blocks and retry missing work");
    require(writer.count() ==
                int(single ? cases.size() : (cases.size() + width - 1) / width),
            "incomplete publication");
    std::cout << "{\"workerMS\":" << (submitted - origin) / 1e6
              << ",\"middle160MS\":" << writer.interiorMS()
              << ",\"drainMS\":" << (end - submitted) / 1e6
              << ",\"busyQueueMS\":" << writer.blocked / 1e6
              << ",\"peakBytes\":" << peak()
              << ",\"pending\":" << writer.maximum
              << ",\"queuedBytes\":" << writer.bytes
              << ",\"files\":" << writer.count() << "}" << std::endl;
  } catch (const std::exception &e) {
    std::cerr << e.what() << '\n';
    return 2;
  }
}
