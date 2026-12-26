// Writes every result of the plain calls as raw bytes with a header line per case, for diff.py.
#include "common/tensors/abstraction/tensor_abi.h"
#include "canonical_ops.h"
#include <cmath>
#include <cstdio>
#include <random>
#include <string>
#include <vector>
template <class S> uint64_t make(int dt, std::vector<uint64_t> s, int seed) { size_t n = 1; for (auto d : s) n *= d; std::vector<S> v(n); std::mt19937 r(seed); for (size_t i = 0; i < n; ++i) { double x = std::ldexp(double(int(r() % 2001) - 1000), int(r() % 24) - 15); v[i] = std::is_integral_v<S> ? S(int(r() % 200) - 100) : S(x); } if (!std::is_integral_v<S> && n > 9) { v[3] = S(INFINITY); v[5] = S(NAN); v[7] = S(-0.); v[8] = S(0); v[9] = S(2.5); } auto t = nodus_tensor_create(dt, uint32_t(s.size()), s.data()); nodus_tensor_write(t, 0, v.data(), n * sizeof(S)); return t; }
template <class S> void all(FILE* f, int dt, const char* name) { std::vector<std::vector<uint64_t>> A = {{3, 257}, {17, 9}, {2, 3, 31}, {3, 257}, {64, 1024}}, B = {{3, 257}, {17, 1}, {1, 3, 31}, {1, 1}, {64, 1024}};
  for (int side : {0, 1}) { std::vector<S> all; for (size_t k = 0; k < A.size(); ++k) { auto& d = side ? B[k] : A[k]; auto t = make<S>(dt, d, int(k) + (side ? 50 : 1)); size_t n = 1; for (auto q : d) n *= q; std::vector<S> v(n); nodus_tensor_read(t, 0, v.data(), n * sizeof(S)); all.insert(all.end(), v.begin(), v.end()); nodus_tensor_destroy(t); } std::fprintf(f, "%s in%d 0 %zu\n", name, side, all.size() * sizeof(S)); std::fwrite(all.data(), 1, all.size() * sizeof(S), f); }
  for (auto& op : nodus::ops::kOps) { if (op.ct_value < 0 || op.arity < 1 || op.arity > 2) continue; std::vector<S> all; int bad = 0;
    for (size_t k = 0; k < A.size(); ++k) { auto a = make<S>(dt, A[k], int(k) + 1), b = make<S>(dt, B[k], int(k) + 50), o = make<S>(dt, A[k], 99); size_t n = 1; for (auto d : A[k]) n *= d; std::vector<S> v(n);
      auto keep = [&](int rc) { bad += rc != NODUS_OK; nodus_tensor_read(o, 0, v.data(), n * sizeof(S)); all.insert(all.end(), v.begin(), v.end()); };
      keep(op.arity == 1 ? nodus_tensor_unary(op.canonical_id, a, o) : nodus_tensor_binary(op.canonical_id, a, b, o)); if (op.arity == 2) for (int l = 0; l < 2; ++l) keep(nodus_tensor_scalar(op.canonical_id, a, 3., l, o));
      for (auto h : {a, b, o}) nodus_tensor_destroy(h); }
    std::fprintf(f, "%s %s %d %zu\n", name, std::string(op.name).c_str(), bad, all.size() * sizeof(S)); std::fwrite(all.data(), 1, all.size() * sizeof(S), f); }
  if constexpr (std::is_floating_point_v<S>) { std::vector<S> all; for (auto s : std::vector<std::vector<uint64_t>>{{1, 1, 1}, {3, 512, 257}, {64, 64, 64}, {200, 150, 90}}) { auto g = [&](uint64_t x, uint64_t y, int seed) { uint64_t d[2] = {x, y}; std::vector<S> v(x * y); std::mt19937 r(seed); for (auto& q : v) q = S(double(r()) / 4e9 - .5); auto t = nodus_tensor_create(dt, 2, d); nodus_tensor_write(t, 0, v.data(), v.size() * sizeof(S)); return t; }; auto a = g(s[0], s[1], 1), b = g(s[1], s[2], 2), o = g(s[0], s[2], 3); nodus_tensor_matmul(a, b, o); std::vector<S> v(s[0] * s[2]); nodus_tensor_read(o, 0, v.data(), v.size() * sizeof(S)); all.insert(all.end(), v.begin(), v.end()); } std::fprintf(f, "%s matmul 0 %zu\n", name, all.size() * sizeof(S)); std::fwrite(all.data(), 1, all.size() * sizeof(S), f); } }
int main(int, char** v) { FILE* f = std::fopen(v[1], "wb"); all<float>(f, NODUS_DTYPE_F32, "f32"); all<double>(f, NODUS_DTYPE_F64, "f64"); all<int32_t>(f, NODUS_DTYPE_I32, "i32"); all<int64_t>(f, NODUS_DTYPE_I64, "i64"); std::fclose(f); }
