// The chained gradient of a whole try held against how the whole try really changes: check <animal> <ticks>. And examples: check <animal> follow: how far each
// motion's own forces carry the body along it, with no network.
#include "board.h"
int main(int c, char** v) {
    Board b; const Animal* a = nullptr; for (auto& x : b.animals) if (x.name == v[1]) a = &x; if (!a) stop("no such animal"); Player p(b); p.be(b.animals[a == &b.animals[0]]); p.be(*a); Lesson l; l.ticks = size_t(std::atoi(v[2])); l.goal[0] = 1; l.identity = 1; l.counts = {1, 1, 1, 1, .5, 1, .2, .1, 0, .1, 1, 1, 1}; l.glass[0] = 1.; l.glass[2] = a->hips[2]+1.5*a->tall; l.glass[4] = -1.;
    std::mt19937_64 r(5); std::normal_distribution<double> n; Row w = b.first; for (double& x : w) x += .02*n(r); l.pushes = {{1, .5*std::sqrt(a->tall), .3*std::sqrt(a->tall)}}; p.learn(w.data());
    auto now = [] { return std::chrono::duration<double>(std::chrono::steady_clock::now().time_since_epoch()).count(); }; double t = now(); Told o = p.go(l); const double ta = now()-t; Row g(b.many, 0.); t = now(); const double big = p.walk_back(l, g); const double tb = now()-t; double len = 0; for (double x : g) len += x*x;
    std::printf("%s %zu ticks (%.2f s of its time): loss %.6f up %.2f, forward %.2f s, back %.2f s, gradient's length %.3e, largest carried %.2e\n", v[1], l.ticks, double(l.ticks)*a->dt, o.loss, o.up, ta, tb, std::sqrt(len), big);
    Row d(b.many); double mine = 0; std::mt19937_64 q(9); for (size_t i = 0; i < b.many; i++) { d[i] = n(q); mine += d[i]*g[i]; } std::printf("   along a random way: chained %+.8e, the try itself", mine);      // the same way at every step: where they settle is the slope
    for (double h : {1e-6, 1e-7, 1e-8, 1e-9, 1e-10}) { auto at = [&](double s) { Row x = w; for (size_t i = 0; i < b.many; i++) x[i] += s*h*d[i]; p.learn(x.data()); return p.go(l).loss; }; std::printf("  %.0e %+.8e", h, (at(1)-at(-1))/(2*h)); } std::printf("\n");
}
