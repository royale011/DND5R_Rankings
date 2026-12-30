// Deterministic T5 controller and resolver. No runtime calls to JS, Python or
// an oracle. This executable admits only the two frozen 17th-level party
// templates and the specified, surveyed two-lane policy. Other policies must
// use their own resolver.
#include <algorithm>
#include <array>
#include <atomic>
#include <charconv>
#include <cstdint>
#include <filesystem>
#include <fstream>
#include <iostream>
#include <limits>
#include <queue>
#include <sstream>
#include <stdexcept>
#include <string>
#include <thread>
#include <tuple>
#include <unordered_set>
#include <vector>
namespace fs = std::filesystem;
using std::string;
using List = std::vector<int>;
constexpr int N = 1000, front = 1000, rear = 1004, pc = 1008, total = 1012,
              deadline = 88000;
static void require(bool ok, const char *why) {
  if (!ok)
    throw std::runtime_error(why);
}
struct Dice {
  uint32_t state;
  explicit Dice(uint32_t x) {
    x = (x ^ (x >> 16)) * 0x85ebca6bu;
    x = (x ^ (x >> 13)) * 0xc2b2ae35u;
    state = x ^ (x >> 16);
    if (!state)
      state = 1;
  }
  int d20() {
    uint32_t x = state;
    x ^= x << 13;
    x ^= x >> 17;
    x ^= x << 5;
    state = x;
    return 1 + int((uint64_t(x) * 20) >> 32);
  }
};
const std::array<string, 4> names = {"wizard", "cleric", "warlock", "rogue"};
const auto labels = []() {
  std::array<string, total> v;
  for (int i = 0; i < N; i++)
    v[i] = "column-" + std::to_string(10001 + i).substr(1);
  for (int i = 0; i < 4; i++) {
    v[front + i] = "vanguard-" + std::to_string(i + 1);
    v[rear + i] = "rearguard-" + std::to_string(i + 1);
    v[pc + i] = names[i];
  }
  return v;
}();
enum Place {
  Bank,
  Pen,
  Eaten,
  Camp,
  Alt,
  Safe,
  Down,
  Rest,
  Sill,
  Over,
  Land,
  Line,
  Shelf
};
const auto zones = []() {
  std::array<string, 20> v = {
      "bridge-abutment", "offering-ranks",      "consumed",
      "reception",       "alternate-reception", "safe-destination"};
  const std::array<string, 7> local = {"descending",  "rest-landing", "sill",
                                       "over",        "landing",      "line",
                                       "detour-shelf"};
  for (int i = 0; i < 2; i++)
    for (int k = 0; k < 7; k++)
      v[Down + 7 * i + k] = "track-" + std::to_string(1 + i) + ":" + local[k];
  return v;
}();
int zone(int lane, Place p) { return int(p) + 7 * lane; }
List range(int from, int count) {
  List ids;
  for (int i = 0; i < count; i++)
    ids.push_back(from + i);
  return ids;
}
string join(const List &a) {
  if (a.empty())
    return "-";
  string s;
  for (int id : a) {
    if (!s.empty())
      s += ',';
    s += labels[id];
  }
  return s;
}
string num(int n) { return n < 0 ? "-" : std::to_string(n); }
int travel(int feet, int speed = 30) {
  speed = 5 * (std::min(30, speed) / 5);
  require(speed > 0, "unbound movement");
  return (feet + speed - 1) / speed * 6;
}
List parse(const string &line) {
  std::istringstream in(line);
  List row;
  string field;
  while (in >> field) {
    int v;
    const auto end = field.data() + field.size();
    const auto [p, err] = std::from_chars(field.data(), end, v);
    require(err == std::errc() && p == end, "invalid integer");
    row.push_back(v);
  }
  return row;
}
struct Case {
  int id, old, seed, speaker, bargain, feet, cap, alternate, span, door, delay,
      track, at, release, blocked, rest, suppress, poll;
  explicit Case(const List &a) {
    require(a.size() == 18, "scenario columns");
    id = a[0];
    old = a[1];
    seed = a[2];
    speaker = a[3];
    bargain = a[4];
    feet = a[5];
    cap = a[6];
    alternate = a[7];
    span = a[8];
    door = a[9];
    delay = a[10];
    track = a[11];
    at = a[12];
    release = a[13];
    blocked = a[14];
    rest = a[15];
    suppress = a[16];
    poll = a[17];
    require(id >= 0 && (old == 0 || old == 1) && seed >= 0 && speaker >= 0 &&
                speaker <= 3 && (bargain == 0 || bargain == 1) && feet >= 20 &&
                feet < 10000 && cap >= 0 && cap <= N && alternate >= 0 &&
                alternate <= N && span >= 6 && span <= 70000 && door >= 0 &&
                door <= 86400 && delay >= 1 && delay <= 88000 &&
                ((track == -1 && at == 0 && release == 0) ||
                 ((track == 0 || track == 1) && at >= 0 && at < release &&
                  release < deadline)) &&
                blocked >= 0 && blocked <= N && rest >= 0 && rest <= N &&
                (suppress == 0 || suppress == 1) && poll >= 6 && poll <= 120,
            "unsupported scenario");
  }
};
struct Member {
  int hp, maximum, hd, mod, floor, adv, exhaust, speed;
  List slots;
  string raw;
};
using Party = std::array<Member, 4>;
using Cards = std::array<Party, 2>;
Cards cards(const fs::path &file) {
  std::ifstream f(file);
  Cards set;
  for (auto &crew : set)
    for (int k = 0; k < 4; ++k) {
      string line;
      require(bool(getline(f, line)), "missing actor");
      auto v = parse(line);
      require(v.size() == size_t(k < 2    ? 18
                                 : k == 2 ? 14
                                          : 9) &&
                  v[0] == k && v[1] > 0 && v[2] >= v[1] && v[3] == 17 &&
                  v[4] >= -40 && v[4] <= 40 && v[5] >= 1 && v[5] <= 20 &&
                  (v[6] == 0 || v[6] == 1) && v[7] >= 0 && v[7] <= 5 &&
                  v[8] >= 30 && v[8] <= 100,
              "invalid party");
      crew[k] = {v[1], v[2], v[3],
                 v[4], v[5], v[6],
                 v[7], v[8], List(v.begin() + 9, v.end()),
                 line};
    }
  string extra;
  require(!(f >> extra), "extra actor");
  return set;
}
enum class Phase {
  ask,
  hailed,
  quoted,
  pending,
  feeding,
  settled,
  performed,
  responded
};
enum class Trigger { World, Action, End };
struct Event {
  int time, serial;
  Trigger type;
  string name;
  int actor = -1, lane = -1, quote = -1, start = -1;
  List applicants{};
  bool operator<(const Event &rhs) const {
    return std::tie(time, type, serial) >
           std::tie(rhs.time, rhs.type, rhs.serial);
  }
};
struct Lane {
  int crew = -1, interrupted = -1, screen = 0, lastDest = -1;
  bool pending = false;
  List wave, denied;
};
struct Plan {
  string kind;
  int lane = -1, quote = -1;
  List applicants{};
};
#ifdef T5_INTERVENTION
#include "support.hpp"
#endif
class Mission {
#ifdef T5_INTERVENTION
  Support *action;
#endif
  const Case q;
  const Party &party;
  Dice dice;
  std::priority_queue<Event> agenda;
  std::array<int, total> pos{};
  std::array<int, 4> occupied{};
  std::array<Lane, 2> lanes;
  int now = 0, worlds = 0, actions = 0, price = -1, paid = 0, opened = -1,
      until = -1, used = 0, usedAlt = 0;
  bool tried = false, open = false, hot = false, debt = false;
  Phase phase = Phase::ask;
  List refused, crossed;
  std::array<bool, N> wasDenied{}, passed{};
  std::vector<std::pair<int, int>> receipts;
  string trace, changes, detail;
  static constexpr int width = 4, wave = 24;
  void world(int time, string name, int i = -1) {
    require(time >= now, "backwards time");
    if (time < deadline)
      agenda.push({time, ++worlds, Trigger::World, name, -1, i, -1, now});
  }
  void emit(const string &kind, int who = -1, const Event *event = nullptr,
            bool outcome = false) {
    trace += std::to_string(now) + " " + kind + " " +
             (who == -1 ? "-" : names[who]) + " ";
    if (!event)
      trace += "- - - - - -";
    else {
      const auto &a = *event;
      trace += a.name + " " + (a.type == Trigger::World ? "w" : "a") +
               std::to_string(a.serial) + " " + num(a.lane) + " " +
               num(a.time) + " " + num(a.quote) + " " + join(a.applicants);
    }
    trace += " ";
    trace += outcome && !changes.empty() ? changes : "-";
    trace += " ";
    trace += outcome && !detail.empty() ? detail : "-";
    trace += '\n';
  }
  bool all(int first, int where) const {
    for (int x = first; x < first + 4; x++)
      if (pos[x] != where)
        return false;
    return true;
  }
  bool contested(int i) const {
    return hot && q.track == i && !(now < lanes[i].screen && all(rear, Bank));
  }
  bool safe() const { return phase == Phase::performed && open && now < until; }
  bool clear(int i) const {
    if (contested(i))
      return false;
    for (int x : lanes[i].wave)
      if (pos[x] >= Down && pos[x] != zone(i, Rest))
        return false;
    return true;
  }
  List waiting() const {
    List ids;
    for (int i = 0; i < N && ids.size() < wave; i++)
      if (pos[i] == Bank || pos[i] == Pen)
        ids.push_back(i);
    return ids;
  }
  List group(int i, Place place, int max = wave) const {
    List ids;
    for (int x : lanes[i].wave)
      if (pos[x] == zone(i, place)) {
        ids.push_back(x);
        if (int(ids.size()) == max)
          break;
      }
    return ids;
  }
  List applicants(int i, int dest) const {
    List ids;
    for (int x : group(i, Line)) {
      if (dest == Safe ? x >= front
                       : x < N && (dest != Camp || x != q.blocked - 1))
        ids.push_back(x);
    }
    if (dest == Alt && q.blocked)
      std::stable_partition(ids.begin(), ids.end(),
                            [&](int x) { return x == q.blocked - 1; });
    return ids;
  }
  void move(int id, int from, int to) {
    require(id >= 0 && id < total && pos[id] == from && from != to,
            "illegal transfer");
    if (!changes.empty())
      changes += ',';
    changes += labels[id] + "@" + zones[from] + ">" + zones[to];
    pos[id] = to;
  }
  void move(const List &v, int from, int to) {
    for (int x : v)
      move(x, from, to);
  }
  bool crossedReady(int i) const {
    int c = lanes[i].crew;
    return c >= 0 && pos[pc + c] == zone(i, Line) &&
           !group(i, Sill, 1).empty() && group(i, Land, 1).empty() &&
           group(i, Over, 1).empty() && group(i, Shelf, 1).empty();
  }
  void kick(int i, int t) {
    if (!lanes[i].pending && safe() && !contested(i) && crossedReady(i)) {
      lanes[i].pending = true;
      world(t + 6, "column-cross", i);
    }
  }
  bool doWorld(const Event &e) {
    const int i = e.lane;
    const auto &k = e.name;
    if (k == "order")
      return true;
    if (k == "demand") {
      require(phase == Phase::hailed, "unexpected demand");
      price = 500;
      phase = Phase::quoted;
    } else if (k == "god-reply") {
      require(phase == Phase::pending, "unexpected reply");
      debt = !q.bargain;
      if (debt) {
        phase = Phase::settled;
        world(now + q.delay, "god-acts");
      } else {
        phase = Phase::feeding;
        world(now + 6, "feed");
      }
    } else if (k == "feed") {
      require(phase == Phase::feeding && price > paid, "no agreement");
      for (int j = 0; j < 25; j++)
        move(8 + paid++, Pen, Eaten);
      if (paid == price) {
        phase = Phase::settled;
        world(now + q.delay, "god-acts");
      } else
        world(now + 6, "feed");
    } else if (k == "god-acts") {
      require(phase == Phase::settled && (debt || price == paid),
              "unfunded opening");
      open = q.door > 0;
      until = now + q.door;
      phase = open && q.suppress ? Phase::performed : Phase::responded;
      if (open) {
        opened = now;
        world(until, "close");
      }
      kick(0, now + 1);
      kick(1, now + 1);
    } else if (k == "close")
      open = false;
    else if (k == "pursuit-start") {
      hot = true;
      lanes[q.track].interrupted = now;
    } else if (k == "pursuit-end") {
      hot = false;
      kick(q.track, now + 1);
    } else if (k == "screen-expires") {
      if (hot)
        lanes[i].interrupted = now;
    } else if (k == "crew-landing") {
      move(pc + lanes[i].crew, zone(i, Over), zone(i, Land));
      return false;
    } else if (k == "column-rest") {
      if (q.rest && pos[q.rest - 1] == zone(i, Down))
        move(q.rest - 1, zone(i, Down), zone(i, Rest));
      return false;
    } else if (k == "column-sill") {
      move(group(i, Down), zone(i, Down), zone(i, Sill));
      world(now + 1, "resume-lane", i);
    } else if (k == "resume-lane")
      kick(i, now);
    else if (k == "column-cross") {
      require(lanes[i].pending, "orphan crossing");
      lanes[i].pending = false;
      if (safe() && opened <= e.start && lanes[i].interrupted <= e.start &&
          !contested(i) && crossedReady(i)) {
        for (int x : group(i, Sill, width)) {
          move(x, zone(i, Sill), zone(i, Over));
          if (x < N) {
            require(!passed[x], "duplicate transit");
            passed[x] = true;
            crossed.push_back(x);
          }
        }
        world(now + 1, "column-landing", i);
      } else
        kick(i, now + 1);
    } else if (k == "column-landing") {
      auto row = group(i, Over);
      for (int x : row)
        move(x, zone(i, Over), zone(i, x == q.blocked - 1 ? Shelf : Land));
      if (!group(i, Land, 1).empty())
        world(now + travel(30), "column-line", i);
    } else if (k == "column-line") {
      move(group(i, Land), zone(i, Land), zone(i, Line));
      world(now + 1, "resume-lane", i);
    } else
      throw std::runtime_error("unknown world event");
    return true;
  }

