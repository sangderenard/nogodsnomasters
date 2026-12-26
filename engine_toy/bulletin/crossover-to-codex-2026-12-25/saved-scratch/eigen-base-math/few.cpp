#include "common/tensors/abstraction/tensor_abi.h"
#include "canonical_ops.h"
#include <algorithm>
#include <chrono>
#include <cstdio>
#include <string>
int main() { using C = std::chrono::steady_clock; uint64_t s[2] = {1024, 1024}, h[3]; for (int k = 0; k < 3; ++k) { h[k] = nodus_tensor_create(NODUS_DTYPE_F64, 2, s); void* p; uint64_t b; nodus_tensor_map(h[k], &p, &b); for (uint64_t i = 0; i < b / 8; ++i) ((double*)p)[i] = double((i * 7919 + k * 31) % 1000) / 1000; nodus_tensor_unmap(h[k]); }
  for (auto& op : nodus::ops::kOps) { std::string n(op.name); if (n != "less" && n != "equal" && n != "greater_equal" && n != "minimum" && n != "maximum" && n != "add") continue; double best = 1e30; for (int i = 0; i < 400; ++i) { auto t = C::now(); nodus_tensor_binary(op.canonical_id, h[0], h[1], h[2]); best = std::min(best, std::chrono::duration<double, std::micro>(C::now() - t).count()); } std::printf("%s,%.0f\n", n.c_str(), best); } }
