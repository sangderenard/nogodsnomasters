// The board: what Turing baked, plugged together. No law is written here. A tick is three chips in a row: `mind` (the network, its memory and its sight), on
// the first of every pair `will` (the creatures' own balance solver, steered by what the network said), and `move` (the body). When a try has been run with every
// tick kept (the pool), the loss card says what each tick lacked and the counterweights' card what every eighth did; then it is walked back from its end through the
// three chips' reverses, each tick handing the one before it what its state was worth. `adam` moves the weights.
#pragma once
#define NOMINMAX
#include <windows.h>
#undef far
#undef near
#include <algorithm>
#include <atomic>
#include <chrono>
#include <cmath>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <fstream>
#include <functional>
#include <map>
#include <memory>
#include <mutex>
#include <random>
#include <sstream>
#include <string>
#include <thread>
#include <vector>
using Row = std::vector<double>; using Law = void (*)(void**, void*);
#ifdef HERD_IN_A_HOST                                                                          // a library must not end the program it is in
#include <stdexcept>
[[noreturn]] inline void stop(const std::string& why) { throw std::runtime_error(why); }
#else
[[noreturn]] inline void stop(const std::string& why) { std::fprintf(stderr, "%s\n", why.c_str()); std::exit(1); }
#endif

struct Chip { std::string name; Law run = nullptr; std::vector<size_t> sizes, places; size_t room = 0;      // `places`, `room`: where on a bench its own numbers go (board.py)
    std::map<std::string, int> at;
    int slot(const std::string& n) const { auto i = at.find(n); if (i == at.end()) stop(name+" has no "+n); return i->second; } bool has(const std::string& n) const { return at.count(n); } };
// Room for what a chip works out on its way. Every chip of a thread uses the same bench, so what one says is to be taken before the next one runs.
struct Bench { Row mem; double* at = nullptr; size_t room = 0;
    static size_t wants(const Chip& c) { return c.room; }
    void fit(const Chip& c) { room = std::max(room, wants(c)); } void lay() { mem.assign(room+8, 0.); at = reinterpret_cast<double*>((reinterpret_cast<uintptr_t>(mem.data())+63)/64*64); } };
// A thread's own numbers for one chip.
struct Seat { const Chip* c; Row mem; std::vector<void*> table; Bench own;
    explicit Seat(const Chip& chip, Bench* bench = nullptr) : c(&chip) { if (!bench) { own.fit(chip); own.lay(); bench = &own; } else on = bench; std::vector<bool> in(chip.sizes.size()); for (auto& [n, s] : chip.at) if (n[0] != '=') in[size_t(s)] = true; size_t all = 8; for (size_t i = 0; i < in.size(); i++) if (in[i]) all += (chip.sizes[i]+7)/8*8;
        mem.assign(all, 0.); auto* p = reinterpret_cast<double*>((reinterpret_cast<uintptr_t>(mem.data())+63)/64*64); for (size_t i = 0; i < in.size(); i++) if (in[i]) { table.push_back(p); p += (chip.sizes[i]+7)/8*8; } else table.push_back(bench->at+chip.places[i]); }
    void wear(const std::vector<std::pair<int, size_t>>& its, const Row& numbers) { for (auto& [s, from] : its) std::copy_n(&numbers[from], c->sizes[size_t(s)], static_cast<double*>(table[size_t(s)])); }      // another body: its own constants
    Seat(const Seat&) = delete; Seat(Seat&&) = default;
    double* operator()(const std::string& n) { return static_cast<double*>(table[size_t(c->slot(n))]); } static inline bool foul = false; Bench* on = nullptr; void run() { if (foul && on) std::fill(on->mem.begin(), on->mem.end(), std::nan(""));  c->run(table.data(), nullptr); }
    void put(const std::string& n, const double* from) { auto i = c->at.find(n); if (i != c->at.end()) std::copy_n(from, c->sizes[size_t(i->second)], static_cast<double*>(table[size_t(i->second)])); }      // a chip has no place for what it does not use
    void add(const std::string& n, double* to) { const double* d = (*this)(n); for (size_t i = 0, z = c->sizes[size_t(c->slot(n))]; i < z; i++) to[i] += d[i]; } };

