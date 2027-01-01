// classroom.py's own way of learning, natively: mirrored pairs of versions of the network each take a try at a skill, and the better of a
// pair pulls the network its way. One network for every animal, as the school has it, with a part of it for each skill: a lesson puts its own
// part in charge. Every animal learns to fall first. Getting up opens to it when it can fall, walking when it can get up, and what is open
// goes on being practised in turn. Whether it can is told by the network as it is, never by a nudged version of it.
#pragma once
#include "arena.h"
#include <atomic>
#include <chrono>
#include <condition_variable>
#include <mutex>
#include <thread>
#ifdef _WIN32
#define WIN32_LEAN_AND_MEAN
#define NOMINMAX
#include <windows.h>
#endif

// every try is shoved off the line, from behind: how fast, of the root of its height (m/s). 1.2 is the hardest window.py gives
static const double SHOVE[2] = {.4, 1.2};

struct Trainer {
    struct Setting { bool hurry = false; /* before a window that is training */ bool steers = false; /* steer.py over the balance solver, or the network alone */ double nudge = .12, step = .08; double ground = GROUND; int pairs = 24; int what = 2, after = AFTER; /* what moves: 0 the 48 numbers of classroom.py, 1 the skill heads, 2 the whole network */ int hands = 14; std::string file; };       // classroom.py's are .15, .1 and 4 pairs, on its 48 numbers
    struct Turn { double worth = 0.; std::vector<double> gained, up, best, lack, stage, mark, exam; };    // one a step: the mean of its tries, and for each animal what it was learning, how its exams stand, and this step's
    const Zoo& z; Setting set; Row start, brain; std::vector<Param> parts; std::vector<int> whose; std::vector<double> least; std::vector<const Param*> moved; std::vector<Row> slow; Row wide; int steps = 0;
    static constexpr int EXAMS = 2;                                                     // clean tries an animal a step
    std::vector<std::vector<Drop>> drops; std::vector<std::vector<int>> falls; std::vector<double> limp; std::atomic<bool> ready{false};
    std::vector<int> open; std::vector<long> sat; std::vector<std::vector<double>> ring;
    std::vector<Turn> told; std::mutex lock; std::atomic<bool> stop{false}, rest{false}; std::atomic<long> tries{0};
    std::vector<std::thread> pool; std::thread lead;
    std::mutex m; std::condition_variable go, done; std::vector<std::function<void(std::vector<std::unique_ptr<Body>>&)>> jobs; size_t left = 0;

    Trainer(const Zoo& z_, Setting s) : z(z_), set(s), start(z_.start(s.steers)), brain(start), drops(z_.animals.size()), falls(z_.animals.size()), limp(z_.animals.size(), 1.), open(z_.animals.size(), 0), sat(z_.animals.size(), 0), ring(z_.animals.size()) {
        // a steering layer is its own skill's, and its last numbers start at nothing, so they are nudged by a size of their own
        if (set.steers) { parts.reserve(size_t(z.skills)*z.steers.size()); for (int k = 0; k < z.skills; k++) for (auto& p : z.steers) { parts.push_back({p.name, p.size, p.at+size_t(k)*z.steady.size()}); whose.push_back(k); least.push_back(p.name == "M" ? .25 : p.name == "c" ? .5 : 0.); } for (auto& p : parts) { moved.push_back(&p); slow.push_back(Row(p.size)); wide.push_back(0.); } }
        else for (auto& p : z.params) if (p.name == "Q" || (set.what > 0 && p.name == "P") || (set.what > 1 && p.name != "V" && p.name != "R" && p.name != "C")) { moved.push_back(&p); whose.push_back(-1); least.push_back(0.); slow.push_back(Row(p.size)); wide.push_back(0.); }
        load(); for (int h = 0; h < set.hands; h++) pool.emplace_back([this] { hand(); });
    }
    ~Trainer() { stop = true; { std::lock_guard l(m); left -= jobs.size(); jobs.clear(); } go.notify_all(); done.notify_all();         /* tries under way end first: they write into the step's own numbers */ if (lead.joinable()) lead.join(); for (auto& p : pool) p.join(); }
    void begin() { lead = std::thread([this] { ready_up(); while (!stop) { if (rest) std::this_thread::sleep_for(std::chrono::milliseconds(50)); else step(); } }); }
    Row now() { std::lock_guard l(lock); return brain; }

