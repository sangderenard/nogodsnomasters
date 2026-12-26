// Complex to complex, in place, F32, one thread and more: fftfree's own core (Stockham radix 4) against Eigen's FFT.
#include "eigen_fft.hpp"
#include "plan_support.hpp"
#include <unsupported/Eigen/FFT>
#include <chrono>
#include <cstdio>
#include <random>
#include <vector>
using C = std::chrono::steady_clock; using cf = std::complex<float>;
template <class F> double best(F&& f) { size_t r = 1; for (;;) { auto t = C::now(); for (size_t i = 0; i < r; ++i) f(); if (std::chrono::duration<double>(C::now() - t).count() > 1e-3) break; r *= 2; } double b = 1e30; for (int k = 0; k < 20; ++k) { auto t = C::now(); for (size_t i = 0; i < r; ++i) f(); b = std::min(b, std::chrono::duration<double, std::micro>(C::now() - t).count() / r); } return b; }
int main() {
  for (int n : {256, 1024, 4096, 16384, 65536}) for (int frames : {1, 8, 64}) { if (size_t(n) * frames > (1u << 21)) continue; const size_t N = size_t(n) * frames;
    std::mt19937 r(n); std::vector<cf> src(N), u(N), w(N); for (auto& x : src) x = cf(float(r() / 4294967296.0 - .5), float(r() / 4294967296.0 - .5));
    double t[2]; int i = 0; for (int threads : {1, 8}) { eigfft::PlanRuntimeConfig cfg; cfg.threads = threads; cfg.lanes = eigfft::Plan<float>::Limits::compile_time_max_lane_capacity(); cfg.transpose_capacity = N; cfg.allow_outer_parallel = threads > 1; cfg.allow_inner_parallel = false; cfg.transform = 0; cfg.radix = 4;
      eigfft::PlanEnvironment<float> fx; fx.initialize(n, false, cfg); fx.plan().use_kernel(eigfft::KernelKind::Stockham);
      eigfft::AxisLayout<float> L; L.base = u.data(); L.axis_size = n; L.batch_size = frames; L.axis_stride = 1; L.batch_stride = n;
      if (threads == 1) { u = src; eigfft::fft_apply_axis(fx.plan(), L); w = u; }
      t[i++] = best([&] { u = src; eigfft::fft_apply_axis(fx.plan(), L); }); }
    Eigen::FFT<float> e; std::vector<cf> o(N); auto go = [&] { u = src; for (int f = 0; f < frames; ++f) e.fwd(o.data() + size_t(f) * n, u.data() + size_t(f) * n, n); }; go();
    double d = 0, p = 0; for (size_t k = 0; k < N; ++k) { d += std::norm(o[k] - w[k]); p += std::norm(o[k]); } double z = best(go);
    std::printf("%6d x %2d  fftfree 1 thread %8.1f us, 8 threads %8.1f us, Eigen %8.1f us  Eigen/fftfree %.2f  differ %.1e\n", n, frames, t[0], t[1], z, z / t[0], std::sqrt(d / p)); std::fflush(stdout); } }
