// The training with no window: train <file of weights> <seconds> <rate> <animals a round> <tries each> [goals, e.g. mirror,fall,lie,rise,walk]
#include "school.h"
int main(int c, char** v) {
    if (c < 6) stop("train file seconds rate few tries [goals]"); Board b; School s(b, Player::room(b, 12)); std::printf("%d at once\n", s.workers); s.load(v[1]); const double lasts = std::atof(v[2]); s.rate = std::atof(v[3]); const size_t few = size_t(std::atoi(v[4])); const int tries = std::atoi(v[5]); const std::string what = c > 6 ? v[6] : "mirror,fall,lie,rise,walk";
    const char* names[] = {"fall", "lie", "rise", "walk", "mirror"}; std::vector<Skill> turns; for (int k : {4, 0, 1, 2, 3}) if (what.find(names[k]) != std::string::npos) turns.push_back(Skill(k)); const auto began = std::chrono::steady_clock::now(); auto gone = [&] { return std::chrono::duration<double>(std::chrono::steady_clock::now()-began).count(); };
    while (gone() < lasts) { const Round r = s.mixed(turns[size_t(s.rounds)%turns.size()], few, tries); std::printf("%ld %s %.0fs |g| %.2f capped %.0f%%", s.rounds, names[r.goal], r.seconds, r.length, 100*r.held); for (auto& [k, x] : r.of) std::printf("  %s %.3f (%.3f)", b.animals[k.first].name.c_str(), x.loss, x.mark); std::printf("\n"); std::fflush(stdout); s.save(v[1]); }
}
