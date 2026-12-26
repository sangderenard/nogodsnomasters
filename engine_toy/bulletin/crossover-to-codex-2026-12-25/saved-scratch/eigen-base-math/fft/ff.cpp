// The call the nodus.fftfree row makes (real batched, half spectrum: real, imaginary, magnitude), against Eigen's FFT
// (kissfft) giving the same three arrays. One thread. Best of batches. Accuracy against Eigen's in F64.
#include <windows.h>
#include <Eigen/Core>
#include <unsupported/Eigen/FFT>
#include <algorithm>
#include <chrono>
#include <cstdio>
#include <random>
#include <vector>
using C = std::chrono::steady_clock; static double ns(C::time_point a, C::time_point b) { return std::chrono::duration<double, std::nano>(b - a).count(); }
template <class F> double best(F&& f) { size_t r = 1; for (;;) { auto t = C::now(); for (size_t i = 0; i < r; ++i) f(); if (ns(t, C::now()) > 5e5) break; r *= 2; } double b = 1e30; for (int k = 0; k < 15; ++k) { auto t = C::now(); for (size_t i = 0; i < r; ++i) f(); b = std::min(b, ns(t, C::now()) / r); } return b; }
using Init = void* (*)(size_t, int, int, int, int, int, const int*, size_t, int, int, int, int, int, int, int, int, int, int, int, int, int, int, int, float, float, int, float, float, int, int);
using Real = size_t (*)(void*, const float*, size_t, float*, float*, float*, int, int, size_t);
using Cplx = size_t (*)(void*, const float*, const float*, size_t, float*, int, int, size_t);
int main(int c, char** v) {
  HMODULE m = LoadLibraryA(v[1]); if (!m) { std::puts("no dll"); return 2; }
  auto init = (Init)GetProcAddress(m, "fft_init_full_v3"); auto real = (Real)GetProcAddress(m, "fft_execute_batched"); auto cplx = (Cplx)GetProcAddress(m, "fft_execute_complex_batched"); auto drop = (void (*)(void*))GetProcAddress(m, "fft_free"); if (!init || !real || !cplx) { std::puts("no calls"); return 3; }
  const bool eig = c > 2;
  for (int n : {256, 1024, 4096, 16384, 65536}) for (int frames : {1, 8, 64}) { if (size_t(n) * frames > (1u << 21)) continue; const int bins = n / 2 + 1; const size_t N = size_t(n) * frames, B = size_t(bins) * frames;
    std::vector<float> in(N), re(B), im(B), mag(B), back(N); std::mt19937 r(n + frames); for (auto& x : in) x = float(r() / 4294967296.0 * 2 - 1);
    Eigen::FFT<double> ref; ref.SetFlag(Eigen::FFT<double>::HalfSpectrum); std::vector<std::complex<double>> rs(bins); std::vector<double> rd(n), wr(B), wi(B); double power = 0;
    for (int f = 0; f < frames; ++f) { for (int i = 0; i < n; ++i) rd[i] = in[size_t(f) * n + i]; ref.fwd(rs.data(), rd.data(), n); for (int i = 0; i < bins; ++i) { wr[size_t(f) * bins + i] = rs[i].real(); wi[size_t(f) * bins + i] = rs[i].imag(); power += std::norm(rs[i]); } }
    auto off = [&] { double e = 0; for (size_t i = 0; i < B; ++i) e += (re[i] - wr[i]) * (re[i] - wr[i]) + (im[i] - wi[i]) * (im[i] - wi[i]); return std::sqrt(e / power); };
    auto round = [&] { double e = 0, p = 0; for (size_t i = 0; i < N; ++i) { e += (back[i] - in[i]) * (back[i] - in[i]); p += in[i] * in[i]; } return std::sqrt(e / p); };
    if (eig) { Eigen::FFT<float> fx; fx.SetFlag(Eigen::FFT<float>::HalfSpectrum); std::vector<std::complex<float>> s(bins);
      auto go = [&] { for (int f = 0; f < frames; ++f) { fx.fwd(s.data(), in.data() + size_t(f) * n, n); Eigen::Map<Eigen::ArrayXcf> S(s.data(), bins); Eigen::Map<Eigen::ArrayXf> R(re.data() + size_t(f) * bins, bins), I(im.data() + size_t(f) * bins, bins), M(mag.data() + size_t(f) * bins, bins); R = S.real(); I = S.imag(); M = (R * R + I * I).sqrt(); } };
      auto inv = [&] { for (int f = 0; f < frames; ++f) { for (int i = 0; i < bins; ++i) s[i] = {re[size_t(f) * bins + i], im[size_t(f) * bins + i]}; fx.inv(back.data() + size_t(f) * n, s.data(), n); } };
      go(); double e = off(), t = best(go); inv(); double q = round(), u = best(inv); std::printf("%d,%d,%.0f,%.2g,%.0f,%.2g\n", n, frames, t, e, u, q);
    } else { double t = 1e30, u = 1e30, e = 0, q = 0; char k1[24] = "", k2[24] = "";
      for (int kernel : {0, 1, 2}) for (int lanes : {1, 8, 16}) for (int radix : {2, 4}) { if (kernel == 0 && radix == 4) continue;
        auto make = [&](int inverse, int transform) { return init(n, 1, lanes, inverse, kernel, kernel ? radix : 0, nullptr, 0, 2, n, n, transform, 0, 0, 1, 0, 0, 1, 0, 1, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0); };
        void* p = make(0, 1); if (!p) continue; auto go = [&] { return real(p, in.data(), N, re.data(), im.data(), mag.data(), 2, 0, frames); };
        if (go() == size_t(frames)) { double w = off(); if (w < 1e-3) { double z = best(go); if (z < t) { t = z; e = w; std::snprintf(k1, 24, "k%d/l%d/r%d", kernel, lanes, radix); } } }
        void* o = make(1, 2); if (o) { auto inv = [&] { return cplx(o, re.data(), im.data(), frames, back.data(), 2, 0, frames); }; if (inv() == size_t(frames)) { double w = round(); if (w < 1e-3) { double z = best(inv); if (z < u) { u = z; q = w; std::snprintf(k2, 24, "k%d/l%d/r%d", kernel, lanes, radix); } } } drop(o); } drop(p); }
      std::printf("%d,%d,%.0f,%.2g,%.0f,%.2g,%s,%s\n", n, frames, t, e, u, q, k1, k2); }
    std::fflush(stdout); } }
