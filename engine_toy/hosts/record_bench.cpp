// The recording host: a machine bench run on Nodus (include/machine_table.h, add_machine_bench), every input no
// cable reaches fed silence, every output read; the A/V sampler's take (its drive's TAKE L and R ports, the
// sampler recording with REC latched) written to a 16-bit stereo WAV file, as the disk would hold it.
//
// Usage: record_bench <bench> <out.wav> <seconds> [--sampler=<placement>] [--mode=sequential|pooled|slip|free]
//
// Build (against a Nodus build tree): see hosts/README.md.
#include "machine_table.h"
#include "nodus_headless_abi.h"

#include <algorithm>
#include <chrono>
#include <cmath>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <fstream>
#include <string>
#include <vector>

namespace {
int fail(const std::string& what) {
    std::printf("FAIL %s\n", what.c_str());
    return 1;
}
void put32(std::ofstream& f, std::uint32_t v) { f.write(reinterpret_cast<const char*>(&v), 4); }
void put16(std::ofstream& f, std::uint16_t v) { f.write(reinterpret_cast<const char*>(&v), 2); }
bool write_wav(const std::string& path, const std::vector<double>& l, const std::vector<double>& r, std::uint32_t rate) {
    std::ofstream f(path, std::ios::binary);
    if (!f) return false;
    const std::uint32_t n = std::uint32_t(l.size()), bytes = n * 4;
    f.write("RIFF", 4); put32(f, 36 + bytes); f.write("WAVEfmt ", 8);
    put32(f, 16); put16(f, 1); put16(f, 2); put32(f, rate); put32(f, rate * 4); put16(f, 4); put16(f, 16);
    f.write("data", 4); put32(f, bytes);
    for (std::uint32_t i = 0; i < n; ++i)
        for (double v : {l[i], r[i]}) {
            const double c = std::clamp(v, -1.0, 1.0);          // the take is line level: 1 V full scale
            put16(f, std::uint16_t(std::int16_t(std::lround(c * 32767.0))));
        }
    return bool(f);
}
}  // namespace

int main(int argc, char** argv) {
    std::setvbuf(stdout, nullptr, _IONBF, 0);
    int exec_mode = -1;
    std::string sampler = "sampler";
    std::vector<std::string> args;
    for (int k = 1; k < argc; ++k) {
        const std::string a = argv[k];
        if (a.rfind("--mode=", 0) == 0) {
            const std::string m = a.substr(7);
            exec_mode = m == "sequential" ? 0 : m == "pooled" ? 1 : m == "slip" ? 2 : m == "free" ? 3 : -2;
            if (exec_mode == -2) return fail("--mode is sequential, pooled, slip or free");
        } else if (a.rfind("--sampler=", 0) == 0) {
            sampler = a.substr(10);
        } else args.push_back(a);
    }
    if (args.size() < 3) return fail("usage: record_bench <bench> <out.wav> <seconds> [--sampler=...] [--mode=...]");

    nodus::machine::MachineBench bench;
    std::string why;
    if (!nodus::machine::read_machine_bench(args[0], bench, &why)) return fail(why);
    const std::uint64_t S = bench.frame;
    const int frames = int(std::ceil(std::atof(args[2].c_str()) * bench.rate / double(S)));
    auto* graph = nodus_headless_create();
    if (!graph || !nodus_headless_set_scheduler_mode(graph, 1)) return fail("graph");
    nodus::machine::BenchGraph made;
    if (!nodus::machine::add_machine_bench(graph, bench, exec_mode, 4, made, &why)) return fail(why);
    std::printf("%s: %zu machines, %zu cables; %zu silent inputs, %zu output ports\n", bench.identity.c_str(),
                bench.machines.size(), bench.cables.size(), made.inputs.size(), made.outputs.size());

    // the take: the sampler's TAKE L and R; every other output is read and dropped so no port fills
    std::vector<std::string> reads;
    int take_l = -1, take_r = -1;
    for (const auto& o : made.outputs) {
        if (o.rfind(sampler + "/", 0) == 0 && o.find("take_left") != std::string::npos) take_l = int(reads.size());
        if (o.rfind(sampler + "/", 0) == 0 && o.find("take_right") != std::string::npos) take_r = int(reads.size());
        reads.push_back(o);
    }
    if (take_l < 0 || take_r < 0) {
        for (const auto& o : made.outputs) std::printf("  output %s\n", o.c_str());
        return fail("no take ports on " + sampler);
    }
    std::vector<std::vector<double>> got(2, std::vector<double>(std::size_t(frames) * S, 0.0));
    std::vector<int> filled(reads.size(), 0);
    std::vector<std::uint64_t> silence;
    std::vector<double> drop(S);
    int pushed = 0, done = 0;
    const auto t0 = std::chrono::steady_clock::now();
    const auto deadline = t0 + std::chrono::seconds(3600);
    while (done < frames) {
        while (pushed < frames && pushed < done + 1) {
            for (const auto& name : made.inputs) {
                const std::uint64_t shape[1] = {S};
                const auto h = nodus_tensor_create(NODUS_DTYPE_F64, 1, shape);
                nodus_tensor_zero(h, 0, 0);
                NodusHeadlessPublishResult res{};
                if (!nodus_headless_push_token_ex(graph, name.c_str(), &h, sizeof(h), &res) || !res.accepted)
                    return fail("push silence into " + name);
                silence.push_back(h);
            }
            ++pushed;
        }
        if (std::chrono::steady_clock::now() > deadline) return fail("the bench's outputs did not come back");
        if (!nodus_headless_step(graph, 1.0 / 60.0)) return fail("step");
        int least = frames;
        for (std::size_t j = 0; j < reads.size(); ++j) {
            std::uint64_t h = 0;
            std::size_t n = 0;
            while (filled[j] < pushed && nodus_headless_pull_token(graph, reads[j].c_str(), &h, sizeof(h), &n) && n == 8) {
                NodusTensorDesc d{};
                if (nodus_tensor_describe(h, &d) != NODUS_OK || d.total_bytes != S * sizeof(double)) return fail("output size");
                double* to = int(j) == take_l ? got[0].data() + std::size_t(filled[j]) * S
                           : int(j) == take_r ? got[1].data() + std::size_t(filled[j]) * S : drop.data();
                nodus_tensor_read(h, 0, to, S * sizeof(double));
                nodus_tensor_destroy(h);
                ++filled[j];
            }
            least = std::min(least, filled[j]);
        }
        done = least;
        for (const auto h : silence) nodus_tensor_destroy(h);
        silence.clear();
        if (done % 200 == 0 && done) std::printf("  %d of %d frames\n", done, frames);
    }
    const double sec = std::chrono::duration<double>(std::chrono::steady_clock::now() - t0).count();
    double peak = 0;
    for (const auto& ch : got) for (double v : ch) peak = std::max(peak, std::fabs(v));
    std::printf("%d frames of %llu samples (%.1f s of take) in %.1f s: %.2fx real time; peak %.3f V\n", frames,
                (unsigned long long)S, frames * double(S) / bench.rate, sec, frames * double(S) / bench.rate / sec, peak);
    for (const auto h : made.primed) nodus_tensor_destroy(h);
    nodus_headless_destroy(graph);
    if (!write_wav(args[1], got[0], got[1], std::uint32_t(bench.rate))) return fail("write " + args[1]);
    std::printf("record_bench: wrote %s\n", args[1].c_str());
    return 0;
}