    void hand() {
#ifdef _WIN32
        SetThreadPriority(GetCurrentThread(), set.hurry ? THREAD_PRIORITY_BELOW_NORMAL : THREAD_PRIORITY_LOWEST);                           // the desktop, and the window, come first
#endif
        std::vector<std::unique_ptr<Body>> mine; for (auto& a : z.animals) { mine.push_back(std::make_unique<Body>(z, a)); mine.back()->steps = true; mine.back()->steers = set.steers; }
        for (;;) { std::function<void(std::vector<std::unique_ptr<Body>>&)> job; { std::unique_lock l(m); go.wait(l, [&] { return stop || !jobs.empty(); }); if (stop) return; job = std::move(jobs.back()); jobs.pop_back(); }
            job(mine); tries++; { std::lock_guard l(m); if (left && !--left) done.notify_all(); } }
    }
    void all(std::vector<std::function<void(std::vector<std::unique_ptr<Body>>&)>> todo) { std::unique_lock l(m); if (stop) return; left = todo.size(); jobs = std::move(todo); go.notify_all(); done.wait(l, [&] { return !left; }); }

    // every throw of the falling lesson by a body that just drops. The ones that put it down are the lesson, and where it ends is where getting up starts
    void ready_up() {
        if (ready) return; const size_t n = z.animals.size(); std::vector<std::function<void(std::vector<std::unique_ptr<Body>>&)>> todo; for (auto& d : drops) d.resize(FALLS);
        for (size_t a = 0; a < n; a++) for (int k = 0; k < FALLS; k++) todo.push_back([this, a, k](auto& mine) { mine[a]->drives = HEAD[FALL]; drops[a][size_t(k)] = dropped(*mine[a], z.first, k); });
        all(std::move(todo)); if (stop) return;
        for (size_t a = 0; a < n; a++) { double s = 0.; for (int k = 0; k < FALLS; k++) if (drops[a][size_t(k)].down) { falls[a].push_back(k); s += drops[a][size_t(k)].pain; } if (falls[a].empty()) { falls[a].push_back(0); s = 1.; } limp[a] = s/double(falls[a].size()); }
        ready = true;
    }
    // the `which`-th try at a skill: the same throws round and round, so nobody passes on an easy one
    Ran lesson(Body& b, const double* w, Stage s, size_t which, double speed = -1.) const {
        const size_t a = size_t(&b.a-z.animals.data()); const int k = falls[a][which % falls[a].size()]; b.drives = HEAD[s];
        if (s == FALL) return attempt(b, w, fall(k), nullptr, set.after);
        if (s == RISE) return attempt(b, w, fall(k), &drops[a][size_t(k)].lies, set.after);
        return attempt(b, w, {speed >= 0. ? speed : SHOVE[0]+(SHOVE[1]-SHOVE[0])*double(which % 5)/4., 0.}, nullptr, set.after);
    }
    // its exams, over one round of the throws; the next skill opens when they are good enough
    void sit(Turn& t) { const size_t n = z.animals.size(); t.mark.assign(n, 0.);
        for (size_t a = 0; a < n; a++) { auto& r = ring[a]; for (int e = 0; e < EXAMS; e++) r.push_back(t.exam[a*EXAMS+size_t(e)]); const size_t full = 12; while (r.size() > full) r.erase(r.begin()); double m = 0.; for (double x : r) m += x/double(r.size()); t.mark[a] = m; sat[a] += EXAMS;
            if (r.size() == full && open[a] < WALK && passes(Stage(open[a]), m)) { open[a]++; r.clear(); } } }