// What a try carries from tick to tick: the body, the network's gates and memory, the loss card's two, what the solver told the motors, and after those what the solver keeps
static const char* const CARRIED[] = {"q", "hips", "turn", "v", "torque", "contact_n", "gates", "hidden", "quick", "slow", "effort", "tight", "damped", "target"}; enum { Q, HIPS, TURN, V, TORQUE, CONTACT, GATES, HIDDEN, QUICK, SLOW, EFFORT, TIGHT, DAMPED, TARGET, KEPT };
constexpr size_t LOOK = 8, LATE = 6;                                                          // ticks between two looks at the counterweights, and looks of hindsight (control.EACH, LATE)
struct Motion { std::string name; int goal, identity; bool once; size_t many; double seconds; const double *q, *hips, *turn, *v, *torque, *contact, *goes; };
enum Which { MIND, WILL, MOVE, LOSS, SWING, POSE, MIND_BACK, WILL_BACK, MOVE_BACK, CHIPS };
struct Animal { std::string name; double dt, tall, weight, stands; const double *keeps, *hips, *peak, *points; size_t many, stride; const double* faces; size_t corners, bones; const double *last, *local; double high; std::vector<std::pair<int, size_t>> own[CHIPS]; std::vector<Motion> motions; };
struct Board {
    std::shared_ptr<Row> kept = std::make_shared<Row>(); Row first; std::vector<std::string> wants, identities; std::vector<std::pair<std::string, size_t>> weights; Chip adam, chips[CHIPS]; std::vector<Animal> animals; size_t many = 0, n = 0, p = 0; std::vector<std::string> part; std::vector<size_t> at; size_t PARTS = 0;      // `n` joints and `p` points of touch, as many for every body
    static void read(std::istream& in, Chip& c, const std::string& folder, bool apart = false) { std::string w, file; size_t k, z; in >> w >> w >> c.name >> file >> k; c.sizes.resize(k); for (auto& s : c.sizes) in >> s; in >> c.room; c.places.resize(c.sizes.size()); for (auto& s : c.places) in >> s; if (apart) { c.room = 0; for (size_t i = 0; i < c.sizes.size(); i++) { c.places[i] = c.room; c.room += (c.sizes[i]+7)/8*8; } } in >> k; while (k--) { in >> w >> z; c.at[w] = int(z); }
            if (file.find(':') == std::string::npos) file = folder+file; if (const auto at = file.rfind("/chips/"); at != std::string::npos && GetFileAttributesA((folder+file.substr(at+1)).c_str()) != INVALID_FILE_ATTRIBUTES) file = folder+file.substr(at+1);      // a board that was moved with its chips uses the ones beside it
            HMODULE lib = LoadLibraryA(file.c_str()); if (!lib) stop("cannot load "+file); c.run = reinterpret_cast<Law>(GetProcAddress(lib, c.name.c_str())); if (!c.run) stop("no "+c.name+" in "+file); }
    explicit Board(const std::string& folder = "", bool apart = false) {      // `apart`: a place of its own for every number, to hold the sharing against
        std::ifstream raw(folder+"board.bin", std::ios::binary | std::ios::ate), in(folder+"board.txt"); if (!raw || !in) stop("no board.bin and board.txt in "+folder);
        Row& numbers = *kept; numbers.resize(size_t(raw.tellg())/8); raw.seekg(0); raw.read(reinterpret_cast<char*>(numbers.data()), std::streamsize(numbers.size()*8)); std::string w; size_t k, z;
        auto chip = [&](Chip& c) { read(in, c, folder, apart); };
        auto place = [&](const double*& p) { size_t x; in >> x; p = &numbers[x]; };
        in >> w >> k; for (size_t i = 0; i < k; i++) { in >> w >> z; weights.push_back({w, z}); many += z; } in >> z; first.assign(&numbers[z], &numbers[z]+many);
        in >> w >> k; wants.resize(k); for (auto& s : wants) in >> s; in >> w >> k; identities.resize(k); for (auto& s : identities) in >> s;
        std::vector<size_t> keeps; for (auto* s : CARRIED) part.push_back(s); in >> w >> k; while (k--) { in >> w >> z; part.push_back(w); keeps.push_back(z); } chip(adam); for (auto& c : chips) chip(c); size_t beasts; in >> w >> beasts >> n >> p;
        for (size_t i = 0; i < beasts; i++) { Animal a; in >> a.name >> a.dt >> a.tall >> a.weight >> a.stands; place(a.hips); place(a.peak); place(a.points); in >> a.many >> a.stride; place(a.faces); in >> a.corners >> a.bones; place(a.last); place(a.local); in >> a.high;
            place(a.keeps); for (auto& o : a.own) { in >> k; while (k--) { int s; in >> s >> z; o.push_back({s, z}); } } in >> w >> k;
            while (k--) { Motion m; in >> m.name >> m.goal >> m.identity >> m.once >> m.many >> m.seconds; for (const double** to : {&m.q, &m.hips, &m.turn, &m.v, &m.torque, &m.contact, &m.goes}) place(*to); a.motions.push_back(m); } animals.push_back(a); }
        PARTS = part.size(); size_t all = 0; for (size_t s = 0; s < PARTS; s++) { at.push_back(all); const Chip& m = chips[MIND]; all += s >= KEPT ? keeps[s-KEPT] : s >= QUICK ? n : m.sizes[size_t(m.slot(part[s]))]; } at.push_back(all);
        if (!in) stop("board.txt is cut short"); }
    // The same bodies with another network card (nets.py): its weights, its `mind`, that one's reverse and its Adam. One that learns by descent has neither of the last two.
    Board(const Board& like, const std::string& folder, const std::string& net) : Board(like) {
        std::ifstream in(folder+"net_"+net+".txt"); std::string w; size_t k, z, from; int learns = 0; if (!(in >> w >> w >> learns)) stop("no net_"+net+".txt in "+folder); weights.clear(); many = 0; in >> w >> k; while (k--) { in >> w >> z; weights.push_back({w, z}); many += z; } in >> from; if (!in || from+many > kept->size()) stop("net_"+net+".txt is not this board's"); first.assign(kept->begin()+long(from), kept->begin()+long(from+many));
        adam = Chip{}; chips[MIND_BACK] = Chip{}; read(in, chips[MIND], folder); if (learns) { read(in, chips[MIND_BACK], folder); read(in, adam, folder); }
        for (auto& a : animals) for (int c : {MIND, MIND_BACK}) { auto& o = a.own[c]; o.clear(); if (c == MIND_BACK && !learns) continue; in >> k; while (k--) { int s; in >> s >> z; o.push_back({s, z}); } } if (!in) stop("net_"+net+".txt is cut short"); }
    size_t of(const std::string& name) const { for (size_t s = 0; s < PARTS; s++) if (part[s] == name) return s; stop("nothing carried is called "+name); } size_t size(size_t s) const { return at[s+1]-at[s]; }
};

