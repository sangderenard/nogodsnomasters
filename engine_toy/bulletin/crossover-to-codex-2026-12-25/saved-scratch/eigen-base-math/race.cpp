// Threads look up, map and add tensors that other threads replace and destroy meanwhile. A mapped tensor's
// memory must stay its own until its last unmap, and nothing may be left over at the end.
#include "common/tensors/abstraction/tensor_abi.h"
#include <atomic>
#include <chrono>
#include <cstdio>
#include <cstdlib>
#include <thread>
#include <vector>
static uint64_t leases() { NodusArenaStats s{}; nodus_tensor_arena_stats(&s); return s.active_leases; }
static uint64_t filled(float v, uint64_t n) { uint64_t sh[2] = {3, n}; uint64_t h = nodus_tensor_create(NODUS_DTYPE_F32, 2, sh); void* p; uint64_t b; if (!h || nodus_tensor_map(h, &p, &b) != NODUS_OK) return 0; for (uint64_t i = 0; i < b / 4; ++i) ((float*)p)[i] = v; nodus_tensor_unmap(h); return h; }
int main(int c, char** v) {
  const int seconds = c > 1 ? std::atoi(v[1]) : 10; if (c > 2) nodus_tensor_arena_configure(1ull << 20, 1ull << 18, 4096, 0);   // so small that it must grow, which moves tensors
  const uint64_t before = leases();
  constexpr int S = 8; std::atomic<uint64_t> slot[S]; for (int i = 0; i < S; ++i) slot[i] = filled(float(i + 1), 257);
  std::atomic<bool> stop{false}; std::atomic<uint64_t> padded{0}; std::atomic<uint64_t> looked{0}, wrong{0}, replaced{0}, added{0}, after{0}; std::vector<std::thread> ts;
  for (int t = 0; t < 14; ++t) ts.emplace_back([&, t] { uint64_t n = t; while (!stop) { uint64_t h = slot[n++ * 7 % S]; NodusTensorDesc d; if (nodus_tensor_describe(h, &d) != NODUS_OK) continue; void* p; uint64_t b; if (nodus_tensor_map(h, &p, &b) != NODUS_OK) continue;
      bool ours = false; for (auto& s : slot) ours |= s == h;            // published, so filled, and pinned by this map from here on
      if (ours) { float* f = (float*)p; float x = f[0]; for (int k = 0; k < 3; ++k) for (uint64_t i = 0; i < b / 4; ++i) if (f[i] != x) { ++wrong; k = 3; break; } bool gone = true; for (auto& s : slot) gone &= s != h; after += gone; ++looked; }
      nodus_tensor_unmap(h); } });
  for (int t = 0; t < 4; ++t) ts.emplace_back([&, t] { uint64_t n = t; while (!stop) { uint64_t h = filled(float(n % 1000 + 1), 257 + n % 5 * 4096); if (!h) { ++wrong; continue; } nodus_tensor_destroy(slot[n++ % S].exchange(h)); ++replaced; } });
  for (int t = 0; t < 4; ++t) ts.emplace_back([&, t] { uint64_t a = filled(2, 257), b = filled(3, 257); while (!stop) { uint64_t sh[2] = {3, 257}; uint64_t o = nodus_tensor_create(NODUS_DTYPE_F32, 2, sh); void* p; uint64_t n; if (nodus_tensor_binary(0, a, b, o) != NODUS_OK || nodus_tensor_map(o, &p, &n) != NODUS_OK) { ++wrong; } else { if (n / 4 != 771) padded = n / 4; for (uint64_t i = 0; i < 771; ++i) if (((float*)p)[i] != 5) { ++wrong; break; } nodus_tensor_unmap(o); } nodus_tensor_destroy(o); ++added; } nodus_tensor_destroy(a); nodus_tensor_destroy(b); });
  std::this_thread::sleep_for(std::chrono::seconds(seconds)); stop = true; for (auto& t : ts) t.join(); for (auto& s : slot) nodus_tensor_destroy(s);
  const uint64_t left = leases() - before;
  std::printf("%llu read while mapped (%llu of them destroyed meanwhile), %llu replaced, %llu added; %llu wrong, %llu left over\n", (unsigned long long)looked, (unsigned long long)after, (unsigned long long)replaced, (unsigned long long)added, (unsigned long long)wrong, (unsigned long long)left);
  if (padded) std::printf("(a 771 element tensor maps %llu)\n", (unsigned long long)padded); return wrong || left ? 1 : 0; }
