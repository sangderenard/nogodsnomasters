// What an order of one try (try_law.cpp) is answered with, for whoever reads the answer.
#pragma once
#include <cstddef>
constexpr size_t TOLD = 32, FRAMES = 240, ASK = 6;
// A frame of the film, ready to be drawn: how far along the body is, whether an example goes with it, its bones and the example's (rig.h), then how open each switchable layer is.
enum : size_t { F_ALONG, F_SHOWN, F_RIG, F_EXAMPLE = F_RIG+480, F_GATES = F_EXAMPLE+480 };
enum : size_t { T_LEARNED, T_RAN, T_LOSS, T_MARK, T_FAR, T_UP, T_HIGH, T_HURT, T_LARGEST, T_LENGTH, T_HELD, T_TICKS, T_SECONDS, T_IDENTITY, T_FRAMES, T_LACKS = 16 };
