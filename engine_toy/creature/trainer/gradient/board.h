// The board: what Turing baked, plugged together. No law is written here. `ahead` carries a body one tick on (its network, that network's memory, its
// physics), `loss` says what it lacks, `back` is the reverse of `ahead`, and `adam` moves the weights. A try is run forward with every tick kept
// (the pool), then walked back from its end, each tick handing the one before it what its state was worth.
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
#include <mutex>
#include <random>
#include <sstream>
#include <string>
#include <thread>
#include <vector>
using Row = std::vector<double>; using Law = void (*)(void**, void*);
[[noreturn]] inline void stop(const std::string& why) { std::fprintf(stderr, "%s\n", why.c_str()); std::exit(1); }

struct Chip { std::string name; Law run = nullptr; std::vector<size_t> sizes; std::map<std::string, int> at; std::vector<std::pair<int, size_t>> fixed;
    int slot(const std::string& n) const { auto i = at.find(n); if (i == at.end()) stop(name+" has no "+n); return i->second; } bool has(const std::string& n) const { return at.count(n); } };
// A thread's own numbers for one chip.
struct Seat { const Chip* c; Row mem; std::vector<void*> table;
    Seat(const Chip& chip, const Row& numbers) : c(&chip) { size_t all = 8; for (size_t z : chip.sizes) all += (z+7)/8*8; mem.assign(all, 0.); auto* p = reinterpret_cast<double*>((reinterpret_cast<uintptr_t>(mem.data())+63)/64*64);
        for (size_t z : chip.sizes) { table.push_back(p); p += (z+7)/8*8; } for (auto& [s, from] : chip.fixed) std::copy_n(&numbers[from], chip.sizes[size_t(s)], static_cast<double*>(table[size_t(s)])); }
    Seat(const Seat&) = delete; Seat(Seat&&) = default;
    double* operator()(const std::string& n) { return static_cast<double*>(table[size_t(c->slot(n))]); } void run() { c->run(table.data(), nullptr); } };

static const char* const CARRIED[] = {"q", "hips", "turn", "v", "torque", "contact_n", "hidden", "quick", "slow"}; enum { Q, HIPS, TURN, V, TORQUE, CONTACT, HIDDEN, QUICK, SLOW, PARTS };      // the first seven are `ahead`'s, the last two the loss card's
struct Motion { std::string name; size_t many; double seconds; const double *q, *hips, *turn, *v, *torque, *contact, *want, *goes; };
struct Animal { std::string name; size_t n, p; double dt, tall, weight, stands; const double *hips, *peak; Chip ahead, back, loss; std::vector<Motion> motions; size_t at[PARTS+1]; };
struct Board {
    Row numbers, first; std::vector<std::string> wants; std::vector<std::pair<std::string, size_t>> weights; Chip adam; std::vector<Animal> animals; size_t many = 0;
    explicit Board(const std::string& folder = "") {
        std::ifstream raw(folder+"board.bin", std::ios::binary | std::ios::ate), in(folder+"board.txt"); if (!raw || !in) stop("no board.bin and board.txt in "+folder);
        numbers.resize(size_t(raw.tellg())/8); raw.seekg(0); raw.read(reinterpret_cast<char*>(numbers.data()), std::streamsize(numbers.size()*8)); std::string w; size_t k, z;
        auto chip = [&](Chip& c) { std::string file; in >> w >> w >> c.name >> file >> k; c.sizes.resize(k); for (auto& s : c.sizes) in >> s; in >> k; while (k--) { in >> w >> z; c.at[w] = int(z); } in >> k; while (k--) { in >> w >> z; c.fixed.push_back({c.at.at(w), z}); }
            HMODULE lib = LoadLibraryA(file.c_str()); if (!lib) stop("cannot load "+file); c.run = reinterpret_cast<Law>(GetProcAddress(lib, c.name.c_str())); if (!c.run) stop("no "+c.name+" in "+file); };
        in >> w >> k; for (size_t i = 0; i < k; i++) { in >> w >> z; weights.push_back({w, z}); many += z; } in >> z; first.assign(&numbers[z], &numbers[z]+many);
        in >> w >> k; wants.resize(k); for (auto& s : wants) in >> s; chip(adam); size_t beasts; in >> w >> beasts;
        for (size_t i = 0; i < beasts; i++) { Animal a; size_t h, e; in >> a.name >> a.n >> a.p >> a.dt >> a.tall >> a.weight >> a.stands >> h >> e; a.hips = &numbers[h]; a.peak = &numbers[e]; chip(a.ahead); chip(a.back); chip(a.loss); in >> w >> k;
            while (k--) { Motion m; size_t at[8]; in >> m.name >> m.many >> m.seconds; for (auto& x : at) in >> x; const double** to[] = {&m.q, &m.hips, &m.turn, &m.v, &m.torque, &m.contact, &m.want, &m.goes}; for (int j = 0; j < 8; j++) *to[j] = &numbers[at[j]]; a.motions.push_back(m); }
            size_t all = 0; for (int s = 0; s < PARTS; s++) { a.at[s] = all; all += s >= QUICK ? a.n : a.ahead.sizes[size_t(a.ahead.slot(CARRIED[s]))]; } a.at[PARTS] = all; animals.push_back(a); }
        if (!in) stop("board.txt is cut short"); }
};

