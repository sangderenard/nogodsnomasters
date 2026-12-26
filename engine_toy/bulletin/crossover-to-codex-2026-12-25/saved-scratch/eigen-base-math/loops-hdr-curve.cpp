// hdr_display::sample (house/hdr_board.h) as it stands, and the same curve through Eigen in F32.
#include <Eigen/Core>
#include <algorithm>
#include <chrono>
#include <cmath>
#include <cstdint>
#include <cstdio>
#include <cstring>
#include <vector>
using namespace Eigen; using C = std::chrono::steady_clock;
template <class F> double us(F f) { double b = 1e30; auto end = C::now() + std::chrono::milliseconds(900); do { auto t = C::now(); f(); b = std::min(b, std::chrono::duration<double, std::micro>(C::now() - t).count()); } while (C::now() < end); return b; }
std::uint8_t encode(double l) { const double s = l < .0031308 ? l * 12.92 : 1.055 * std::pow(l, 1. / 2.4) - .055; return std::uint8_t(std::lround(255 * std::clamp(s, 0., 1.))); }
std::uint8_t sample(float v, double scale) { const double x = std::max(0., v * scale); return encode(std::clamp((x * (2.51 * x + .03)) / (x * (2.43 * x + .59) + .14), 0., 1.)); }
void eigen(const float* in, std::uint8_t* out, size_t n, float scale) { constexpr int B = 1024; Array<float, B, 1> x, l; for (size_t i = 0; i < n; i += B) { const int m = int(std::min<size_t>(B, n - i)); auto X = x.head(m); auto L = l.head(m); X = (Map<const ArrayXf>(in + i, m) * scale).max(0.f); L = ((X * (2.51f * X + .03f)) / (X * (2.43f * X + .59f) + .14f)).max(0.f).min(1.f); X = (L < .0031308f).select(L * 12.92f, 1.055f * (L.max(1e-6f).log() * (1.f / 2.4f)).exp() - .055f) * 255.f + .5f; for (int k = 0; k < m; ++k) out[i + k] = std::uint8_t(x[k]); } }
int main() {
  const size_t n = 640 * 360 * 3; std::vector<float> v(n); for (size_t i = 0; i < n; ++i) v[i] = float((i * 7919) % 100003) / 40000.f; std::vector<std::uint8_t> a(n), b(n);
  double t = us([&] { for (size_t i = 0; i < n; ++i) a[i] = sample(v[i], .8); }), u = us([&] { eigen(v.data(), b.data(), n, .8f); }); std::printf("one 640x360 monitor picture: %.0f us, Eigen F32 %.0f us\n", t, u);
  std::uint64_t seen = 0, bad = 0; int most = 0; std::vector<float> p(1 << 16); std::vector<std::uint8_t> q(1 << 16); for (std::uint32_t w = 0x38000000u; w < 0x42000000u; w += 32u << 16) { for (size_t i = 0; i < p.size(); ++i) { const std::uint32_t z = w + std::uint32_t(i) * 32; std::memcpy(&p[i], &z, 4); } eigen(p.data(), q.data(), p.size(), 1.f); for (size_t i = 0; i < p.size(); ++i) { const int d = std::abs(int(sample(p[i], 1.)) - int(q[i])); ++seen; bad += d != 0; most = std::max(most, d); } }
  std::printf("over %llu brightnesses from 0.00003 to 32: %llu bytes differ, by at most %d\n", (unsigned long long)seen, (unsigned long long)bad, most);
}