struct Push { size_t tick; double x, z; };
// What a try is for: `counts` how much each want counts, `goal` what the network is told, and an example to copy, or none.
constexpr size_t GOALS = 5;
struct Lesson { double goal[GOALS]{}; int identity = 0; Row counts; const Motion* shown = nullptr; bool held = false; double phase = 0., begins = 0.; size_t ticks = 200; std::vector<Push> pushes; Row from; double glass[5]{}; };      // `glass`: a mirror on the floor: whether there is one, where, and the way it faces      // `begins`: ticks before this earn nothing; `held`: shown the one moment at `phase`, not the motion
struct Told { double loss = 0.; Row lacks; double far = 0., up = 0., high = 0., largest = 0., hurt = 0.; bool sound = true; };

struct Player {
    const Board& b; const Animal* body = nullptr; Bench bench; std::vector<Seat> seats; std::vector<Row> pool, say, shows, rows, heard, away; std::vector<char> asked; std::vector<Push> hit; size_t size, drift, pull, stride, shift, flying = 0; double held = 0.;      // `held`: the share of the last walk back's ticks at which the gradient was capped
    const std::atomic<bool>* halt = nullptr; std::atomic<long>* did = nullptr; std::function<void(size_t)> seen;      // `seen`: told of every moment as it comes, the first included
    size_t row, ear, back_rows, back_ears;
    explicit Player(const Board& board) : b(board), size(b.at.back()), drift(b.of("drift")), pull(b.of("pull")), stride(b.of("stride")), shift(b.of("shift")) {
        for (int k = 0; k < CHIPS; k++) if (k != POSE) bench.fit(b.chips[k]); bench.lay(); seats.reserve(CHIPS); for (int k = 0; k < CHIPS; k++) seats.emplace_back(b.chips[k], &bench);
        const Chip& w = b.chips[WILL]; auto z = [&](const char* n) { return w.sizes[size_t(w.slot(n))]; }; row = z("=row"); ear = z("=heard"); back_rows = z("hist")/row; back_ears = z("felt")/ear; }
    // as many threads as the memory that is free has room for, 3 GB of it left alone
    static int room(const Board& b, int most) { size_t one = 0, own = 0; for (int k = 0; k < CHIPS; k++) if (k != POSE) { one = std::max(one, Bench::wants(b.chips[k])); std::vector<bool> in(b.chips[k].sizes.size()); for (auto& [n, s] : b.chips[k].at) if (n[0] != '=') in[size_t(s)] = true; for (size_t i = 0; i < in.size(); i++) if (in[i]) own += b.chips[k].sizes[i]; }
        MEMORYSTATUSEX m{}; m.dwLength = sizeof m; GlobalMemoryStatusEx(&m); const double free = double(m.ullAvailPhys)-3e9, each = 8.*double(one+own)+1e8; return std::clamp(int(free/each), 1, most); }
    Seat& on(int k) { return seats[size_t(k)]; }
    void be(const Animal& a) { if (body == &a) return; body = &a; for (int k = 0; k < CHIPS; k++) on(k).wear(a.own[k], *b.kept); }
    Row stand() const { Row s(size, 0.); std::copy_n(body->hips, 3, &s[b.at[HIPS]]); for (int i = 0; i < 3; i++) s[b.at[TURN]+size_t(4*i)] = 1.; begin(s); return s; }
    void begin(Row& s) const { std::fill(s.begin()+long(b.at[GATES]), s.end(), 0.); std::fill_n(&s[b.at[GATES]], b.size(GATES), .5); std::copy_n(body->keeps, size-b.at[KEPT], &s[b.at[KEPT]]); }      // every switchable layer half open until the discriminator says, and the solver as it starts
    static void mix(const Motion& m, const double* rows, size_t width, double phase, double* out) { double at = m.once ? std::clamp(phase, 0., 1.)*double(m.many-1) : (phase-std::floor(phase))*double(m.many); const size_t i = m.once ? std::min(size_t(at), m.many-2) : size_t(at) % m.many, j = (i+1) % m.many; at -= double(i); for (size_t k = 0; k < width; k++) out[k] = (1-at)*rows[i*width+k]+at*rows[j*width+k]; }
    Row shown(const Motion& m, double phase) const { Row s(size, 0.); mix(m, m.q, b.n, phase, &s[b.at[Q]]); mix(m, m.hips, 3, phase, &s[b.at[HIPS]]); mix(m, m.turn, 9, phase, &s[b.at[TURN]]); mix(m, m.v, 6+b.n, phase, &s[b.at[V]]); mix(m, m.torque, b.n, phase, &s[b.at[TORQUE]]); mix(m, m.contact, b.p, phase, &s[b.at[CONTACT]]); begin(s); if (m.once && (phase <= 0. || phase >= 1.)) std::fill_n(&s[b.at[V]], 6+b.n, 0.); return s; }
    void learn(const double* w) { for (auto& [n, z] : b.weights) { on(MIND).put(n, w); on(MIND_BACK).put(n, w); w += z; } }
    void lay(Seat& to, const Row& s, std::initializer_list<size_t> parts) { for (size_t k : parts) to.put(b.part[k], &s[b.at[k]]); }
    void show(Seat& to, size_t t) { const double one = shows.empty() ? 0. : 1.; to.put("show_on", &one); if (one > 0.) { to.put("show_q", &shows[t][b.at[Q]]); to.put("show_torque", &shows[t][b.at[TORQUE]]); } }
    // the three chips of tick t, and their reverses, are given the same things
    void to_mind(Seat& c, const Lesson& l, size_t t) { lay(c, pool[t], {Q, HIPS, TURN, V, TORQUE, CONTACT, GATES, HIDDEN, pull}); show(c, t); c.put("goal", l.goal); c.put("glass", l.glass); }
    void to_will(Seat& c, size_t t) { const Row& s = pool[t]; lay(c, s, {Q, HIPS, TURN, V, TORQUE, CONTACT}); for (size_t k = KEPT; k < b.PARTS; k++) lay(c, s, {k}); lay(c, pool[t+1], {GATES}); c.put("say", say[t].data()); show(c, t); const double fresh = t == 0; c.put("fresh", &fresh); const size_t now = t/2;
        double *h = c("hist"), *f = c("felt"); for (size_t i = 0; i < back_rows; i++) if (now+i >= back_rows) std::copy_n(rows[now+i-back_rows].data(), row, h+i*row); else std::fill_n(h+i*row, row, 0.); for (size_t i = 0; i < back_ears; i++) if (now+i >= back_ears) std::copy_n(heard[now+i-back_ears].data(), ear, f+i*ear); else std::fill_n(f+i*ear, ear, 0.); }
    void to_move(Seat& c, size_t t) { lay(c, pool[t], {Q, HIPS, TURN, V}); lay(c, pool[t+1], {EFFORT, TIGHT, DAMPED, TARGET, GATES}); c.put("say", say[t].data()); show(c, t); }
    double even(const Lesson& l, size_t t) const { return double(t) >= l.begins ? 1./(double(l.ticks)-l.begins) : 0.; }
    bool flies(const Row& s) const { for (size_t k : {stride, shift}) { const double* f = &s[b.at[k]]; if (f[1] > .5 && f[19] >= 0.) return true; } return false; }
    void judge(const Lesson& l, size_t t) {                                                     // the loss card on the state after tick t, its jolts' memories from before it
        Seat& c = on(LOSS); lay(c, pool[t+1], {Q, HIPS, TURN, V, TORQUE, CONTACT, GATES, stride, shift}); lay(c, pool[t], {QUICK, SLOW}); double* k = c("counts"); for (size_t i = 0; i+2 < l.counts.size(); i++) k[i] = l.counts[i]*even(l, t);
        k[l.counts.size()-3] = flying ? l.counts[l.counts.size()-3]/double(flying) : 0.;      // a step is judged while it is in the air
        if (!shows.empty()) { const Row& e = shows[t+1]; lay_shown(c, e); } }
    void lay_shown(Seat& c, const Row& e) { c.put("show_q", &e[b.at[Q]]); c.put("show_turn", &e[b.at[TURN]]); c.put("show_torque", &e[b.at[TORQUE]]); const double high = e[b.at[HIPS]+1]/body->stands; c.put("show_high", &high); }
    void look(const Lesson& l, size_t t) {                                                     // the counterweights' card on the state after tick t, the last of a look
        Seat& c = on(SWING); const size_t k = (t+1)/LOOK-1; lay(c, pool[t+1], {Q, HIPS, TURN, V, TORQUE, CONTACT, TARGET, drift}); c.put("away", &away[k][0]); c.put("going", &away[k][b.n]); c.put("torque_still", &pool[0][b.at[TORQUE]]); const bool had = k >= LATE && asked[k-LATE]; const double h = had; c.put("had", &h); Row then(b.n, 0.);
        if (had) { const Row& s = pool[t+1-LATE*LOOK]; for (size_t i = 0; i < b.n; i++) then[i] = s[b.at[Q]+i]-s[b.at[TARGET]+i]; } c.put("then", then.data()); const double each = double(LOOK)*even(l, t), w[2] = {l.counts[l.counts.size()-2]*each, l.counts.back()*each}; c.put("counts", w); }
    Told go(const Lesson& l) {
        Told out; out.lacks.assign(l.counts.size(), 0.); pool.assign(l.ticks+1, {}); say.assign(l.ticks, {}); rows.assign((l.ticks+1)/2, {}); heard = rows; shows.clear(); pool[0] = l.from.empty() ? stand() : l.from; hit = l.pushes; Row motion(b.identities.size(), 0.); motion[size_t(l.identity)] = 1.; for (int k : {MIND, MIND_BACK}) on(k).put("motion", motion.data());
        if (l.shown) { if (l.held) shows.assign(l.ticks+1, shown(*l.shown, l.phase)); else for (size_t t = 0; t <= l.ticks; t++) shows.push_back(shown(*l.shown, l.phase+double(t)*body->dt/l.shown->seconds)); }
        const double was = pool[0][b.at[HIPS]+2]; flying = 0;
        if (seen) seen(0);
        for (size_t t = 0; t < l.ticks; t++) { if (halt && *halt) { out.sound = false; return out; } if (did) *did += 2; for (auto& p : hit) if (p.tick == t) { pool[t][b.at[V]] += p.x; pool[t][b.at[V]+2] += p.z; }
            pool[t+1] = pool[t]; Row& s = pool[t+1]; auto take = [&](Seat& c, size_t k, const std::string& n) { std::copy_n(c(n), b.size(k), &s[b.at[k]]); };
            { Seat& c = on(MIND); to_mind(c, l, t); c.run(); say[t].assign(c("=say"), c("=say")+(b.n+1)*(c.c->sizes[size_t(c.c->slot("=say"))]/(b.n+1))); take(c, GATES, "=gates_after"); take(c, HIDDEN, "=hidden_after"); }
            if (t % 2 == 0) { Seat& c = on(WILL); to_will(c, t); c.run(); for (size_t k : {EFFORT, TIGHT, DAMPED, TARGET}) take(c, k, "="+b.part[k]); for (size_t k = KEPT; k < b.PARTS; k++) take(c, k, "="+b.part[k]+"_after"); rows[t/2].assign(c("=row"), c("=row")+row); heard[t/2].assign(c("=heard"), c("=heard")+ear); }
            { Seat& c = on(MOVE); to_move(c, t); c.run(); for (size_t k = Q; k < GATES; k++) take(c, k, "="+b.part[k]+"_after"); }
            if (!std::isfinite(s[b.at[HIPS]+1]) || std::fabs(s[b.at[HIPS]+1]) > 50*body->tall) { out.sound = false; out.loss = 1e3; return out; } flying += flies(s); if (seen) seen(t+1); }
        // all of it is there to be judged now
        std::fill_n(on(LOSS)("g_quick_after"), b.n, 0.); std::fill_n(on(LOSS)("g_slow_after"), b.n, 0.); std::fill_n(on(SWING)("g_away_after"), b.n, 0.); std::fill_n(on(SWING)("g_going_after"), b.n, 0.); away.assign(l.ticks/LOOK+1, Row(2*b.n, 0.)); asked.assign(l.ticks/LOOK+1, 0); const size_t wants = l.counts.size();
        for (size_t t = 0; t < l.ticks; t++) { if (halt && *halt) { out.sound = false; return out; } Row& s = pool[t+1]; { Seat& c = on(LOSS); judge(l, t); c.run(); std::copy_n(c("=quick_after"), b.n, &s[b.at[QUICK]]); std::copy_n(c("=slow_after"), b.n, &s[b.at[SLOW]]); out.loss += *c("=loss"); const double* k = c("=lacks"); for (size_t i = 0; i+2 < wants; i++) out.lacks[i] += i+3 == wants ? k[i]/double(std::max<size_t>(flying, 1)) : k[i]/double(l.ticks); out.hurt += k[4]/double(l.ticks); }
            if ((t+1) % LOOK == 0) { Seat& c = on(SWING); const size_t k = (t+1)/LOOK-1; look(l, t); c.run(); out.loss += *c("=loss"); std::copy_n(c("=away_after"), b.n, &away[k+1][0]); std::copy_n(c("=going_after"), b.n, &away[k+1][b.n]); asked[k] = *c("=asked") > .5; for (size_t i = 0; i < 2; i++) out.lacks[wants-2+i] += c("=lacks")[i]*double(LOOK)/double(l.ticks); }
            out.up += (s[b.at[TURN]+4] > .7 && s[b.at[HIPS]+1] > .7*body->stands)/double(l.ticks); }
        out.sound = std::isfinite(out.loss); out.far = (pool.back()[b.at[HIPS]+2]-was)/body->tall; out.high = pool.back()[b.at[HIPS]+1]/body->stands; return out; }
    // From the end of the try to its beginning. `most` caps what one tick may hand the one before it, in the state's own measure; 0 leaves it as it is.
    double walk_back(const Lesson& l, Row& gradient, double most = 0., Row* first = nullptr) {
        if (!b.chips[MIND_BACK].run) stop("this network card has no reverse");
        held = 0.; Row after(size, 0.), before, swings(2*b.n, 0.); double largest = 0.; std::vector<Row> drows(rows.size()), dheard(rows.size()), owed(l.ticks+1); for (auto& r : drows) r.assign(row, 0.); for (auto& r : dheard) r.assign(ear, 0.);      // `owed`: to a state from a look that came later, by its joints and their targets
        for (size_t t = l.ticks; t-- > 0;) {
            if (halt && *halt) return INFINITY; if (did) *did += 5; auto to = [&](Row& g, size_t k) { return &g[b.at[k]]; }; before.assign(size, 0.); Row dsay(say[t].size(), 0.);
            if (!owed[t+1].empty()) { for (size_t i = 0; i < b.n; i++) { after[b.at[Q]+i] += owed[t+1][i]; after[b.at[TARGET]+i] -= owed[t+1][i]; } }
            if ((t+1) % LOOK == 0) { Seat& c = on(SWING); look(l, t); c.put("g_away_after", &swings[0]); c.put("g_going_after", &swings[b.n]); c.run(); for (size_t k : {size_t(Q), size_t(HIPS), size_t(TURN), size_t(V), size_t(TORQUE), size_t(CONTACT), size_t(TARGET), drift}) c.add("=d_"+b.part[k], to(after, k));
                std::copy_n(c("=d_away"), b.n, &swings[0]); std::copy_n(c("=d_going"), b.n, &swings[b.n]); if (*c("had") > .5) { Row& o = owed[t+1-LATE*LOOK]; o.assign(b.n, 0.); c.add("=d_then", o.data()); } }
            { Seat& c = on(LOSS); judge(l, t); c.put("g_quick_after", to(after, QUICK)); c.put("g_slow_after", to(after, SLOW)); c.run(); for (size_t k : {size_t(Q), size_t(HIPS), size_t(TURN), size_t(V), size_t(TORQUE), size_t(CONTACT), size_t(GATES), stride, shift}) c.add("=d_"+b.part[k], to(after, k)); c.add("=d_quick", to(before, QUICK)); c.add("=d_slow", to(before, SLOW)); }
            { Seat& c = on(MOVE_BACK); to_move(c, t); for (size_t k = Q; k < GATES; k++) c.put("g_"+b.part[k]+"_after", to(after, k)); c.run(); for (size_t k : {Q, HIPS, TURN, V}) c.add("=d_"+b.part[k], to(before, k)); for (size_t k : {EFFORT, TIGHT, DAMPED, TARGET, GATES}) c.add("=d_"+b.part[k], to(after, k)); c.add("=d_say", dsay.data()); }
            if (t % 2) for (size_t i = b.at[EFFORT]; i < size; i++) before[i] += after[i];                                                                 // held from the tick before
            else { Seat& c = on(WILL_BACK); to_will(c, t); for (size_t k : {EFFORT, TIGHT, DAMPED, TARGET}) c.put("g_"+b.part[k], to(after, k)); for (size_t k = KEPT; k < b.PARTS; k++) c.put("g_"+b.part[k]+"_after", to(after, k)); c.put("g_row", drows[t/2].data()); c.put("g_heard", dheard[t/2].data()); c.run();
                for (size_t k : {Q, HIPS, TURN, V, TORQUE, CONTACT}) c.add("=d_"+b.part[k], to(before, k)); for (size_t k = KEPT; k < b.PARTS; k++) c.add("=d_"+b.part[k], to(before, k)); c.add("=d_say", dsay.data()); c.add("=d_gates", to(after, GATES)); const size_t now = t/2; const double *h = c("=d_hist"), *f = c("=d_felt");
                for (size_t i = 0; i < back_rows; i++) if (now+i >= back_rows) for (size_t j = 0; j < row; j++) drows[now+i-back_rows][j] += h[i*row+j]; for (size_t i = 0; i < back_ears; i++) if (now+i >= back_ears) for (size_t j = 0; j < ear; j++) dheard[now+i-back_ears][j] += f[i*ear+j]; }
            { Seat& c = on(MIND_BACK); to_mind(c, l, t); c.put("g_say", dsay.data()); c.put("g_gates_after", to(after, GATES)); c.put("g_hidden_after", to(after, HIDDEN)); c.run(); for (size_t k : {size_t(Q), size_t(HIPS), size_t(TURN), size_t(V), size_t(TORQUE), size_t(CONTACT), size_t(GATES), size_t(HIDDEN), pull}) c.add("=d_"+b.part[k], to(before, k)); double* g = gradient.data(); for (auto& [n, z] : b.weights) { c.add("=d_"+n, g); g += z; } }
            double big = 0.; for (size_t i = b.at[V]; i < b.at[TORQUE]; i++) big += before[i]*before[i]; big = std::sqrt(big); largest = std::max(largest, big); if (!std::isfinite(big)) return INFINITY;
            if (most > 0. && big > most) { const double c = most/big; held += 1./double(l.ticks); auto less = [&](Row& r) { for (double& x : r) x *= c; }; less(before); less(swings); const size_t now = (t+1)/2; for (size_t k = now > back_rows ? now-back_rows : 0; k < now; k++) { less(drows[k]); less(dheard[k]); } for (size_t k = t+1 > LATE*LOOK ? t+1-LATE*LOOK : 0; k <= t; k++) less(owed[k]); }
            after.swap(before); }
        if (first) *first = after; return largest; }
};
