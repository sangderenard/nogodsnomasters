// What they practise, and how it is learned: every try's own gradient, all the way back to its first tick, and ordinary Adam, the moment that try is done. As many
// tries run at once as there are threads; the next to start takes the next goal and the next animal. Whoever is drawn, it is the same network and the same chips.
// (`round`: the older way, a whole set of tries and then one step.)
#pragma once
#include "board.h"
enum Skill { FALL, LIE, RISE, WALK, MIRROR, SKILLS }; static const char* const SKILL[] = {"falling", "lying down", "getting up", "walking", "mirror neurons"};
//                                     self ears horizon tip pain low behind effort mirror open (a layer is only worth opening when it is needed) step-as-planned counterweight-ready counterweight-useful
static const double COUNTS[SKILLS][13] = {{.05, .1, .1, .05, 1., 0., 0., .02, 0., .02, .5, .25, .25}, {0., .1, 0., 0., .5, 0., 0., .05, 1., .02, 0., 0., 0.}, {.3, .1, .5, 1., .1, 1., 0., .02, 0., .02, .5, .25, .25}, {.2, .1, .2, 1., .3, .5, .5, .02, 0., .02, .5, .25, .25}, {0., .02, .05, .1, .1, 0., 0., 0., 1., .02, .1, .05, .05}};
struct Sum { double loss = 0., mark = 0.; int tries = 0; };
struct Round { Skill goal = MIRROR; std::map<std::pair<size_t, int>, Sum> of; double length = 0., seconds = 0., held = 0.; };      // by animal and goal
struct Tried { size_t who; Skill goal; Told told; double held, seconds; bool learned; };
// What one thread is at, for the window: `did` of `todo`, a tick walked back counted as two and a half run forward.
struct Desk { std::atomic<int> who{-1}, goal{0}; std::atomic<bool> back{false}; std::atomic<long> did{0}, todo{1}; };
struct School {
    std::mutex turn; std::vector<Desk> desks; size_t dealt = 0; std::vector<size_t> deck; double last_length = 0.;
    const Board& b; Row w, m, v; long steps = 0, rounds = 0; double rate = 3e-4, clip = 1.; int workers; std::vector<Player> players; Seat adam; std::mt19937_64 dice{std::random_device{}()}; std::vector<std::vector<Row>> lying; std::atomic<bool> halt{false}; std::atomic<int> ahead{0}, back{0}, asked{0}; std::atomic<long> did{0}, todo{1};      // `did` of `todo`: the round's work, a tick walked back costing two and a half times one run
    std::function<void(size_t, Skill, const Lesson&, const Player&, const Told&)> watch;                      // shown every try as soon as it has been run
    std::function<void(size_t, Skill, const Lesson&, const Player&, size_t)> live;                          // and every moment of it while it runs
    School(const Board& board, int threads) : b(board), w(board.first), m(board.many, 0.), v(board.many, 0.), workers(threads), adam(board.adam), lying(board.animals.size()) { desks = std::vector<Desk>(size_t(threads)); players.reserve(size_t(threads)); for (int k = 0; k < threads; k++) { players.emplace_back(b); players.back().halt = &halt; players.back().did = &did; } }
    double any(double lo, double hi) { return std::uniform_real_distribution<double>(lo, hi)(dice); } size_t one(size_t of) { return std::uniform_int_distribution<size_t>(0, of-1)(dice); }
    static size_t beats(const Animal& a, double k) { return size_t(k*std::sqrt(a.tall)/a.dt); }               // a length of time in the body's own measure
    // what a try of its own begins from and is told: never a slow or a backward walk or one with its hands full, for it is paid to get ahead
    const Motion* example(const Animal& a, int goal) { std::vector<const Motion*> all; for (auto& e : a.motions) if (e.goal == goal && !e.name.starts_with("walk-")) all.push_back(&e); return all.empty() ? nullptr : all[one(all.size())]; }
    // A try is as long as the whole of what it is for: an example is followed from its first moment to its last (a walk, once round), and lying down, getting up
    // and rolling out of a fall are given the time their own example takes.
    Lesson lesson(size_t who, Skill s) { return lesson(who, s, players[0]); }
    Lesson lesson(size_t who, Skill s, Player& p) {
        const Animal& a = b.animals[who]; p.be(a); Lesson l; l.counts.assign(COUNTS[s], COUNTS[s]+b.wants.size()); l.goal[s] = 1.; const double root = std::sqrt(a.tall), way = any(0, 6.2831853);
        if (s == MIRROR) { l.shown = &a.motions[one(a.motions.size())]; l.goal[l.shown->goal] = 1.; l.ticks = size_t(l.shown->seconds/a.dt); l.phase = l.shown->once ? 0. : any(0, 1); l.from = p.shown(*l.shown, l.phase); for (size_t i = b.at[V]; i < b.at[TORQUE]; i++) l.from[i] += .03*any(-1, 1)*root; }
        if (s == FALL) { const double k = any(1.6, 2.6)*root; l.pushes = {{4, k*std::sin(way), k*std::cos(way)}}; l.ticks = beats(a, 1.6);
            for (auto& e : a.motions) if (b.identities[size_t(e.identity)].starts_with("land")) { l.from = p.shown(e, 0.); l.from[b.at[V]] = .1*k*std::sin(way); l.from[b.at[V]+2] = .25*k*std::cos(way); l.pushes.clear(); } }      // a frog falls by being dropped
        if (s == LIE) { l.shown = example(a, LIE); l.held = true; l.phase = 1.; const double from = any(0, 1) < .5 ? any(0., .7) : 0.; if (from > 0.) l.from = p.shown(*l.shown, from); l.ticks = size_t((1.-from)*l.shown->seconds/a.dt)+beats(a, .5); l.begins = .4*double(l.ticks); }              // no clock to keep to: it is to end up lying as its example does, softly
        if (s == RISE) { auto& beds = lying[who]; const Motion& up = *example(a, RISE); const bool own = beds.empty() || any(0, 1) < .4; const double from = own ? any(0., .5) : 0.; l.from = own ? p.shown(up, from) : beds[one(beds.size())]; l.ticks = size_t((1.-from)*up.seconds/a.dt)+beats(a, .5); l.begins = .3*double(l.ticks); }
        if (s == WALK) { const double k = any(0, .25)*root; l.pushes = {{4, k*std::sin(way), k*std::cos(way)}}; l.ticks = beats(a, 2.); if (any(0, 1) < .5) l.from = p.shown(*example(a, WALK), any(0, 1)); }
        if (!l.identity) { const Motion* e = l.shown ? l.shown : example(a, s); if (s == FALL && e) for (auto& m : a.motions) if (m.goal == FALL && (m.name == "fall-ahead") == (std::cos(way) > 0.)) e = &m;      // thrown ahead, roll ahead
            if (e) { l.identity = e->identity; if (s == FALL) l.ticks = std::max(l.ticks, size_t(e->seconds/a.dt)); } }
        // in some tries a mirror stands before it, and it sees itself move
        if (any(0, 1) < .3) { const Row s = l.from.empty() ? p.stand() : l.from; const double turn = any(-.3, .3); l.glass[0] = 1.; l.glass[1] = s[b.at[HIPS]]+any(-.3, .3)*a.tall; l.glass[2] = s[b.at[HIPS]+2]+any(1.2, 2.2)*a.tall; l.glass[3] = std::sin(turn); l.glass[4] = -std::cos(turn); }
        return l; }
    static double mark(Skill s, const Told& o) { return s == FALL ? o.hurt : s == RISE || s == LIE ? o.high : s == WALK ? o.far : o.lacks[8]; }
    void each(size_t jobs, const std::function<void(size_t, int)>& f) { std::atomic<size_t> next{0}; std::vector<std::thread> t; for (int k = 0; k < workers; k++) t.emplace_back([&, k] { SetThreadPriority(GetCurrentThread(), THREAD_PRIORITY_LOWEST); for (size_t j; !halt && (j = next++) < jobs;) f(j, k); }); for (auto& x : t) x.join(); }
    // `few` animals, no two alike, `tries` each
    Round mixed(Skill s, size_t few, int tries) { std::vector<size_t> all(b.animals.size()); for (size_t i = 0; i < all.size(); i++) all[i] = i; std::shuffle(all.begin(), all.end(), dice); all.resize(std::min(few, all.size())); std::vector<std::pair<size_t, Skill>> who; for (int t = 0; t < tries; t++) for (size_t a : all) who.push_back({a, s}); return round(who); }
    Round round(const std::vector<std::pair<size_t, Skill>>& who) {
        ahead = back = 0; asked = int(who.size()); const auto began = std::chrono::steady_clock::now(); std::vector<Lesson> ls; for (auto& [a, s] : who) ls.push_back(lesson(a, s)); { long all = 0; for (auto& l : ls) all += 7*long(l.ticks); did = 0; todo = std::max(all, 1L); } std::vector<Told> told(who.size()); std::vector<Row> gs(who.size()), ends(who.size()); std::vector<double> held(who.size(), 0.);
        each(who.size(), [&](size_t j, int k) { Player& p = players[size_t(k)]; p.be(b.animals[who[j].first]); p.learn(w.data()); told[j] = p.go(ls[j]); ahead++; if (!told[j].sound) { back++; return; } if (watch) watch(who[j].first, who[j].second, ls[j], p, told[j]); ends[j] = p.pool.back(); Row g(b.many, 0.); if (std::isfinite(told[j].largest = p.walk_back(ls[j], g, 30.))) gs[j] = std::move(g); held[j] = p.held; back++; });
        Round out; out.goal = who[0].second; if (halt) return out; for (double h : held) out.held += h/double(held.size()); Row g(b.many, 0.); int heard = 0;
        for (size_t j = 0; j < who.size(); j++) { const auto [a, s] = who[j]; if (!told[j].sound) continue; Sum& x = out.of[{a, int(s)}]; x.loss += told[j].loss; x.mark += mark(s, told[j]); x.tries++;
            keep(a, s, told[j], ends[j], players[0]);
            if (gs[j].empty()) continue; double len = 0.; for (double y : gs[j]) len += y*y; len = std::sqrt(len); if (!std::isfinite(len)) continue; const double c = std::min(1., 10./(len+1e-30)); for (size_t i = 0; i < b.many; i++) g[i] += c*gs[j][i]; heard++; }      // no one try shouts the others down
        if (heard) { for (double& x : g) x /= heard; step(g); out.length = last_length; }
        rounds++; for (auto& [k, x] : out.of) { x.loss /= x.tries; x.mark /= x.tries; } out.seconds = std::chrono::duration<double>(std::chrono::steady_clock::now()-began).count(); return out; }
    void keep(size_t a, Skill s, const Told& o, const Row& end, Player& p) { if (s != FALL || o.high >= .6) return; Row e = end; p.be(b.animals[a]); p.begin(e); auto& beds = lying[a]; if (beds.size() < 24) beds.push_back(e); else beds[one(24)] = e; }      // how falls end is where getting up begins
    void step(const Row& g) { steps++; std::copy(w.begin(), w.end(), adam("w")); std::copy(g.begin(), g.end(), adam("g")); std::copy(m.begin(), m.end(), adam("m")); std::copy(v.begin(), v.end(), adam("v")); *adam("rate") = rate; *adam("most") = clip; *adam("one") = std::pow(.9, steps); *adam("two") = std::pow(.999, steps); adam.run();
        std::copy_n(adam("=w_after"), b.many, w.begin()); std::copy_n(adam("=m_after"), b.many, m.begin()); std::copy_n(adam("=v_after"), b.many, v.begin()); last_length = *adam("=size"); }
    // Learning without end: every thread takes the weights as they are, runs a try, walks it back and steps the weights as they are by then. `done` is told of each
    // try, with the school to itself. Until `halt`; while `rest`, no new try is begun.
    void stream(const std::vector<Skill>& turns, const std::atomic<bool>& rest, const std::function<void(const Tried&)>& done) {
        std::vector<std::thread> t; for (int k = 0; k < workers; k++) t.emplace_back([&, k] { SetThreadPriority(GetCurrentThread(), THREAD_PRIORITY_LOWEST); Player& p = players[size_t(k)]; Desk& d = desks[size_t(k)]; p.did = &d.did;
            while (!halt) { if (rest) { d.who = -1; std::this_thread::sleep_for(std::chrono::milliseconds(50)); continue; }
                size_t who; Skill s; Lesson l; { std::lock_guard g(turn); s = turns[dealt++ % turns.size()]; if (deck.empty()) { for (size_t i = 0; i < b.animals.size(); i++) deck.push_back(i); std::shuffle(deck.begin(), deck.end(), dice); } who = deck.back(); deck.pop_back(); l = lesson(who, s, p); p.learn(w.data()); }
                d.did = 0; d.todo = std::max(1L, 7*long(l.ticks)); d.goal = int(s); d.back = false; d.who = int(who); const auto began = std::chrono::steady_clock::now();
                if (live) p.seen = [&](size_t at) { live(who, s, l, p, at); }; Tried x{who, s, p.go(l), 0., 0., false}; p.seen = nullptr; if (halt) return; if (watch) watch(who, s, l, p, x.told); Row g; if (x.told.sound) { d.back = true; g.assign(b.many, 0.); x.told.largest = p.walk_back(l, g, 30.); if (halt) return; x.held = p.held; }
                double len = 0.; for (double y : g) len += y*y; len = std::sqrt(len); x.learned = x.told.sound && std::isfinite(x.told.largest) && std::isfinite(len); x.seconds = std::chrono::duration<double>(std::chrono::steady_clock::now()-began).count();
                std::lock_guard one_at_a_time(turn); rounds++; if (x.told.sound) keep(who, s, x.told, p.pool.back(), p); if (x.learned) { const double c = std::min(1., 10./(len+1e-30)); for (double& y : g) y *= c; step(g); } done(x); } });
        for (auto& x : t) x.join(); }
    void save(const std::string& file) const { std::ofstream f(file+".new", std::ios::binary); const double h[2] = {double(steps), double(rounds)}; f.write(reinterpret_cast<const char*>(h), 16); for (const Row* r : {&w, &m, &v}) f.write(reinterpret_cast<const char*>(r->data()), std::streamsize(r->size()*8)); f.close(); MoveFileExA((file+".new").c_str(), file.c_str(), MOVEFILE_REPLACE_EXISTING); }
    bool load(const std::string& file) { std::ifstream f(file, std::ios::binary | std::ios::ate); if (!f || size_t(f.tellg()) != 16+24*b.many) return false; f.seekg(0); double h[2]; f.read(reinterpret_cast<char*>(h), 16); steps = long(h[0]); rounds = long(h[1]); for (Row* r : {&w, &m, &v}) f.read(reinterpret_cast<char*>(r->data()), std::streamsize(r->size()*8)); return true; }
};
