// What has to hold before any training means something, run in build/: the same try as export.py's in Python, for compare.py to hold
// against it; no body thrown in the falling lesson may end below the floor; and how fast the tries go.
#include "trainer.h"
extern "C" void turing_validation_error(long long code) { std::fprintf(stderr, "the compiled step stopped itself: %lld\n", code); std::abort(); }
int main() {
    Zoo z("./"); const size_t n = z.animals.size(); std::FILE* f = std::fopen("native.csv", "w");
    for (auto& a : z.animals) for (bool solver : {false, true}) { Body b(z, a); b.steers = solver; b.stand(); b.learn(z.start(solver).data());        // a steering layer that has learned nothing is the solver
        for (int i = 0; i < 768; i++) { if (i == 48) { b.unhurt(); b.shove(0., .2*std::sqrt(a.tall)); } b.tick(); double w = 0; const char* said = solver ? "effort" : "sway"; for (size_t k = 0; k < b.size(said); k++) w += std::fabs(b.span(said)[k]);
            std::fprintf(f, "\"%s%s\",%.17g,%.17g,%.17g,%.17g,%.17g\n", a.name.c_str(), solver ? ", solver" : "", b.being[4], b.sense[16], b.sense[18], b.pain(), w); } }
    std::fclose(f);
    std::vector<double> low(n*FALLS), ached(n*FALLS); std::vector<Drop> limp(n*FALLS); std::atomic<size_t> next{0}; std::vector<std::thread> pool; const auto t = std::chrono::steady_clock::now();
    for (int h = 0; h < 12; h++) pool.emplace_back([&] { for (size_t i; (i = next++) < low.size();) { Body b(z, z.animals[i/FALLS]); b.steps = true; b.drives = HEAD[FALL]; limp[i] = dropped(b, z.first, int(i % FALLS)); ached[i] = attempt(b, z.first.data(), fall(int(i % FALLS))).lack[PAIN];
        const double* c = b.span("coms"); low[i] = 1e9; for (size_t k = 0; k < b.size("mass"); k++) low[i] = std::min(low[i], c[3*k+1]/b.a.tall); } });
    for (auto& p : pool) p.join(); const double s = std::chrono::duration<double>(std::chrono::steady_clock::now()-t).count(); int through = 0;
    for (size_t a = 0; a < n; a++) { double deep = 1e9, l = 0., m = 0.; int down = 0; for (size_t k = a*FALLS; k < (a+1)*FALLS; k++) { deep = std::min(deep, low[k]); through += low[k] < -.2; if (limp[k].down) { down++; l += limp[k].pain; m += ached[k]; } }
        std::printf("%-6s %2d of %d throws put a limp body down; as taught those hurt %.2f as much; lowest part at the end %.2f of its height\n", z.animals[a].name.c_str(), down, FALLS, m/l, deep); }
    std::printf("%d ended below the floor; %.1f tries a second\n", through, 2.*double(low.size())/s); return through != 0;
}
