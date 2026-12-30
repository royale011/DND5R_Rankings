#pragma once
#include <algorithm>
#include <array>
#include <atomic>
#include <chrono>
#include <condition_variable>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <ctime>
#include <iostream>
#include <mutex>
#include <random>
#include <string>
#include <thread>
#include <vector>
#ifdef _WIN32
#ifndef NOMINMAX
#define NOMINMAX
#endif
#include <windows.h>

#include <psapi.h>
#else
#include <sched.h>
#include <sys/resource.h>
#endif

using Tick = std::chrono::steady_clock;
static inline double nowNS() {
  return std::chrono::duration<double, std::nano>(
             Tick::now().time_since_epoch())
      .count();
}
static inline void insist(bool ok) {
  if (!ok)
    std::abort();
}
static inline void pin(int cpu) {
#ifdef _WIN32
  insist(cpu >= 0 && cpu < 64 &&
         SetThreadAffinityMask(GetCurrentThread(), DWORD_PTR(1) << cpu));
#else
  cpu_set_t mask;
  CPU_ZERO(&mask);
  CPU_SET(cpu, &mask);
  insist(sched_setaffinity(0, sizeof(mask), &mask) == 0);
#endif
}
static inline uint64_t cpuNS() {
#ifdef _WIN32
  FILETIME created, exited, k, u;
  insist(GetThreadTimes(GetCurrentThread(), &created, &exited, &k, &u));
  return ((uint64_t(k.dwHighDateTime) << 32) + k.dwLowDateTime +
          (uint64_t(u.dwHighDateTime) << 32) + u.dwLowDateTime) *
         100;
#else
  timespec ts{};
  insist(clock_gettime(CLOCK_THREAD_CPUTIME_ID, &ts) == 0);
  return uint64_t(ts.tv_sec) * 1000000000 + ts.tv_nsec;
#endif
}
static inline size_t peak() {
#ifdef _WIN32
  PROCESS_MEMORY_COUNTERS info{};
  insist(GetProcessMemoryInfo(GetCurrentProcess(), &info, sizeof(info)));
  return info.PeakWorkingSetSize;
#else
  rusage u{};
  insist(getrusage(RUSAGE_SELF, &u) == 0);
  return size_t(u.ru_maxrss) * 1024;
#endif
}
class Gate {
  std::mutex m;
  std::condition_variable next;
  const int limit;
  int waiting = 0, round = 0;

public:
  explicit Gate(int n) : limit(n) {}
  void meet() {
    std::unique_lock<std::mutex> latch(m);
    int start = round;
    if (++waiting == limit) {
      waiting = 0;
      ++round;
      next.notify_all();
    } else
      next.wait(latch, [&] { return start != round; });
  }
};
