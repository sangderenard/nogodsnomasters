// The kernels as GCC builds them, against one element at a time.
#include "common/tensors/abstraction/tensor_math_eigen.h"
#include "common/tensors/abstraction/cpu_vector_level.h"
#include <algorithm>
#include <cstdio>
#include <cstring>
#include <limits>
#include <random>
#include <vector>
using namespace nodus::tensors; using Op = nodus::ops::CanonicalOp;
template <class S> int run(const char* t) {
  std::mt19937_64 r(7); std::vector<S> a, b; const S inf = std::numeric_limits<S>::infinity(), nan = std::numeric_limits<S>::quiet_NaN();
  std::vector<S> sp{0, 1, 2, 3, S(.5), S(1.5), S(2.5), S(.1), S(1e-30), S(1e30), 88, 104, 709, 745, std::numeric_limits<S>::min(), std::numeric_limits<S>::denorm_min(), std::numeric_limits<S>::max(), inf, nan}; for (size_t i = 0, n = sp.size(); i < n; ++i) sp.push_back(-sp[i]);
  for (S x : sp) for (S y : sp) { a.push_back(x); b.push_back(y); }
  for (int i = 0; i < 400000; ++i) { auto u = [&] { return S(std::ldexp(double(r() >> 11) / 9007199254740992.0 * 2 - 1, int(r() % 40) - 20)); }; a.push_back(u()); b.push_back(u()); }
  const size_t n = a.size(); std::vector<S> o(n); int bad = 0;
  auto test = [&](const char* name, Op op, double loose, auto f) { eigen_math::elementwise_run(op, o.data(), a.data(), true, b.data(), true, n); size_t wrong = 0; double most = 0; for (size_t i = 0; i < n; ++i) { S w = f(a[i], b[i]); if ((std::isnan(w) && std::isnan(o[i])) || !std::memcmp(&w, &o[i], sizeof(S))) continue; double d = std::isfinite(w) && std::isfinite(o[i]) ? std::abs(double(w) - double(o[i])) / double(std::nextafter(std::abs(w), inf) - std::abs(w)) : 1e9; most = std::max(most, d); if (!(d <= loose)) { if (!wrong++) std::printf("%s %s %g %g: want %g got %g\n", t, name, double(a[i]), double(b[i]), double(w), double(o[i])); } } bad += wrong != 0; if (loose) std::printf("%s %s at most %.2f steps\n", t, name, most); };
  test("mod", Op::MOD, 0, [](S x, S y) { S m; python_floordiv(x, y, &m); return m; });
  test("floordiv", Op::FLOORDIV, 0, [](S x, S y) { S m; return python_floordiv(x, y, &m); });
  test("round", Op::ROUND, 0, [](S x, S) { return std::nearbyint(x); });
  test("maximum", Op::MAXIMUM, 0, [](S x, S y) { return x > y || x != x ? x : y; });
  test("minimum", Op::MINIMUM, 0, [](S x, S y) { return x < y || x != x ? x : y; });
  test("sqrt", Op::SQRT, 0, [](S x, S) { return std::sqrt(x); });
  test("floor", Op::FLOOR, 0, [](S x, S) { return std::floor(x); });
  test("less", Op::LESS, 0, [](S x, S y) { return S(x < y); });
  test("isfinite", Op::ISFINITE, 0, [](S x, S) { return S(std::isfinite(x)); });
  test("exp", Op::EXP, 3, [](S x, S) { return std::exp(x); });
  test("log", Op::LOG, 3, [](S x, S) { return std::log(x); });
  return bad;
}
int main() { std::printf("built for %d, processor has %d\n", eigen_math::kBuiltFor, cpu_vector_level()); int bad = run<float>("f32") + run<double>("f64"); std::printf("%d operations wrong\n", bad); return bad != 0; }
