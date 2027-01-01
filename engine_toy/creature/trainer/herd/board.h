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

struct Chip { std::string name; Law run = nullptr; std::vector<size_t> sizes; std::map<std::string, int> at;
    int slot(const std::string& n) const { auto i = at.find(n); if (i == at.end()) stop(name+" has no "+n); return i->second; } bool has(const std::string& n) const { return at.count(n); } };
// A thread's own numbers for one chip.
struct Seat { const Chip* c; Row mem; std::vector<void*> table;
    explicit Seat(const Chip& chip) : c(&chip) { size_t all = 8; for (size_t z : chip.sizes) all += (z+7)/8*8; mem.assign(all, 0.); auto* p = reinterpret_cast<double*>((reinterpret_cast<uintptr_t>(mem.data())+63)/64*64);
        for (size_t z : chip.sizes) { table.push_back(p); p += (z+7)/8*8; } }
    void wear(const std::vector<std::pair<int, size_t>>& own, const Row& numbers) { for (auto& [s, from] : own) std::copy_n(&numbers[from], c->sizes[size_t(s)], static_cast<double*>(table[size_t(s)])); }      // another body: its own constants
    Seat(const Seat&) = delete; Seat(Seat&&) = default;
    double* operator()(const std::string& n) { return static_cast<double*>(table[size_t(c->slot(n))]); } void run() { c->run(table.data(), nullptr); } };

static const char* const CARRIED[] = {"q", "hips", "turn", "v", "torque", "contact_n", "gates", "hidden", "quick", "slow"}; enum { Q, HIPS, TURN, V, TORQUE, CONTACT, GATES, HIDDEN, QUICK, SLOW, PARTS };      // the first eight are `ahead`'s; the loss card reads the first seven and the last two
struct Motion { std::string name; int goal, identity; bool once; size_t many; double seconds; const double *q, *hips, *turn, *v, *torque, *contact, *goes; };
enum Which { AHEAD, BACK, LOSS, POSE, CHIPS };
struct Animal { std::string name; double dt, tall, weight, stands; const double *hips, *peak, *points; size_t many, stride; const double* faces; size_t corners, bones; const double *last, *local; double high; std::vector<std::pair<int, size_t>> own[CHIPS]; std::vector<Motion> motions; };
struct Board {
    Row numbers, first; std::vector<std::string> wants, identities; std::vector<std::pair<std::string, size_t>> weights; Chip adam, chips[CHIPS]; std::vector<Animal> animals; size_t many = 0, n = 0, p = 0, at[PARTS+1]{};      // `n` joints and `p` points of touch, as many for every body
    explicit Board(const std::string& folder = "") {
        std::ifstream raw(folder+"board.bin", std::ios::binary | std::ios::ate), in(folder+"board.txt"); if (!raw || !in) stop("no board.bin and board.txt in "+folder);
        numbers.resize(size_t(raw.tellg())/8); raw.seekg(0); raw.read(reinterpret_cast<char*>(numbers.data()), std::streamsize(numbers.size()*8)); std::string w; size_t k, z;
        auto chip = [&](Chip& c) { std::string file; in >> w >> w >> c.name >> file >> k; c.sizes.resize(k); for (auto& s : c.sizes) in >> s; in >> k; while (k--) { in >> w >> z; c.at[w] = int(z); }
            HMODULE lib = LoadLibraryA(file.c_str()); if (!lib) stop("cannot load "+file); c.run = reinterpret_cast<Law>(GetProcAddress(lib, c.name.c_str())); if (!c.run) stop("no "+c.name+" in "+file); };
        auto place = [&](const double*& p) { size_t x; in >> x; p = &numbers[x]; };
        in >> w >> k; for (size_t i = 0; i < k; i++) { in >> w >> z; weights.push_back({w, z}); many += z; } in >> z; first.assign(&numbers[z], &numbers[z]+many);
        in >> w >> k; wants.resize(k); for (auto& s : wants) in >> s; in >> w >> k; identities.resize(k); for (auto& s : identities) in >> s; chip(adam); for (auto& c : chips) chip(c); size_t beasts; in >> w >> beasts >> n >> p;
        for (size_t i = 0; i < beasts; i++) { Animal a; in >> a.name >> a.dt >> a.tall >> a.weight >> a.stands; place(a.hips); place(a.peak); place(a.points); in >> a.many >> a.stride; place(a.faces); in >> a.corners >> a.bones; place(a.last); place(a.local); in >> a.high;
            for (auto& o : a.own) { in >> k; while (k--) { int s; in >> s >> z; o.push_back({s, z}); } } in >> w >> k;
            while (k--) { Motion m; in >> m.name >> m.goal >> m.identity >> m.once >> m.many >> m.seconds; for (const double** to : {&m.q, &m.hips, &m.turn, &m.v, &m.torque, &m.contact, &m.goes}) place(*to); a.motions.push_back(m); } animals.push_back(a); }
        size_t all = 0; for (int s = 0; s < PARTS; s++) { at[s] = all; all += s >= QUICK ? n : chips[AHEAD].sizes[size_t(chips[AHEAD].slot(CARRIED[s]))]; } at[PARTS] = all;
        if (!in) stop("board.txt is cut short"); }
};