struct Push { size_t tick; double x, z; };
// What a try is for: `counts` how much each want counts, `goal` what the network is told, and an example to copy, or none.
struct Lesson { double goal[4]{}; Row counts; const Motion* shown = nullptr; double phase = 0., begins = 0.; size_t ticks = 200; std::vector<Push> pushes; Row from; };      // `begins`: ticks before this earn nothing
struct Told { double loss = 0.; Row lacks; double far = 0., up = 0., high = 0., largest = 0., hurt = 0.; bool sound = true; };

struct Player {
    const Board& b; const Animal& a; Seat ahead, back, loss; std::vector<Row> pool; std::vector<Push> hit; size_t size; const std::atomic<bool>* halt = nullptr;
    Player(const Board& board, const Animal& animal) : b(board), a(animal), ahead(a.ahead, b.numbers), back(a.back, b.numbers), loss(a.loss, b.numbers), size(a.at[PARTS]) {}
    Row stand() const { Row s(size, 0.); std::copy_n(a.hips, 3, &s[a.at[HIPS]]); for (int i = 0; i < 3; i++) s[a.at[TURN]+size_t(4*i)] = 1.; return s; }
    static void mix(const double* rows, size_t width, size_t many, double phase, double* out) { double at = (phase-std::floor(phase))*double(many); const size_t i = size_t(at) % many, j = (i+1) % many; at -= std::floor(at); for (size_t k = 0; k < width; k++) out[k] = (1-at)*rows[i*width+k]+at*rows[j*width+k]; }
    Row shown(const Motion& m, double phase) const { Row s(size, 0.); mix(m.q, a.n, m.many, phase, &s[a.at[Q]]); mix(m.hips, 3, m.many, phase, &s[a.at[HIPS]]); mix(m.turn, 9, m.many, phase, &s[a.at[TURN]]); mix(m.v, 6+a.n, m.many, phase, &s[a.at[V]]); mix(m.torque, a.n, m.many, phase, &s[a.at[TORQUE]]); mix(m.contact, a.p, m.many, phase, &s[a.at[CONTACT]]); return s; }
    void learn(const double* w) { for (auto& [n, z] : b.weights) { std::copy_n(w, z, ahead(n)); std::copy_n(w, z, back(n)); w += z; } }
    void lay(Seat& to, const Row& s, int parts) { for (int k = 0; k < parts; k++) std::copy_n(&s[a.at[k]], a.at[k+1]-a.at[k], to(CARRIED[k])); }
    void judge(const Lesson& l, size_t t) {                                                     // the loss card on the state after tick t, its jolts' memories from before it
        Row s = pool[t+1]; for (int k : {QUICK, SLOW}) std::copy_n(&pool[t][a.at[k]], a.n, &s[a.at[k]]); lay(loss, s, HIDDEN); std::copy_n(&s[a.at[QUICK]], a.n, loss("quick")); std::copy_n(&s[a.at[SLOW]], a.n, loss("slow"));
        const double even = double(t) >= l.begins ? 1./(double(l.ticks)-l.begins) : 0.; for (size_t i = 0; i < l.counts.size(); i++) loss("counts")[i] = l.counts[i]*even;
        if (l.shown) { const double ph = l.phase+double(t+1)*a.dt/l.shown->seconds; Row e = shown(*l.shown, ph); std::copy_n(&e[0], a.n, loss("show_q")); std::copy_n(&e[a.at[TURN]], 9, loss("show_turn")); std::copy_n(&e[a.at[TORQUE]], a.n, loss("show_torque")); loss("show_high")[0] = e[a.at[HIPS]+1]/a.stands; } }
    Told go(const Lesson& l) {
        Told out; out.lacks.assign(l.counts.size(), 0.); pool.assign(l.ticks+1, {}); pool[0] = l.from.empty() ? stand() : l.from; hit = l.pushes; std::copy_n(l.goal, 4, ahead("goal")); std::copy_n(l.goal, 4, back("goal"));
        std::fill_n(loss("g_quick_after"), a.n, 0.); std::fill_n(loss("g_slow_after"), a.n, 0.); const double was = pool[0][a.at[HIPS]+2];
        for (size_t t = 0; t < l.ticks; t++) { if (halt && *halt) { out.sound = false; return out; } for (auto& p : hit) if (p.tick == t) { pool[t][a.at[V]] += p.x; pool[t][a.at[V]+2] += p.z; }
            lay(ahead, pool[t], QUICK); ahead.run(); Row& s = pool[t+1]; s.assign(size, 0.); for (int k = 0; k < QUICK; k++) std::copy_n(ahead("="+std::string(CARRIED[k])+"_after"), a.at[k+1]-a.at[k], &s[a.at[k]]);
            if (!std::isfinite(s[a.at[HIPS]+1]) || std::fabs(s[a.at[HIPS]+1]) > 50*a.tall) { out.sound = false; out.loss = 1e3; return out; }
            judge(l, t); loss.run(); std::copy_n(loss("=quick_after"), a.n, &s[a.at[QUICK]]); std::copy_n(loss("=slow_after"), a.n, &s[a.at[SLOW]]); out.loss += *loss("=loss"); const double* k = loss("=lacks"); for (size_t i = 0; i < out.lacks.size(); i++) out.lacks[i] += k[i]/double(l.ticks);
            out.hurt += k[4]/double(l.ticks); out.up += (s[a.at[TURN]+4] > .7 && s[a.at[HIPS]+1] > .7*a.stands)/double(l.ticks); }
        out.far = (pool.back()[a.at[HIPS]+2]-was)/a.tall; out.high = pool.back()[a.at[HIPS]+1]/a.stands; return out; }
    // From the end of the try to its beginning. `most` caps what one tick may hand the one before it, in the state's own measure; 0 leaves it as it is.
    double walk_back(const Lesson& l, Row& gradient, double most = 0., Row* first = nullptr) {
        Row after(size, 0.); double largest = 0.; std::vector<const double*> gw; std::vector<std::pair<size_t, size_t>> gt; size_t o = 0; for (auto& [n, z] : b.weights) { gw.push_back(back("=d_"+n)); gt.push_back({o, z}); o += z; }
        for (size_t t = l.ticks; t-- > 0;) {
            if (halt && *halt) return INFINITY;
            judge(l, t); std::copy_n(&after[a.at[QUICK]], a.n, loss("g_quick_after")); std::copy_n(&after[a.at[SLOW]], a.n, loss("g_slow_after")); loss.run();
            for (int k = 0; k < HIDDEN; k++) { const double* d = loss("=d_"+std::string(CARRIED[k])); double* g = back("g_"+std::string(CARRIED[k])+"_after"); for (size_t i = 0, z = a.at[k+1]-a.at[k]; i < z; i++) g[i] = after[a.at[k]+i]+d[i]; }
            std::copy_n(&after[a.at[HIDDEN]], a.at[HIDDEN+1]-a.at[HIDDEN], back("g_hidden_after")); lay(back, pool[t], QUICK); back.run();
            for (size_t i = 0; i < gw.size(); i++) for (size_t j = 0; j < gt[i].second; j++) gradient[gt[i].first+j] += gw[i][j];
            for (int k = 0; k < QUICK; k++) std::copy_n(back("=d_"+std::string(CARRIED[k])), a.at[k+1]-a.at[k], &after[a.at[k]]); std::copy_n(loss("=d_quick"), a.n, &after[a.at[QUICK]]); std::copy_n(loss("=d_slow"), a.n, &after[a.at[SLOW]]);
            double big = 0.; for (size_t i = a.at[V]; i < a.at[TORQUE]; i++) big += after[i]*after[i]; big = std::sqrt(big); largest = std::max(largest, big); if (!std::isfinite(big)) return INFINITY; if (most > 0. && big > most) for (double& x : after) x *= most/big; }
        if (first) *first = after; return largest; }
};