  Plan plan(int who) const {
    if (occupied[who] > now)
      return {};
    const int i = (who == 1 || who == 2) ? 1 : 0, where = pos[pc + who];
    const auto &l = lanes[i];
    if (where == Bank) {
      if (q.speaker == who) {
        if (phase == Phase::ask)
          return {"hail"};
        if (phase == Phase::quoted) {
          if (q.bargain && !tried)
            return {"bargain", -1, price};
          return {q.bargain ? "accept-price" : "promise-dragon", -1, price};
        }
      }
      if (q.track >= 0 && contested(q.track) && all(rear, Bank))
        return {"screen-approach", q.track};
      if (who == 0 || who == 2) {
        if (l.crew < 0 && !contested(i))
          return {"deploy-exit", i};
        return {};
      }
      if (phase >= Phase::settled && clear(i)) {
        if (all(front, Bank))
          return i == 0 ? Plan{"dispatch-vanguard", i} : Plan{};
        if (!waiting().empty())
          return {"dispatch-main", i};
        if (all(rear, Bank))
          return {"dispatch-rearguard", i};
      }
    } else if (l.crew == who) {
      if (where == zone(i, Sill) && open && q.suppress && !contested(i))
        return {"cross-crew", i};
      if (where == zone(i, Land))
        return {"walk-exit", i};
      if (where == zone(i, Line)) {
        if (q.alternate && !group(i, Shelf, 1).empty())
          return {"detour-shelf", i};
        for (int dest : {Safe, Camp, Alt}) {
          if (dest == Alt && !q.alternate)
            continue;
          auto ids = applicants(i, dest);
          if (ids.empty())
            continue;
          // The local speaker knows the previous refusal, not the hidden
          // capacity.
          if (l.lastDest == dest &&
              std::all_of(ids.begin(), ids.end(), [&](int x) {
                return std::find(l.denied.begin(), l.denied.end(), x) !=
                       l.denied.end();
              }))
            continue;
          return {dest == Safe   ? "request-guard-safety"
                  : dest == Camp ? "request-entry"
                                 : "request-alternate",
                  i, -1, ids};
        }
      }
    }
    return {};
  }
  void start(int who, Plan p) {
    int duration = 6;
    const auto &a = party[who];
    const int speed = a.speed - 5 * a.exhaust;
    if (p.kind == "deploy-exit")
      duration = travel(1020, speed);
    if (p.kind == "walk-exit")
      duration = travel(30, speed);
    if (p.kind == "detour-shelf")
      duration = travel(120, speed);
    if (p.kind == "request-alternate")
      duration = 6 + travel(90);
    occupied[who] = now + duration;
    Event e{now + duration, ++actions, Trigger::Action, p.kind, who, p.lane,
            p.quote,        now,       p.applicants};
    emit("start", who, &e);
    emit("begin", who, &e);
    agenda.push(e);
  }
  bool finish(const Event &e) {
    auto k = e.name;
    int i = e.lane, who = e.actor;
    const auto &a = party[who];
#ifdef T5_INTERVENTION
    if (k == "prepare-guidance") {
      require(who == 1 && action &&
                  (phase == Phase::hailed || phase == Phase::ask) &&
                  pos[pc + q.speaker] == Bank,
              "contact lost");
      action->through = now + 60;
      return true;
    }
#endif
    if (k == "hail") {
      phase = Phase::hailed;
      world(now + 1, "demand");
    } else if (k == "bargain") {
      require(!tried && phase == Phase::quoted && e.quote == price,
              "unknown price");
#ifdef T5_INTERVENTION
      if (action) {
        price = action->check(who, a, now);
        tried = true;
        // The skill roll and resource fields live in the per-attempt record.
        // The rest of the movement receipt is compared separately.
        return true;
      }
#endif
      int x = dice.d20(), y = a.adv ? dice.d20() : 0;
      const int value = std::max({x, y, a.floor}) + a.mod - 2 * a.exhaust;
      tried = true;
      if (value >= 20)
        price = 250;
      detail = num(x) + (y ? "," + num(y) : "") + "/" + std::to_string(a.mod) +
               "/" + num(a.floor) + "/" + num(a.exhaust) + "/" +
               std::to_string(value) + "/" + (value >= 20 ? "1" : "0");
    } else if (k == "accept-price" || k == "promise-dragon") {
      require(phase == Phase::quoted && q.speaker == who && e.quote == price,
              "stale terms");
      phase = Phase::pending;
      world(now + 1, "god-reply");
    } else if (k == "screen-approach") {
      if (!contested(i) || !all(rear, Bank) || pos[pc + who] != Bank)
        return false;
      lanes[i].screen = now + 300;
      world(now + 300, "screen-expires", i);
      kick(i, now + 1);
    } else if (k == "deploy-exit") {
      if (lanes[i].crew >= 0 || contested(i) || lanes[i].interrupted > e.start)
        return false;
      move(pc + who, Bank, zone(i, Sill));
      lanes[i].crew = who;
    } else if (k == "cross-crew") {
      if (!safe() || opened > e.start || contested(i) ||
          lanes[i].interrupted > e.start)
        return false;
      move(pc + who, zone(i, Sill), zone(i, Over));
      world(now + 1, "crew-landing", i);
    } else if (k == "walk-exit") {
      move(pc + who, zone(i, Land), zone(i, Line));
      world(now + 1, "resume-lane", i);
    } else if (k == "detour-shelf") {
      move(group(i, Shelf), zone(i, Shelf), zone(i, Line));
      world(now + 1, "resume-lane", i);
    } else if (k == "dispatch-main" || k == "dispatch-vanguard" ||
               k == "dispatch-rearguard") {
      List ids = k == "dispatch-main"
                     ? waiting()
                     : range(k == "dispatch-vanguard" ? front : rear, 4);
      if (ids.empty() || !clear(i) || lanes[i].interrupted > e.start ||
          !std::all_of(ids.begin(), ids.end(),
                       [&](int x) { return pos[x] == Bank || pos[x] == Pen; }))
        return false;
      lanes[i].wave = ids;
      for (int x : ids)
        move(x, pos[x], zone(i, Down));
      if (q.rest && std::find(ids.begin(), ids.end(), q.rest - 1) != ids.end())
        world(now + travel(520), "column-rest", i);
      world(now + travel(1020 + 5 * ((int(ids.size()) - 1) / width)),
            "column-sill", i);
    } else {
      require(k == "request-guard-safety" || k == "request-entry" ||
                  k == "request-alternate",
              "unknown action");
      const int dest = k == "request-guard-safety" ? Safe
                       : k == "request-entry"      ? Camp
                                                   : Alt;
      const List present = applicants(i, dest);
      List yes, no;
      for (int x : e.applicants) {
        if (std::find(present.begin(), present.end(), x) == present.end())
          continue;
        if ((dest == Camp && used >= q.cap) ||
            (dest == Alt && usedAlt >= q.alternate)) {
          require(x < N, "denied guard");
          no.push_back(x);
          if (!wasDenied[x]) {
            refused.push_back(x);
            wasDenied[x] = true;
          }
        } else {
          yes.push_back(x);
          if (dest != Safe) {
            require(x < N && passed[x], "unearned receipt");
            if (dest == Camp)
              used++;
            else
              usedAlt++;
          }
        }
      }
      if (no.empty() && yes.empty())
        return false;
      // The register is in immutable entity order. The speech list stays in
      // filing order.
      auto ordered = yes;
      std::sort(ordered.begin(), ordered.end());
      move(ordered, zone(i, Line), dest);
      if (dest != Safe)
        for (int x : ordered)
          receipts.emplace_back(x, now);
      lanes[i].lastDest = dest;
      lanes[i].denied = no;
      detail = "speech/" + zones[dest] + "/" + join(yes) + "/" + join(no);
    }
    return true;
  }
  void advance(int target) {
    require(target >= now && target <= deadline, "clock reversed");
    while (!agenda.empty() && agenda.top().time <= target &&
           agenda.top().time < deadline) {
      Event e = agenda.top();
      agenda.pop();
      now = e.time;
      changes.clear();
      detail.clear();
      if (e.type == Trigger::End) {
        emit("own-turn-end", e.actor);
        continue;
      }
      bool scheduled = e.type == Trigger::World;
      bool ok = scheduled ? doWorld(e) : finish(e);
      if (ok)
        emit("mutation", e.actor, &e);
      emit(scheduled ? "world"
           : ok      ? "completion"
                     : "failure",
           e.actor, &e, true);
    }
    now = target;
    if (now == deadline)
      emit("deadline");
  }
  void window() {
    for (int who = 0; who < 4; ++who) {
      if (occupied[who] > now) {
        emit("own-turn-skipped", who);
        continue;
      }
      emit("own-turn-start", who);
      agenda.push({now + 6, who, Trigger::End, "", who});
    }
  }

public:
#ifdef T5_INTERVENTION
  Mission(Case scenario, const Party &actors, Support &support)
      : action(&support), q(scenario), party(actors), dice(q.seed) {}
#else
  Mission(Case scenario, const Party &actors)
      : q(scenario), party(actors), dice(q.seed) {}
#endif
  string run(const string &input) {
    trace.reserve(470000);
    trace = "T5 " + input + "\n";
    for (auto &a : party)
      trace += "A " + a.raw + "\n";
    for (int i = 8; i < N; ++i)
      pos[i] = Pen;
    if (q.track >= 0) {
      world(q.at, "pursuit-start");
      world(q.release, "pursuit-end");
    }
    world(0, "order");
    advance(0);
    window();
    int t = (q.feet + 19) / 20 * 6;
    const int end = t + q.span;
    while (t < end) {
      advance(t);
      bool active = false;
#ifdef T5_INTERVENTION
      if (action && phase == Phase::quoted && !tried && action->help) {
        require(pos[pc + 1] == Bank && pos[pc + q.speaker] == Bank &&
                    q.speaker != 1 && occupied[1] <= now,
                "unavailable helper");
        window();
        active = true;
        occupied[1] = now + 6;
        Event aid{now, ++actions, Trigger::Action, "offer-help", 1};
        for (const char *kind : {"start", "begin", "mutation", "completion"})
          emit(kind, 1, &aid);
        action->helpAt = now;
      }
#endif
      for (int who : {3, 1, 0, 2}) {
        Plan chosen = plan(who);
#ifdef T5_INTERVENTION
        if (action && who == 1 && phase == Phase::ask && action->guide) {
          require(chosen.kind.empty() && pos[pc + 1] == Bank &&
                      pos[pc + q.speaker] == Bank && occupied[1] <= now,
                  "cannot cast");
          chosen = {"prepare-guidance"};
        }
#endif
        if (chosen.kind.empty())
          continue;
        if (!active) {
          window();
          active = true;
        }
        start(who, chosen);
      }
      // Only advance past polls when no decision can be made until an event.
      int wake = active           ? t + q.poll
                 : agenda.empty() ? end
                                  : std::min(end, agenda.top().time);
      t += std::max(1, (wake - t + q.poll - 1) / q.poll) * q.poll;
    }
    advance(end);
    advance(deadline);
    trace += "P ";
    for (int i = 0; i < N; i++) {
      if (i)
        trace += ',';
      trace += zones[pos[i]];
    }
    trace += "\nG ";
    for (int i = front; i < pc; i++) {
      if (i != front)
        trace += ',';
      trace += zones[pos[i]];
    }
    trace += "\nI ";
    int delivered = 0;
    std::array<bool, N> admitted{};
    for (auto [x, at] : receipts) {
      if (delivered)
        trace += ',';
      require(!admitted[x] && at < 86400 && (pos[x] == Camp || pos[x] == Alt),
              "late or repeated admission");
      admitted[x] = true;
      delivered++;
      trace += labels[x] + "@" + num(at);
    }
    if (!delivered)
      trace += '-';
    require(delivered == used + usedAlt, "capacity");
    int guards = all(front, Safe) + all(rear, Safe);
    string stage = phase == Phase::performed   ? "performed"
                   : phase == Phase::responded ? "responded"
                   : phase == Phase::settled   ? "settled"
                   : phase == Phase::feeding   ? "feeding"
                   : phase == Phase::pending   ? "considering"
                   : phase == Phase::quoted    ? "quoted"
                   : phase == Phase::hailed    ? "hailed"
                                               : "unasked";
    trace += "\nX " + join(crossed) + "\nF " + join(refused) + "\nE " +
             join(range(8, paid));
    trace += "\nZ " + num(now) + " " + stage + " " + num(price) + " " +
             num(tried) + " " + num(opened) + " " + num(until) + " " +
             num(paid) + " " + num(debt) + " " + num(all(front, Safe)) + "," +
             num(all(rear, Safe)) + " " + num(delivered) + " " +
             num(guards * 27500 + 45 * delivered) + "\n";
#ifdef T5_INTERVENTION
    if (action) {
      action->finish(paid, delivered, guards, opened,
                     receipts.empty() ? 0 : receipts.back().second);
    }
#endif
    return std::move(trace);
  }
};

