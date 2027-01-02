// One whole try as a law, for a Nodus law worker (nodus/include/law_worker.h): run from its first tick to its last, judged, and walked back to its first. It keeps
// nothing between two calls: whoever orders it sends the weights, and is sent the gradient. Each thread of the worker has a player of its own, so it may run on several.
// Everything here is board.h's and school.h's, as the window runs it. board.bin, board.txt and the chips lie beside this library.
//   in   weights[W]   ask[6]: animal, goal, seed, whether `bed` is one, the most ticks (0: the whole action), the most one tick may hand back (0: no cap; less than 0: only run it, for a card that learns by descent)   bed[S]: how a fall of this animal ended
//   out  gradient[W], no longer than 10   told[TOLD]   last[S]: the state at the end   film[FRAMES][F_GATES+gates]: try_law.h says what is in a frame
#define HERD_IN_A_HOST
#include "rig.h"
#include <memory>
#include "try_law.h"
static std::string beside() { HMODULE me{}; GetModuleHandleExA(GET_MODULE_HANDLE_EX_FLAG_FROM_ADDRESS | GET_MODULE_HANDLE_EX_FLAG_UNCHANGED_REFCOUNT, reinterpret_cast<LPCSTR>(&beside), &me); char at[MAX_PATH*4]{}; GetModuleFileNameA(me, at, sizeof at); std::string s = at; return s.substr(0, s.find_last_of("\\/")+1); }
// The network cards, and an entry for each: `creature_try` is the herd's own, `creature_try_linear` the linear layer's. They share the bodies and every other chip.
#define NETWORKS(each) each(linear) each(layers) each(gru) each(attention) each(rhythm) each(evolved)
static const Board& board() { static const Board b(beside()); return b; }
struct Room { const Board& b; School school; Player player; Joints joints; explicit Room(const Board& of) : b(of), school(of, 0), player(of), joints(of) {} };
static size_t frame_of(const Board& b) { return F_GATES+b.size(GATES); }
static thread_local std::unique_ptr<Room> room; static thread_local uint32_t failed = 0;
extern "C" __declspec(dllexport) void turing_validation_error_reset() { failed = 0; }
extern "C" __declspec(dllexport) uint32_t turing_validation_error_take() { return std::exchange(failed, 0u); }
// weights, a state's numbers, a frame's numbers, animals: what the shapes above are made of
static int32_t sizes_of(const Board& (*which)(), uint64_t* out) { try { const Board& b = which(); out[0] = b.many; out[1] = b.at.back(); out[2] = frame_of(b); out[3] = b.animals.size(); return 1; } catch (const std::exception& e) { std::fprintf(stderr, "[creature try] %s\n", e.what()); return 0; } }
static void one_try(const Board& (*which)(), void** buffers) {
    const double *w = static_cast<double*>(buffers[0]), *ask = static_cast<double*>(buffers[1]), *bed = static_cast<double*>(buffers[2]); double *grad = static_cast<double*>(buffers[3]), *told = static_cast<double*>(buffers[4]), *last = static_cast<double*>(buffers[5]), *film = static_cast<double*>(buffers[6]);
    try {
        const Board& b = which(); if (!room || &room->b != &b) { room.reset(); room = std::make_unique<Room>(b); } School& s = room->school; Player& p = room->player; const size_t who = size_t(ask[0]), wide = frame_of(b); const int goal = int(ask[1]);
        if (!(ask[0] >= 0. && who < b.animals.size() && goal >= 0 && goal < SKILLS && ask[2] >= 0.)) stop("no such animal or goal");
        std::fill_n(grad, b.many, 0.); std::fill_n(told, TOLD, 0.); std::fill_n(last, b.at.back(), 0.); std::fill_n(film, FRAMES*wide, 0.);
        s.dice.seed(uint64_t(ask[2])); s.lying[who].clear(); if (ask[3] > .5) s.lying[who].push_back(Row(bed, bed+b.at.back()));
        Lesson l = s.lesson(who, Skill(goal), p); if (ask[4] >= 1. && double(l.ticks) > ask[4]) { l.begins *= ask[4]/double(l.ticks); l.ticks = size_t(ask[4]); } p.learn(w); const Told o = p.go(l); Row g(b.many, 0.); double largest = 0., length = 0.;
        bool sound = o.sound && ask[5] >= 0. && b.chips[MIND_BACK].run; if (sound) { largest = p.walk_back(l, g, ask[5]); for (double x : g) length += x*x; length = std::sqrt(length); sound = std::isfinite(largest) && std::isfinite(length); }
        if (sound) { const double c = std::min(1., 10./(length+1e-30)); for (size_t i = 0; i < b.many; i++) grad[i] = g[i]*c; }
        if (o.sound) { const size_t many = std::min(FRAMES, l.ticks+1); for (size_t f = 0; f < many; f++) { const size_t at = f*l.ticks/(many-1); const Animal& a = b.animals[who]; const Row& r = p.pool[at]; double* to = film+f*wide; to[F_ALONG] = r[b.n+2]; to[F_SHOWN] = l.shown != nullptr; room->joints.rig(a, r.data(), to+F_RIG); if (l.shown) room->joints.rig(a, example_at(b, p, l, a, at).data(), to+F_EXAMPLE); std::copy_n(&r[b.at[GATES]], b.size(GATES), to+F_GATES); }
            std::copy(p.pool.back().begin(), p.pool.back().end(), last); told[T_FRAMES] = double(many); }
        told[T_LEARNED] = sound; told[T_RAN] = o.sound; told[T_LOSS] = o.loss; told[T_MARK] = School::mark(Skill(goal), o); told[T_FAR] = o.far; told[T_UP] = o.up; told[T_HIGH] = o.high; told[T_HURT] = o.hurt; told[T_LARGEST] = std::isfinite(largest) ? largest : 0.; told[T_LENGTH] = std::isfinite(length) ? length : 0.; told[T_HELD] = p.held; told[T_TICKS] = double(l.ticks); told[T_SECONDS] = double(l.ticks)*b.animals[who].dt; told[T_IDENTITY] = l.identity;
        for (size_t i = 0; i < o.lacks.size() && T_LACKS+i < TOLD; i++) told[T_LACKS+i] = o.lacks[i];
    } catch (const std::exception& e) { std::fprintf(stderr, "[creature try] %s\n", e.what()); failed = 1; } }
#define ENTRIES(name, of) extern "C" __declspec(dllexport) int32_t name##_sizes(uint64_t* out) { return sizes_of(of, out); } extern "C" __declspec(dllexport) void name(void** buffers, int32_t*) { one_try(of, buffers); }
ENTRIES(creature_try, board)
#define CARD(net) static const Board& board_##net() { static const Board b(board(), beside(), #net); return b; } ENTRIES(creature_try_##net, board_##net)
NETWORKS(CARD)
