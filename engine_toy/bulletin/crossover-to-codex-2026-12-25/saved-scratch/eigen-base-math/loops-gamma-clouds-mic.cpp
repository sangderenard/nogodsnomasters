// 1: the still picture's gamma over every distinct 32-bit float from 0 to 1 in steps of 16. 2: one cloud refill. 3: space_mic's filter.
#include <Eigen/Core>
#include <algorithm>
#include <chrono>
#include <cmath>
#include <cstdint>
#include <cstdio>
#include <cstring>
#include <vector>
using namespace Eigen; using C = std::chrono::steady_clock;
template <class F> double us(F f) { double b = 1e30; auto end = C::now() + std::chrono::milliseconds(400); do { auto t = C::now(); f(); b = std::min(b, std::chrono::duration<double, std::micro>(C::now() - t).count()); } while (C::now() < end); return b; }
double lattice(std::int64_t x, std::int64_t y, std::int64_t z) { std::uint64_t h = std::uint64_t(x) * 0x9E3779B97F4A7C15ull ^ std::uint64_t(y) * 0xC2B2AE3D27D4EB4Full ^ std::uint64_t(z) * 0x165667B19E3779F9ull; h ^= h >> 31; h *= 0xBF58476D1CE4E5B9ull; h ^= h >> 29; h *= 0x94D049BB133111EBull; h ^= h >> 32; return double(h >> 11) / double(1ull << 53); }
double value_noise(double x, double y, double z) { const double fx = std::floor(x), fy = std::floor(y), fz = std::floor(z); const auto ix = std::int64_t(fx), iy = std::int64_t(fy), iz = std::int64_t(fz); auto s = [](double t) { return t * t * t * (t * (t * 6. - 15.) + 10.); }; const double u = s(x - fx), v = s(y - fy), w = s(z - fz); auto mix = [](double a, double b, double t) { return a + (b - a) * t; }; double c[2][2]; for (int j = 0; j < 2; ++j) for (int k = 0; k < 2; ++k) c[j][k] = mix(lattice(ix, iy + j, iz + k), lattice(ix + 1, iy + j, iz + k), u); return mix(mix(c[0][0], c[1][0], v), mix(c[0][1], c[1][1], v), w); }
int main() {
  const std::uint32_t top = 0x3F800000u; std::uint64_t seen = 0, bad = 0; int most = 0; std::vector<float> p(1 << 16), r(1 << 16);
  std::vector<double> pd(1 << 16), rd(1 << 16); std::uint64_t badd = 0;
  for (std::uint64_t b = 0; b <= top; b += std::uint64_t(16) << 16) { size_t n = 0; for (; n < p.size() && b + n * 16 <= top; ++n) { const auto u = std::uint32_t(b + n * 16); std::memcpy(&p[n], &u, 4); pd[n] = p[n]; } Map<ArrayXf> in(p.data(), n), out(r.data(), n); out = (in.max(0.f).min(1.f).log() * (1.f / 2.2f)).exp() * 255.f + .5f; Map<ArrayXd>(rd.data(), n) = (Map<ArrayXd>(pd.data(), n).log() * (1. / 2.2)).exp() * 255. + .5;
    for (size_t i = 0; i < n; ++i) { const int a = int(std::lround(255. * std::pow(double(p[i]), 1. / 2.2))), e = int(r[i]); ++seen; bad += a != e; badd += a != int(rd[i]); most = std::max(most, std::abs(a - e)); } }
  std::printf("gamma: %llu values, F32 Eigen differs in %llu by at most %d; F64 Eigen differs in %llu\n", (unsigned long long)seen, (unsigned long long)bad, most, (unsigned long long)badd);
  { const int w = 1280, h = 720; std::vector<float> q(size_t(w) * h * 4); for (size_t i = 0; i < q.size(); ++i) q[i] = float((i * 7919) % 100003) / 90000.f; std::vector<std::uint8_t> o(size_t(w) * h * 3); std::vector<double> l(size_t(w) * 4); double t = us([&] { for (int y = 0; y < h; ++y) { Map<ArrayXd> v(l.data(), l.size()); v = (Map<ArrayXf>(&q[size_t(y) * w * 4], w * 4).cast<double>().max(0.).min(1.).log() * (1. / 2.2)).exp() * 255. + .5; for (int x = 0; x < w; ++x) for (int c = 0; c < 3; ++c) o[(size_t(y) * w + x) * 3 + c] = std::uint8_t(l[size_t(x) * 4 + c]); } }); std::printf("gamma 1280x720 in F64 with Eigen: %.0f us\n", t); }
  { std::vector<double> o(4097); double t = us([&] { for (int i = 0; i < 4097; ++i) { double x = i * .013, y = i * .007, z = 3.3, total = 0, norm = 0, weight = .5, scale = 1; for (int k = 0; k < 5; ++k) { total += weight * value_noise(x * scale + 17.1 * k, y * scale - 9.3 * k, z * scale); norm += weight; weight *= .5; scale *= 2; } o[i] = total / norm + std::exp(-x); } }); std::printf("cloud noise, 4097 samples: %.0f us a refill\n", t); }
  { std::vector<float> all(640); std::vector<double> taps(32), rev(32), o(128), e(128); for (int i = 0; i < 640; ++i) all[i] = float(std::sin(i * .3)); for (int i = 0; i < 32; ++i) taps[i] = std::cos(i * .2); double a = us([&] { for (int n = 0; n < 128; ++n) { double v = 0; for (int k = 0; k < 32; ++k) if (int from = 512 + n - 20 - k + 15; from >= 0 && from < 640) v += taps[k] * all[from]; o[n] = v; } }); double b = us([&] { for (int k = 0; k < 32; ++k) rev[31 - k] = taps[k]; ArrayXd s = Map<ArrayXf>(all.data(), 640).cast<double>(); for (int n = 0; n < 128; ++n) e[n] = (Map<ArrayXd>(rev.data(), 32) * s.segment(512 + n - 20 - 31 + 15, 32)).sum(); }); double m = 0; for (int i = 0; i < 128; ++i) m = std::max(m, std::abs(o[i] - e[i])); std::printf("space_mic filter, one source: %.2f us, Eigen %.2f, apart %.1e\n", a, b, m); }
}