#ifndef T5_LIBRARY
int main(int argc, char **argv) {
  try {
    require(argc == 5 || (argc == 6 && string(argv[5]) == "bundle"),
            "use column workers scenarios actors folder [bundle]");
    const bool packed = argc == 6;
    std::unordered_set<int> ids;
    int workers = std::stoi(argv[1]);
    require(workers >= 1 && workers <= 16, "workers");
    std::ifstream src(argv[2]);
    Cards stock = cards(argv[3]);
    std::vector<std::pair<Case, string>> cases;
    string row;
    while (getline(src, row)) {
      Case entry(parse(row));
      require(ids.emplace(entry.id).second, "duplicate");
      cases.emplace_back(entry, row);
    }
    require(src.eof() && !cases.empty(), "empty queue");
    require(cases.size() <= 512, "split larger requests");
    std::vector<string> results(packed ? cases.size() : 0);
    std::atomic<size_t> next{0};
    std::atomic<bool> failed{false};
    auto task = [&]() {
      try {
        while (!failed) {
          auto i = next.fetch_add(1, std::memory_order_relaxed);
          if (i >= cases.size())
            break;
          const auto &[q, line] = cases[i];
          string outcome = Mission(q, stock[q.old]).run(line);
          if (packed) {
            results[i] = std::move(outcome);
            continue;
          }
          const auto path = fs::path(argv[4]) / (num(q.id) + ".trace");
          require(!fs::exists(path), "stale output");
          std::ofstream out(path, std::ios::binary);
          out.exceptions(std::ios::badbit | std::ios::failbit);
          out.write(outcome.data(), outcome.size());
          out.close();
        }
      } catch (const std::exception &e) {
        failed = true;
        std::cerr << e.what() << "\n";
      }
    };
    std::vector<std::thread> pool;
    for (int i = 1; i < workers; i++)
      pool.emplace_back(task);
    task();
    for (auto &p : pool)
      p.join();
    if (packed && !failed) {
      const auto path = fs::path(argv[4]) / "run.bin";
      require(!fs::exists(path), "stale bundle");
      std::ofstream out(path, std::ios::binary);
      out.exceptions(std::ios::failbit | std::ios::badbit);
      for (auto &v : results) {
        require(!v.empty() && v.size() <= std::numeric_limits<uint32_t>::max(),
                "invalid block");
        const uint32_t n = uint32_t(v.size());
        const unsigned char header[] = {static_cast<unsigned char>(n),
                                        static_cast<unsigned char>(n >> 8),
                                        static_cast<unsigned char>(n >> 16),
                                        static_cast<unsigned char>(n >> 24)};
        out.write(reinterpret_cast<const char *>(header), 4);
        out.write(v.data(), n);
      }
      out.close();
    }
    return failed ? 2 : 0;
  } catch (const std::exception &e) {
    std::cerr << e.what() << "\n";
    return 2;
  }
}
#endif
