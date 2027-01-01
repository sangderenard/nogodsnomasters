// What they practise, and how it is learned: every try's own gradient, all the way back to its first tick, and ordinary Adam.
#pragma once
#include "board.h"
enum Skill { FALL, RISE, WALK, MIRROR, SKILLS }; static const char* const SKILL[] = {"learning to fall", "learning to get up", "learning to walk", "mirror neuron training"};
//                                     self ears horizon tip pain low behind effort mirror
static const double COUNTS[SKILLS][9] = {{.05, .1, .1, .05, 1., 0., 0., .02, 0.}, {.3, .1, .5, 1., .1, 1., 0., .02, 0.}, {.2, .1, .2, 1., .3, .5, .5, .02, 0.}, {0., .02, .05, .3, .1, .2, 0., 0., 1.}};
struct Round { double loss[8][SKILLS]{}, mark[8][SKILLS]{}; int tries[8][SKILLS]{}; double length = 0., seconds = 0.; };
struct School {
    const Board& b; Row w, m, v; long steps = 0, rounds = 0; double rate = 1e-3, clip = 1., longest = 1.; int workers; std::vector<std::vector<Player>> players; Seat adam; std::mt19937_64 dice{11}; std::vector<std::vector<Row>> lying; std::mutex door; std::atomic<bool> halt{false}; std::atomic<int> ahead{0}, back{0}, asked{0};
    std::function<void(size_t, Skill, const Lesson&, const Player&, const Told&)> watch;                      // shown every try as soon as it has been run
    School(const Board& board, int threads) : b(board), w(board.first), m(board.many, 0.), v(board.many, 0.), workers(threads), adam(board.adam, board.numbers), lying(board.animals.size()) { players.resize(size_t(threads)); for (auto& p : players) for (auto& a : b.animals) { p.emplace_back(b, a); p.back().halt = &halt; } }
    double any(double lo, double hi) { return std::uniform_real_distribution<double>(lo, hi)(dice); }
    size_t beats(const Animal& a, double k) const { return size_t(k*std::sqrt(a.tall)/a.dt); }                                          // a length of time in the body's own measure
    Lesson lesson(size_t who, Skill s) {
        const Animal& a = b.animals[who]; Lesson l; l.counts.assign(COUNTS[s], COUNTS[s]+b.wants.size()); l.goal[s == MIRROR ? WALK : s] = 1.; const double root = std::sqrt(a.tall), way = any(0, 6.2831853);
        if (s == MIRROR) { l.shown = &a.motions[size_t(any(0, double(a.motions.size())-1e-9))]; l.phase = any(0, 1); l.goal[MIRROR] = 1.; l.ticks = beats(a, longest*any(.3, 1.)); l.from = players[0][who].shown(*l.shown, l.phase); for (size_t i = a.at[V]; i < a.at[TORQUE]; i++) l.from[i] += .05*any(-1, 1); }
        if (s == FALL) { const double k = any(1.6, 2.6)*root; l.pushes = {{4, k*std::sin(way), k*std::cos(way)}}; l.ticks = beats(a, 1.6); }
        if (s == RISE) { auto& beds = lying[who]; if (beds.empty()) return lesson(who, FALL); l.from = beds[size_t(any(0, double(beds.size())-1e-9))]; l.ticks = beats(a, 2.); l.begins = .3*double(l.ticks); }
        if (s == WALK) { const double k = any(0, .25)*root; l.pushes = {{4, k*std::sin(way), k*std::cos(way)}}; l.ticks = beats(a, 2.); if (any(0, 1) < .5) { const Motion& e = a.motions[0]; l.from = players[0][who].shown(e, any(0, 1)); } }
        return l; }
    static double mark(Skill s, const Told& o) { return s == FALL ? o.hurt : s == RISE ? o.high : s == WALK ? o.far : o.lacks[8]; }
    void each(size_t jobs, const std::function<void(size_t, int)>& f) { std::atomic<size_t> next{0}; std::vector<std::thread> t; for (int k = 0; k < workers; k++) t.emplace_back([&, k] { SetThreadPriority(GetCurrentThread(), THREAD_PRIORITY_LOWEST); for (size_t j; !halt && (j = next++) < jobs;) f(j, k); }); for (auto& x : t) x.join(); }
    Round round(std::vector<std::pair<size_t, Skill>> who) {
        for (auto& [a, s] : who) if (s == RISE && lying[a].empty()) s = FALL;                                     // nothing lies anywhere yet to get up from
        ahead = back = 0; asked = int(who.size());
        const auto began = std::chrono::steady_clock::now(); std::vector<Lesson> ls; for (auto& [a, s] : who) ls.push_back(lesson(a, s)); std::vector<Told> told(who.size()); std::vector<Row> gs(who.size()); std::vector<Row> ends(who.size());
        each(who.size(), [&](size_t j, int k) { Player& p = players[size_t(k)][who[j].first]; p.learn(w.data()); told[j] = p.go(ls[j]); ahead++; if (!told[j].sound) { back++; return; } if (watch) watch(who[j].first, who[j].second, ls[j], p, told[j]); ends[j] = p.pool.back(); Row g(b.many, 0.); if (std::isfinite(told[j].largest = p.walk_back(ls[j], g, 30.))) gs[j] = std::move(g); back++; });
        Round out; if (halt) return out; Row g(b.many, 0.); int heard = 0;
        for (size_t j = 0; j < who.size(); j++) { const auto [a, s] = who[j]; if (!told[j].sound) continue; out.loss[a][s] += told[j].loss; out.mark[a][s] += mark(s, told[j]); out.tries[a][s]++;
            if (s == FALL && told[j].high < .6) { Row e = ends[j]; std::fill_n(&e[b.animals[a].at[HIDDEN]], e.size()-b.animals[a].at[HIDDEN], 0.); auto& beds = lying[a]; if (beds.size() < 24) beds.push_back(e); else beds[size_t(any(0, 23.99))] = e; }
            if (gs[j].empty()) continue; double len = 0.; for (double x : gs[j]) len += x*x; len = std::sqrt(len); if (!std::isfinite(len)) continue; const double c = std::min(1., 10./(len+1e-30)); for (size_t i = 0; i < b.many; i++) g[i] += c*gs[j][i]; heard++; }      // no one try shouts the others down
        if (heard) { for (double& x : g) x /= heard; steps++; std::copy(w.begin(), w.end(), adam("w")); std::copy(g.begin(), g.end(), adam("g")); std::copy(m.begin(), m.end(), adam("m")); std::copy(v.begin(), v.end(), adam("v")); *adam("rate") = rate; *adam("most") = clip; *adam("one") = std::pow(.9, steps); *adam("two") = std::pow(.999, steps); adam.run();
            std::lock_guard<std::mutex> k(door); std::copy_n(adam("=w_after"), b.many, w.begin()); std::copy_n(adam("=m_after"), b.many, m.begin()); std::copy_n(adam("=v_after"), b.many, v.begin()); out.length = *adam("=size"); }
        rounds++; for (size_t a = 0; a < 8; a++) for (int s = 0; s < SKILLS; s++) if (out.tries[a][s]) { out.loss[a][s] /= out.tries[a][s]; out.mark[a][s] /= out.tries[a][s]; } out.seconds = std::chrono::duration<double>(std::chrono::steady_clock::now()-began).count(); return out; }
    void save(const std::string& file) const { std::ofstream f(file+".new", std::ios::binary); const double h[2] = {double(steps), double(rounds)}; f.write(reinterpret_cast<const char*>(h), 16); for (const Row* r : {&w, &m, &v}) f.write(reinterpret_cast<const char*>(r->data()), std::streamsize(r->size()*8)); f.close(); MoveFileExA((file+".new").c_str(), file.c_str(), MOVEFILE_REPLACE_EXISTING); }
    bool load(const std::string& file) { std::ifstream f(file, std::ios::binary | std::ios::ate); if (!f || size_t(f.tellg()) != 16+24*b.many) return false; f.seekg(0); double h[2]; f.read(reinterpret_cast<char*>(h), 16); steps = long(h[0]); rounds = long(h[1]); for (Row* r : {&w, &m, &v}) f.read(reinterpret_cast<char*>(r->data()), std::streamsize(r->size()*8)); return true; }
};
