// train <file of weights> <seconds> <rate> <tries an animal a skill> <skills, e.g. mirror or fall,rise,walk,mirror> [animals] [longest mirror, in beats]
#include "school.h"
int main(int c, char** v) {
    if (c < 6) stop("train file seconds rate tries skills [animals] [longest]"); Board b("build/gradient/"); School s(b, 12); s.load(v[1]); const double lasts = std::atof(v[2]); s.rate = std::atof(v[3]); const int tries = std::atoi(v[4]); const std::string what = v[5], whom = c > 6 ? v[6] : "all"; if (c > 7) s.longest = std::atof(v[7]);
    std::vector<std::pair<size_t, Skill>> who; const char* names[] = {"fall", "rise", "walk", "mirror"}; for (size_t a = 0; a < b.animals.size(); a++) if (whom == "all" || whom.find(b.animals[a].name) != std::string::npos) for (int k = 0; k < SKILLS; k++) if (what.find(names[k]) != std::string::npos) for (int t = 0; t < tries; t++) who.push_back({a, Skill(k)});
    const auto began = std::chrono::steady_clock::now(); auto gone = [&] { return std::chrono::duration<double>(std::chrono::steady_clock::now()-began).count(); };
    while (gone() < lasts) { const Round r = s.round(who); std::printf("%ld %.0fs |g| %.2f", s.rounds, r.seconds, r.length); for (size_t a = 0; a < b.animals.size(); a++) for (int k = 0; k < SKILLS; k++) if (r.tries[a][k]) std::printf("  %s %s %.3f (%.3f)", b.animals[a].name.c_str(), names[k], r.loss[a][k], r.mark[a][k]); std::printf("\n"); std::fflush(stdout); s.save(v[1]); }
}