    void step() {
        const size_t n = z.animals.size(), pairs = size_t(set.pairs); std::vector<Row> by(pairs); std::vector<Ran> ran(2*pairs), sat_(n*EXAMS); std::vector<double> push(pairs); std::vector<Stage> skill(pairs); std::vector<size_t> which(pairs); size_t many = 0; for (auto* p : moved) many += p->size;
        std::vector<double> size; for (auto* p : moved) { double s = 0; for (size_t i = 0; i < p->size; i++) s += brain[p->at+i]*brain[p->at+i]; size.push_back(std::max(std::sqrt(s/double(p->size)), least[size.size()])); }
        for (size_t k = 0; k < pairs; k++) { std::mt19937_64 r(size_t(steps)*pairs+k+1); std::normal_distribution<double> g; by[k].resize(many); for (double& x : by[k]) x = g(r); push[k] = std::uniform_real_distribution<double>(SHOVE[0], SHOVE[1])(r); which[k] = size_t(r() % 1024);
            const size_t a = k % n, turn = k/n+size_t(steps); skill[k] = Stage(open[a]-int(turn % size_t(open[a]+1))); }                       // what is open, in turn, the newest first
        std::vector<std::function<void(std::vector<std::unique_ptr<Body>>&)>> todo;
        for (size_t a = 0; a < n; a++) for (size_t e = 0; e < EXAMS; e++) todo.push_back([&, a, e](auto& mine) { sat_[a*EXAMS+e] = lesson(*mine[a], brain.data(), Stage(open[a]), size_t(sat[a])+e); });
        for (size_t k = 0; k < 2*pairs; k++) todo.push_back([&, k](auto& mine) { Row w = brain; size_t j = 0; double side = k % 2 ? -1. : 1.; for (size_t q = 0; q < moved.size(); q++) for (size_t i = 0; i < moved[q]->size; i++) w[moved[q]->at+i] += side*set.nudge*size[q]*by[k/2][j++];
            ran[k] = lesson(*mine[(k/2) % n], w.data(), skill[k/2], which[k/2], push[k/2]); });
        all(std::move(todo)); if (stop) return;
        Turn t; t.gained.resize(n); t.up.resize(n); t.best.assign(n, -1e9); t.lack.assign(n*WANTS_, 0.); t.stage.resize(n); t.exam.resize(n*EXAMS); std::vector<double> worth(2*pairs);
        for (size_t k = 0; k < 2*pairs; k++) { const size_t a = (k/2) % n; worth[k] = merit(skill[k/2], ran[k], limp[a], set.ground); t.worth += worth[k]/double(2*pairs); }
        for (size_t a = 0; a < n; a++) { t.stage[a] = open[a]; for (size_t e = 0; e < EXAMS; e++) { const Ran& r = sat_[a*EXAMS+e]; t.exam[a*EXAMS+e] = mark(Stage(open[a]), r, limp[a]); t.gained[a] += r.gained/EXAMS; t.up[a] += (open[a] == RISE ? r.risen : r.up)/EXAMS; t.best[a] = std::max(t.best[a], r.gained); for (int w = 0; w < WANTS_; w++) t.lack[a*WANTS_+size_t(w)] += r.lack[w]/EXAMS; } }
        // how much better one of a pair was, beside how much pairs at that skill differ: pain and ground are not in the same coin
        std::vector<double> better(pairs); double scale[STAGES]{}, had[STAGES]{}; for (size_t k = 0; k < pairs; k++) { better[k] = worth[2*k]-worth[2*k+1]; scale[skill[k]] += better[k]*better[k]; had[skill[k]]++; } for (size_t k = 0; k < pairs; k++) better[k] /= std::sqrt(scale[skill[k]]/had[skill[k]])+1e-9;
        Row next = brain; size_t j = 0; const int k1 = steps+1;
        for (size_t q = 0; q < moved.size(); q++) { const Param& p = *moved[q]; Row slope(p.size); const bool heads = p.name == "P" || p.name == "Q"; double mine = double(pairs);
            if (whose[q] >= 0) { mine = 0.; for (Stage s : skill) mine += HEAD[s] == whose[q]; if (!mine) { j += p.size; continue; } }          // nobody practised this one
            for (size_t k = 0; k < pairs; k++) if (whose[q] < 0 || HEAD[skill[k]] == whose[q]) for (size_t i = 0; i < p.size; i++) { const size_t head = (i % size_t(z.skills*z.wide))/size_t(z.wide); slope[i] += better[k]*by[k][j+i]*(heads ? .5*(ran[2*k].relevant[head]+ran[2*k+1].relevant[head])*z.skills : 1.)/mine; }
            double sq = 0; for (size_t i = 0; i < p.size; i++) { slow[q][i] = .7*slow[q][i]+.3*slope[i]; sq += slope[i]*slope[i]/double(p.size); } wide[q] = .95*wide[q]+.05*sq;
            double over = set.step*size[q]/(1-std::pow(.7, k1))/(std::sqrt(wide[q]/(1-std::pow(.95, k1)))+1e-9); for (size_t i = 0; i < p.size; i++) next[p.at+i] += over*slow[q][i]; j += p.size; }
        { std::lock_guard l(lock); sit(t); brain = std::move(next); told.push_back(std::move(t)); steps++; } if (steps % 5 == 0) save();
    }
    void save() { if (set.file.empty()) return; { std::ofstream f(set.file+".part", std::ios::binary); auto w = [&](const void* p, size_t n) { f.write(static_cast<const char*>(p), std::streamsize(n)); }; uint64_t head[3] = {brain.size(), uint64_t(steps), uint64_t(set.steers ? 9 : set.what)+300}; w(head, 24); w(brain.data(), brain.size()*8); for (auto& s : slow) w(s.data(), s.size()*8); w(wide.data(), wide.size()*8);
            for (auto& t : told) { w(&t.worth, 8); w(t.gained.data(), t.gained.size()*8); w(t.up.data(), t.up.size()*8); w(t.best.data(), t.best.size()*8); for (const auto* v : {&t.lack, &t.stage, &t.exam}) w(v->data(), v->size()*8); } if (!f) return; } std::error_code e; std::filesystem::rename(set.file+".part", set.file, e); }
    void load() { std::ifstream f(set.file, std::ios::binary); uint64_t head[3]; auto r = [&](void* p, size_t n) { f.read(static_cast<char*>(p), std::streamsize(n)); }; if (set.file.empty() || !f) return; r(head, 24); if (!f || head[0] != brain.size() || head[2] != uint64_t(set.steers ? 9 : set.what)+300) return;
        r(brain.data(), brain.size()*8); for (auto& s : slow) r(s.data(), s.size()*8); r(wide.data(), wide.size()*8); for (size_t i = 0; i < head[1]; i++) { Turn t; size_t n = z.animals.size(); t.gained.resize(n); t.up.resize(n); t.best.resize(n); r(&t.worth, 8); r(t.gained.data(), n*8); r(t.up.data(), n*8); r(t.best.data(), n*8); t.lack.resize(n*WANTS_); t.stage.resize(n); t.exam.resize(n*EXAMS); for (auto* v : {&t.lack, &t.stage, &t.exam}) r(v->data(), v->size()*8); if (f) sit(t); told.push_back(t); }
        if (!f) { std::fprintf(stderr, "%s is cut short; starting over\n", set.file.c_str()); brain = start; told.clear(); std::fill(open.begin(), open.end(), 0); std::fill(sat.begin(), sat.end(), 0); for (auto& r_ : ring) r_.clear(); for (auto& s : slow) std::fill(s.begin(), s.end(), 0.); std::fill(wide.begin(), wide.end(), 0.); return; } steps = int(head[1]); }
};
