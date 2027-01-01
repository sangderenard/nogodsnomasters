// the trainer with no window: train NUDGE STEP HANDS SECONDS [taught|limp|steer] [FILE]. `limp` starts the
// falling part from nothing instead of as taught, `steer` has steer.py steer the solver instead
#include "trainer.h"
extern "C" void turing_validation_error(long long) { std::abort(); }
int main(int n, char** v) { Zoo z("./"); Trainer::Setting s; s.hurry = true; s.nudge = std::atof(v[1]); s.step = std::atof(v[2]); s.hands = std::atoi(v[3]); const double secs = std::atof(v[4]); const bool limp = n > 5 && !std::strcmp(v[5], "limp"); s.steers = n > 5 && !std::strcmp(v[5], "steer"); if (n > 6) s.file = v[6];
    if (limp) for (auto& p : z.params) if (p.name == "P" || p.name == "Q") for (size_t i = 0; i < p.size; i++) if ((i % size_t(z.skills*z.wide))/size_t(z.wide) == 1) z.first[p.at+i] = 0.;
    Trainer t(z, s); auto at = std::chrono::steady_clock::now(); auto gone = [&] { return std::chrono::duration<double>(std::chrono::steady_clock::now()-at).count(); }; t.ready_up(); std::printf("limp falls took %.0f s:", gone()); for (size_t a = 0; a < 4; a++) std::printf(" %s %zu throws, pain %.2f", z.animals[a].name.c_str(), t.falls[a].size(), t.limp[a]); std::puts(""); at = std::chrono::steady_clock::now();
    while (gone() < secs) { t.step(); auto& x = t.told.back(); std::printf("%3d %4.0f s worth %+.2f |", t.steps, gone(), x.worth); for (size_t a = 0; a < 4; a++) std::printf(" %s %s %.2f (up %.2f)", z.animals[a].name.c_str(), x.stage[a] == 0 ? "fall" : x.stage[a] == 1 ? "RISE" : "WALK", x.mark[a], x.up[a]); std::puts(""); std::fflush(stdout); } }