struct Push { size_t tick; double x, z; };
// What a try is for: `counts` how much each want counts, `goal` what the network is told, and an example to copy, or none.
constexpr size_t GOALS = 5;
struct Lesson { double goal[GOALS]{}; int identity = 0; Row counts; const Motion* shown = nullptr; bool held = false; double phase = 0., begins = 0.; size_t ticks = 200; std::vector<Push> pushes; Row from; };      // `begins`: ticks before this earn nothing; `held`: shown the one moment at `phase`, not the motion
struct Told { double loss = 0.; Row lacks; double far = 0., up = 0., high = 0., largest = 0., hurt = 0.; bool sound = true; };

struct Player {
    const Board& b; const Animal* body = nullptr; Seat ahead, back, loss; std::vector<Row> pool; std::vector<Push> hit; size_t size; double held = 0.;      // `held`: the share of the last walk back's ticks at which the gradient was capped
    const std::atomic<bool>* halt = nullptr;
    explicit Player(const Board& board) : b(board), ahead(b.chips[AHEAD]), back(b.chips[BACK]), loss(b.chips[LOSS]), size(b.at[PARTS]) {}
    void be(const Animal& a) { if (body == &a) return; body = &a; ahead.wear(a.own[AHEAD], b.numbers); back.wear(a.own[BACK], b.numbers); loss.wear(a.own[LOSS], b.numbers); }
    Row stand() const { Row s(size, 0.); std::copy_n(body->hips, 3, &s[b.at[HIPS]]); for (int i = 0; i < 3; i++) s[b.at[TURN]+size_t(4*i)] = 1.; half(s); return s; }
    void half(Row& s) const { std::fill(&s[b.at[GATES]], &s[b.at[GATES]]+(b.at[HIDDEN]-b.at[GATES]), .5); }      // every switchable layer half open, until the discriminator says
    static void mix(const Motion& m, const double* rows, size_t width, double phase, double* out) { double at = m.once ? std::clamp(phase, 0., 1.)*double(m.many-1) : (phase-std::floor(phase))*double(m.many); const size_t i = m.once ? std::min(size_t(at), m.many-2) : size_t(at) % m.many, j = (i+1) % m.many; at -= double(i); for (size_t k = 0; k < width; k++) out[k] = (1-at)*rows[i*width+k]+at*rows[j*width+k]; }
    Row shown(const Motion& m, double phase) const { Row s(size, 0.); mix(m, m.q, b.n, phase, &s[b.at[Q]]); mix(m, m.hips, 3, phase, &s[b.at[HIPS]]); mix(m, m.turn, 9, phase, &s[b.at[TURN]]); mix(m, m.v, 6+b.n, phase, &s[b.at[V]]); mix(m, m.torque, b.n, phase, &s[b.at[TORQUE]]); mix(m, m.contact, b.p, phase, &s[b.at[CONTACT]]); half(s); if (m.once && (phase <= 0. || phase >= 1.)) std::fill_n(&s[b.at[V]], 6+b.n, 0.); return s; }
    void learn(const double* w) { for (auto& [n, z] : b.weights) { std::copy_n(w, z, ahead(n)); std::copy_n(w, z, back(n)); w += z; } }
    void lay(Seat& to, const Row& s, int parts) { for (int k = 0; k < parts; k++) std::copy_n(&s[b.at[k]], b.at[k+1]-b.at[k], to(CARRIED[k])); }
    void judge(const Lesson& l, size_t t) {                                                     // the loss card on the state after tick t, its jolts' memories from before it
        Row s = pool[t+1]; for (int k : {QUICK, SLOW}) std::copy_n(&pool[t][b.at[k]], b.n, &s[b.at[k]]); lay(loss, s, HIDDEN); std::copy_n(&s[b.at[QUICK]], b.n, loss("quick")); std::copy_n(&s[b.at[SLOW]], b.n, loss("slow"));
        const double even = double(t) >= l.begins ? 1./(double(l.ticks)-l.begins) : 0.; for (size_t i = 0; i < l.counts.size(); i++) loss("counts")[i] = l.counts[i]*even;
        if (l.shown) { const double ph = l.phase+(l.held ? 0. : double(t+1)*body->dt/l.shown->seconds); Row e = shown(*l.shown, ph); std::copy_n(&e[0], b.n, loss("show_q")); std::copy_n(&e[b.at[TURN]], 9, loss("show_turn")); std::copy_n(&e[b.at[TORQUE]], b.n, loss("show_torque")); loss("show_high")[0] = e[b.at[HIPS]+1]/body->stands; } }
    Told go(const Lesson& l) {
        Told out; out.lacks.assign(l.counts.size(), 0.); pool.assign(l.ticks+1, {}); pool[0] = l.from.empty() ? stand() : l.from; hit = l.pushes; std::copy_n(l.goal, GOALS, ahead("goal")); std::copy_n(l.goal, GOALS, back("goal")); for (Seat* s : {&ahead, &back}) for (size_t i = 0; i < b.identities.size(); i++) (*s)("motion")[i] = int(i) == l.identity;
        std::fill_n(loss("g_quick_after"), b.n, 0.); std::fill_n(loss("g_slow_after"), b.n, 0.); const double was = pool[0][b.at[HIPS]+2];
        for (size_t t = 0; t < l.ticks; t++) { if (halt && *halt) { out.sound = false; return out; } for (auto& p : hit) if (p.tick == t) { pool[t][b.at[V]] += p.x; pool[t][b.at[V]+2] += p.z; }
            lay(ahead, pool[t], QUICK); ahead.run(); Row& s = pool[t+1]; s.assign(size, 0.); for (int k = 0; k < QUICK; k++) std::copy_n(ahead("="+std::string(CARRIED[k])+"_after"), b.at[k+1]-b.at[k], &s[b.at[k]]);
            if (!std::isfinite(s[b.at[HIPS]+1]) || std::fabs(s[b.at[HIPS]+1]) > 50*body->tall) { out.sound = false; out.loss = 1e3; return out; }
            judge(l, t); loss.run(); std::copy_n(loss("=quick_after"), b.n, &s[b.at[QUICK]]); std::copy_n(loss("=slow_after"), b.n, &s[b.at[SLOW]]); out.loss += *loss("=loss"); const double* k = loss("=lacks"); for (size_t i = 0; i < out.lacks.size(); i++) out.lacks[i] += k[i]/double(l.ticks);
            out.hurt += k[4]/double(l.ticks); out.up += (s[b.at[TURN]+4] > .7 && s[b.at[HIPS]+1] > .7*body->stands)/double(l.ticks); }
        out.far = (pool.back()[b.at[HIPS]+2]-was)/body->tall; out.high = pool.back()[b.at[HIPS]+1]/body->stands; return out; }
    // From the end of the try to its beginning. `most` caps what one tick may hand the one before it, in the state's own measure; 0 leaves it as it is.
    double walk_back(const Lesson& l, Row& gradient, double most = 0., Row* first = nullptr) {
        held = 0.; Row after(size, 0.); double largest = 0.; std::vector<const double*> gw; std::vector<std::pair<size_t, size_t>> gt; size_t o = 0; for (auto& [n, z] : b.weights) { gw.push_back(back("=d_"+n)); gt.push_back({o, z}); o += z; }
        for (size_t t = l.ticks; t-- > 0;) {
            if (halt && *halt) return INFINITY;
            judge(l, t); std::copy_n(&after[b.at[QUICK]], b.n, loss("g_quick_after")); std::copy_n(&after[b.at[SLOW]], b.n, loss("g_slow_after")); loss.run();
            for (int k = 0; k < HIDDEN; k++) { const double* d = loss("=d_"+std::string(CARRIED[k])); double* g = back("g_"+std::string(CARRIED[k])+"_after"); for (size_t i = 0, z = b.at[k+1]-b.at[k]; i < z; i++) g[i] = after[b.at[k]+i]+d[i]; }
            std::copy_n(&after[b.at[HIDDEN]], b.at[HIDDEN+1]-b.at[HIDDEN], back("g_hidden_after")); lay(back, pool[t], QUICK); back.run();
            for (size_t i = 0; i < gw.size(); i++) for (size_t j = 0; j < gt[i].second; j++) gradient[gt[i].first+j] += gw[i][j];
            for (int k = 0; k < QUICK; k++) std::copy_n(back("=d_"+std::string(CARRIED[k])), b.at[k+1]-b.at[k], &after[b.at[k]]); std::copy_n(loss("=d_quick"), b.n, &after[b.at[QUICK]]); std::copy_n(loss("=d_slow"), b.n, &after[b.at[SLOW]]);
            double big = 0.; for (size_t i = b.at[V]; i < b.at[TORQUE]; i++) big += after[i]*after[i]; big = std::sqrt(big); largest = std::max(largest, big); if (!std::isfinite(big)) return INFINITY; if (most > 0. && big > most) held += 1./double(l.ticks); if (most > 0. && big > most) for (double& x : after) x *= most/big; }
        if (first) *first = after; return largest; }
};
