// creature_bodies.bin, for whoever draws the tries elsewhere: every body's mesh, and the names a film's numbers stand for.
//   bodies <folder of board.bin>      whole numbers are 32 bits, a name is its length and its letters, every list its count first
//   "HCRB", 1; animals: name, [dt, tall, high, middle from the hips, length] as doubles, points of 17 floats (at, normal, ink, bones, shares), corners; goals; identities
#include "school.h"
int main(int n, char** arg) {
    const std::string folder = n > 1 && *arg[1] ? std::string(arg[1])+"/" : ""; const Board b(folder); std::ofstream f(folder+"creature_bodies.bin", std::ios::binary); auto put = [&](const auto& v) { f.write(reinterpret_cast<const char*>(&v), sizeof v); }; auto name = [&](const std::string& s) { put(uint32_t(s.size())); f.write(s.data(), std::streamsize(s.size())); };
    f.write("HCRB", 4); put(uint32_t(1)); put(uint32_t(b.animals.size()));
    for (auto& a : b.animals) { if (a.stride != 17) stop("a point is not seventeen numbers"); double lo = 1e9, hi = -1e9; for (size_t i = 0; i < a.many; i++) { lo = std::min(lo, a.points[i*17+2]); hi = std::max(hi, a.points[i*17+2]); }
        name(a.name); for (double v : {a.dt, a.tall, a.high, .5*(lo+hi)-a.hips[2], hi-lo}) put(v); put(uint32_t(a.many)); for (size_t i = 0; i < a.many*17; i++) put(float(a.points[i])); put(uint32_t(a.corners)); for (size_t i = 0; i < a.corners; i++) put(uint32_t(a.faces[i])); }
    put(uint32_t(SKILLS)); for (auto* s : SKILL) name(s); put(uint32_t(b.identities.size())); for (auto& s : b.identities) name(s); f.close(); if (!f) stop("creature_bodies.bin was not written"); std::printf("%zu bodies, %zu identities\n", b.animals.size(), b.identities.size()); }
