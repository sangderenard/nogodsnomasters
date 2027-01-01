// From a try's state to what is drawn of it: the pose chip's frames, laid out as the body shader takes them.
#pragma once
#include "school.h"
constexpr size_t BONES = 40, RIG = 12*BONES;
struct Pose { std::vector<float> rig = std::vector<float>(480, 0.f); double along = 0.; };
// Bone by bone, from the joints: the pose chip, for whichever animal. A state begins with its joints, its hips and its turn.
struct Joints { const Board& b; Seat seat; const Animal* on = nullptr; explicit Joints(const Board& b_) : b(b_), seat(b.chips[POSE]) {}
    template<class T> void rig(const Animal& a, const double* s, T* to) { if (on != &a) { seat.wear(a.own[POSE], b.numbers); on = &a; } std::copy_n(s, b.n, seat("q")); std::copy_n(s+b.n, 3, seat("hips")); std::copy_n(s+b.n+3, 9, seat("turn")); seat.run(); const double *fs = seat("=frame"), *ps = seat("=pivot");
        for (size_t i = 0; i < a.bones && i < BONES; i++) { const size_t k = size_t(a.last[i]); const double *f = fs+9*k, *at = ps+3*k, *d = a.local+3*i; for (size_t r = 0; r < 3; r++) { T* o = to+12*i+4*r; for (size_t c = 0; c < 3; c++) o[c] = T(f[3*r+c]); o[3] = T(at[r]+f[3*r]*d[0]+f[3*r+1]*d[1]+f[3*r+2]*d[2]); } } }
    void pose(const Animal& a, const Row& s, Pose& p) { rig(a, s.data(), p.rig.data()); p.along = s[b.n+2]; } };
// Where the example a lesson copies is at a tick of it, set off so that the two begin side by side.
inline Row example_at(const Board& b, const Player& p, const Lesson& l, const Animal& a, size_t tick) {
    auto at = [&](size_t t) { const double on = l.held ? 0. : double(t)*a.dt/l.shown->seconds; Row e = p.shown(*l.shown, l.phase+on); if (!l.shown->once) e[b.n+2] += on*l.shown->goes[2]; return e; };
    Row e = at(tick); if (!l.held) e[b.n+2] += p.pool[0][b.n+2]-at(0)[b.n+2]; return e; }
