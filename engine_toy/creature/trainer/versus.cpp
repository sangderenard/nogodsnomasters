// Who falls best: every brain thrown the same ways, run in build/. `versus [brain file ...]`; a file is one train or trainer_shell kept, of
// either sort. Pain is beside a body that just drops. The first number is over the 16 throws of the falling lesson, the second over 8 that no
// lesson throws (between its sides, between its speeds), both only where the limp body goes down. Then getting up, and walking.
#include "trainer.h"
extern "C" void turing_validation_error(long long code) { std::fprintf(stderr, "the compiled step stopped itself: %lld\n", code); std::abort(); }
struct Who { std::string name; bool steers; Row brain; };
int main(int n, char** v) {
    Zoo z("./"); std::vector<Who> who{{"solver as written", true, z.start(true)}, {"network as taught", false, z.start(false)}};
    for (int i = 1; i < n; i++) { std::ifstream f(v[i], std::ios::binary); uint64_t head[3]{}; f.read(reinterpret_cast<char*>(head), 24); Who w{v[i], head[0] == z.start(true).size(), {}};
        if (!f || head[0] != z.start(w.steers).size()) { std::fprintf(stderr, "%s is not a brain of these animals\n", v[i]); return 1; }
        w.brain.resize(head[0]); f.read(reinterpret_cast<char*>(w.brain.data()), std::streamsize(head[0]*8)); if (!f) { std::fprintf(stderr, "%s is cut short\n", v[i]); return 1; } w.name += " ("+std::to_string(head[1])+" rounds)"; who.push_back(std::move(w)); }
    // the falling lesson's throws and the new ones; then, for the other goals, getting up from where the limp body lay after each of the
    // lesson's, and a walk shoved at ten speeds over the lesson's range
    constexpr int NEW = 8, FALLING = FALLS+NEW, WALKS = 10, ALL = FALLING+FALLS+WALKS; auto thrown = [](int k) { return k < FALLS ? fall(k) : Trouble{2.1, (k-FALLS+.5)*3.14159265358979/4.}; };
    Row limp = z.first; for (auto& p : z.params) if (p.name == "P" || p.name == "Q") std::fill_n(&limp[p.at], p.size, 0.);
    const size_t a_ = z.animals.size(), w_ = who.size()+1; std::vector<double> got(w_*a_*ALL); std::vector<char> down(a_*FALLING); std::vector<Row> lies(a_*FALLING);
    auto go = [&](size_t from, size_t to) { std::atomic<size_t> next{from}; std::vector<std::thread> pool; for (int h = 0; h < 14; h++) pool.emplace_back([&] { SetThreadPriority(GetCurrentThread(), THREAD_PRIORITY_BELOW_NORMAL); for (size_t i; (i = next++) < to;) {
        const int k = int(i % ALL); const size_t a = i/ALL % a_, w = i/ALL/a_; if (!w && k >= FALLING) continue; const Stage s = k < FALLING ? FALL : k < FALLING+FALLS ? RISE : WALK; Body b(z, z.animals[a]); b.steps = true; b.drives = HEAD[s]; b.steers = w && who[w-1].steers; const double* brain = w ? who[w-1].brain.data() : limp.data();
        const Ran r = s == FALL ? attempt(b, brain, thrown(k)) : s == RISE ? attempt(b, brain, fall(k-FALLING), &lies[a*FALLING+size_t(k-FALLING)]) : attempt(b, brain, {SHOVE[0]+(SHOVE[1]-SHOVE[0])*double(k-FALLING-FALLS)/(WALKS-1), 0.});
        got[i] = s == FALL ? r.lack[PAIN] : s == RISE ? r.risen : r.gained; if (!w) { down[a*FALLING+size_t(k)] = b.being[4] < .5 && b.sound(); lies[a*FALLING+size_t(k)] = b.pose(); } } }); for (auto& p : pool) p.join(); };
    go(0, a_*ALL); go(a_*ALL, got.size());                                               // the limp ones first: the rest start where they ended
    const char* what[] = {"pain of a fall, limp = 1", "height and uprightness got back", "walk, body heights"};
    for (int g = 0; g < STAGES; g++) { std::printf("%-34s", what[g]); for (auto& a : z.animals) std::printf("%-16s", a.name.c_str()); std::printf("\n");
        for (size_t w = 1; w < w_; w++) { std::printf("  %-32s", who[w-1].name.c_str());
            for (size_t a = 0; a < a_; a++) { const double* x = &got[(w*a_+a)*ALL]; if (g != FALL) { double m = 0.; const int from = g == RISE ? FALLING : FALLING+FALLS, many = g == RISE ? FALLS : WALKS; for (int k = 0; k < many; k++) m += x[from+k]/many; std::printf("%-16.2f", m); continue; }
                for (int part = 0; part < 2; part++) { double sum = 0.; int count = 0; for (int k = part ? FALLS : 0; k < (part ? FALLING : FALLS); k++) if (down[a*FALLING+size_t(k)]) { sum += std::min(x[k]/std::max(got[a*ALL+size_t(k)], 1e-3), 20.); count++; }
                    std::printf(part ? "%-9.2f" : "%.2f / ", count ? sum/count : 0.); } } std::printf("\n"); } }
}
