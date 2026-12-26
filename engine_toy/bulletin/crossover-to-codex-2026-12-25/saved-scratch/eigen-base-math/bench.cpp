// Every operation on a named engine: engine (0 built-in, 1 Eigen) -> CSV of the best call time.
#include "common/tensors/abstraction/tensor_abi.h"
#include "canonical_ops.h"
#include <algorithm>
#include <atomic>
#include <chrono>
#include <cstdio>
#include <cstdlib>
#include <random>
#include <string>
#include <thread>
#include <vector>
using Clock = std::chrono::steady_clock; using Shape = std::vector<uint64_t>;
static double ns(Clock::time_point a, Clock::time_point b) { return std::chrono::duration<double, std::nano>(b - a).count(); }
template <class F> double best(F&& f, int batches) { size_t reps = 1; for (;;) { auto t = Clock::now(); for (size_t i = 0; i < reps; ++i) f(); if (ns(t, Clock::now()) > 1e5) break; reps *= 2; } double b = 1e30; for (int k = 0; k < batches; ++k) { auto t = Clock::now(); for (size_t i = 0; i < reps; ++i) f(); b = std::min(b, ns(t, Clock::now()) / reps); } return b; }
static uint64_t make(int dt, Shape s, int seed, double lo) { size_t n = 1; for (auto d : s) n *= d; std::mt19937 r(seed); auto t = nodus_tensor_create(dt, (uint32_t)s.size(), s.data()); void* p; uint64_t b; nodus_tensor_map(t, &p, &b); for (size_t i = 0; i < n; ++i) { double x = lo + 0.9 * (r() / 4294967296.0); if (dt == NODUS_DTYPE_F32) ((float*)p)[i] = (float)x; else ((double*)p)[i] = x; } nodus_tensor_unmap(t); return t; }
int main(int c, char** v) { const int e = std::atoi(v[1]);
  const std::vector<Shape> sizes{{1, 1}, {3, 257}, {257, 3}, {128, 512}, {1024, 1024}};
  for (int dt : {(int)NODUS_DTYPE_F32, (int)NODUS_DTYPE_F64}) for (auto& op : nodus::ops::kOps) { if (op.ct_value < 0 || op.arity < 1 || op.arity > 2) continue; const double lo = op.name == "acosh" ? 1.05 : 0.05; std::string line = std::string(dt == NODUS_DTYPE_F32 ? "f32," : "f64,") + std::string(op.name); bool ok = true;
    for (auto& s : sizes) { uint64_t a = make(dt, s, 1, lo), b = make(dt, s, 2, lo), o = make(dt, s, 3, lo); auto f = [&] { return op.arity == 1 ? nodus_tensor_unary_on(e, op.canonical_id, a, o) : nodus_tensor_binary_on(e, op.canonical_id, a, b, o); }; ok = f() == NODUS_OK; char t[40]; std::snprintf(t, 40, ",%.0f", ok ? best(f, s[0] > 500 ? 5 : 25) : 0.); line += t; for (auto h : {a, b, o}) nodus_tensor_destroy(h); if (!ok) break; }
    if (ok) std::puts(line.c_str()); }
  for (auto s : std::vector<Shape>{{1, 1, 1}, {4, 4, 4}, {3, 3, 257}, {16, 16, 16}, {64, 64, 64}, {3, 512, 257}, {200, 150, 90}, {256, 256, 256}, {512, 512, 512}, {1024, 1024, 1024}}) for (int dt : {(int)NODUS_DTYPE_F32, (int)NODUS_DTYPE_F64}) { auto a = make(dt, {s[0], s[1]}, 1, 0), b = make(dt, {s[1], s[2]}, 2, 0), o = make(dt, {s[0], s[2]}, 3, 0); double t = best([&] { nodus_tensor_matmul_on(e, a, b, o); }, s[0] > 300 ? 3 : 15); std::printf("%s,matmul %llux%llux%llu,%.0f\n", dt == NODUS_DTYPE_F32 ? "f32" : "f64", s[0], s[1], s[2], t); for (auto h : {a, b, o}) nodus_tensor_destroy(h); }
  for (int th : {1, 4, 12, 23}) for (int what : {0, 1, 2}) { std::atomic<int> ready{0}; std::atomic<bool> go{false}, stop{false}; std::vector<double> each(th); std::vector<std::thread> ts; // whole rows: describe, create, compute, destroy; or the call alone
    for (int t = 0; t < th; ++t) ts.emplace_back([&, t] { const int F = NODUS_DTYPE_F32; auto a = make(F, {3, what == 2 ? 512u : 257u}, t, 0), b = make(F, {what == 2 ? 512u : 3u, 257}, t + 40, 0), o = make(F, {3, 257}, 0, 0); ++ready; while (!go) std::this_thread::yield(); auto t0 = Clock::now(); size_t n = 0; while (!stop) { for (int i = 0; i < 32; ++i) { if (what == 0) nodus_tensor_binary_on(e, 0, a, b, o); else if (what == 1) { NodusTensorDesc d; nodus_tensor_describe(a, &d); auto h = nodus_tensor_create(d.dtype, d.rank, d.shape); nodus_tensor_binary_on(e, 0, a, b, h); nodus_tensor_destroy(h); } else nodus_tensor_matmul_on(e, a, b, o); } n += 32; } each[t] = ns(t0, Clock::now()) / n; });
    while (ready < th) std::this_thread::yield(); go = true; std::this_thread::sleep_for(std::chrono::milliseconds(120)); stop = true; for (auto& t : ts) t.join(); double s = 0; for (double x : each) s += x; std::printf("threads,%s %d,%.0f\n", what == 0 ? "add call" : what == 1 ? "add row" : "matmul 3x512x257", th, s / th); } }
