// Collect ticketed adaptive volumetric brick orders, Morton-sort within
// resolution bins (4^3, 8^3, 16^3), greedily pack into compiled Turing LLVM
// batch kernels, and submit waves to Nodus's worker pool. Never steps the graph.
#include "tool_api.h"
#include "common/thread_pool.h"
#include "common/tensors/abstraction/tensor_abi.h"
#include <algorithm>
#include <array>
#include <chrono>
#include <cmath>
#include <cstddef>
#include <cstdint>
#include <cstring>
#include <deque>
#include <filesystem>
#include <memory>
#include <string>
#include <tuple>
#include <vector>
#ifdef _WIN32
#define NOMINMAX
#include <windows.h>
#else
#include <dlfcn.h>
#endif

namespace {

struct BrickOrder {
    std::uint64_t ticket{};
    std::uint64_t tensor{};       // packed input descriptor tensor handle
    std::uint32_t resolution{};   // 4, 8, or 16
    std::uint32_t beams{};        // active beams intersecting brick
    std::uint32_t morton{};       // 3D Z-order spatial key
    std::uint32_t route{};        // client edge index
};

struct BrickReply {
    BrickOrder order{};
    std::uint64_t wave{};
    std::uint64_t bin_size{};
    std::uint64_t packing_ns{};
    std::uint64_t kernel_begin_ns{};
    std::uint64_t kernel_end_ns{};
    std::uint32_t bin{};
    std::uint32_t bricks_per_call{};
};

struct BrickCapacity {
    std::int32_t resolution;
    std::int32_t max_beams;
    std::int32_t batch_size;
};

struct BufferBlock {
    std::uint32_t slot;
    std::uint64_t count;
};

enum Slot {
    vx, vy, vz,
    cam_x, cam_y, cam_z,
    p0x, p0y, p0z,
    dx, dy, dz,
    beam_len, beam_r2,
    flux_r, flux_g, flux_b,
    sigma_t, albedo, phase_g,
    radiance_rgb,
    slot_count
};

using KernelEntry = void (*)(void**, std::int32_t*);

struct BrickKernel {
    BrickCapacity cap{};
    std::string library, symbol;
    std::vector<BufferBlock> blocks;
    void* module{};
    KernelEntry call{};

    ~BrickKernel() {
        if (!module) return;
#ifdef _WIN32
        FreeLibrary(static_cast<HMODULE>(module));
#else
        dlclose(module);
#endif
    }

    bool open() {
#ifdef _WIN32
        module = LoadLibraryW(std::filesystem::u8path(library).c_str());
        if (module) call = reinterpret_cast<KernelEntry>(
            GetProcAddress(static_cast<HMODULE>(module), symbol.c_str()));
#else
        module = dlopen(library.c_str(), RTLD_NOW | RTLD_LOCAL);
        if (module) call = reinterpret_cast<KernelEntry>(dlsym(module, symbol.c_str()));
#endif
        return call != nullptr;
    }
};

struct BrickTask {
    const BrickKernel* kernel{};
    std::uint64_t wave{}, bin_size{};
    std::uint32_t bin{};
    std::vector<BrickOrder> orders;
    std::vector<BrickReply> results;
};

struct BrickWave {
    std::vector<BrickTask> tasks;
    std::shared_ptr<nodus::JobBatch> submitted;
};

std::uint64_t now_ns() {
    using namespace std::chrono;
    return duration_cast<nanoseconds>(steady_clock::now().time_since_epoch()).count();
}

template <class T>
bool take(const ToolRowPortAccess& ports, int pin, T& value) {
    std::size_t bytes{};
    return ports.consume(ports.host, pin, &value, sizeof(value), &bytes) && bytes == sizeof(value);
}

template <class T>
bool give(const ToolRowPortAccess& ports, int pin, const T& value) {
    return ports.publish(ports.host, pin, &value, sizeof(value)) != 0;
}

class AdaptiveVolumetricRouter final : public ITool {
public:
    const char* id_cstr() const noexcept override { return "nodus.studio.volumetric.adaptive_grid"; }
    const char* name_cstr() const noexcept override { return "Adaptive Volumetric Light Grid Router"; }
    void initialize(const ToolInitContext&) override {}

    void shutdown() override {
        pool_.reset();
        for (const auto& q : queued_)
            for (const auto& o : q) if (o.tensor) nodus_tensor_destroy(o.tensor);
        for (const auto& w : running_)
            for (const auto& t : w.tasks)
                for (const auto& r : t.results)
                    if (r.order.tensor) nodus_tensor_destroy(r.order.tensor);
        for (const auto& r : finished_) if (r.order.tensor) nodus_tensor_destroy(r.order.tensor);
        queued_.clear();
        running_.clear();
        finished_.clear();
    }

    void tick(double, HostAPI&) override {}
    void render(RenderContext&) override {}

    bool serialize(OutputArchive& out) const override {
        const auto count = static_cast<std::uint32_t>(kernels_.size());
        if (!out.write(&clients_, 4) || !out.write(&workers_, 4) || !out.write(&count, 4)) return false;
        auto write_str = [&](const std::string& s) {
            auto n = static_cast<std::uint32_t>(s.size());
            return out.write(&n, 4) && out.write(s.data(), n);
        };
        for (const auto& k : kernels_) {
            if (!out.write(&k->cap, sizeof(k->cap)) || !write_str(k->library) || !write_str(k->symbol))
                return false;
            for (const auto& b : k->blocks)
                if (!out.write(&b.slot, 4) || !out.write(&b.count, 8)) return false;
        }
        return true;
    }

    bool deserialize(InputArchive& in) override {
        if (!running_.empty() || pool_) return false;
        std::uint32_t count{};
        if (!in.read(&clients_, 4) || !in.read(&workers_, 4) || !in.read(&count, 4) ||
            !clients_ || clients_ > 16 || !count) return false;
        auto read_str = [&](std::string& s) {
            std::uint32_t n{};
            if (!in.read(&n, 4) || !n || n > 32768) return false;
            s.resize(n);
            return in.read(s.data(), n);
        };
        std::vector<std::unique_ptr<BrickKernel>> fresh;
        for (std::uint32_t i = 0; i < count; ++i) {
            auto k = std::make_unique<BrickKernel>();
            if (!in.read(&k->cap, sizeof(k->cap)) || !read_str(k->library) || !read_str(k->symbol) ||
                k->cap.resolution < 1 || k->cap.max_beams < 1 || k->cap.batch_size < 1) return false;
            std::array<bool, slot_count> present{};
            for (int j = 0; j < slot_count; ++j) {
                BufferBlock b{};
                if (!in.read(&b.slot, 4) || !in.read(&b.count, 8) || b.slot >= slot_count ||
                    present[b.slot] || !b.count) return false;
                present[b.slot] = true;
                k->blocks.push_back(b);
            }
            if (!k->open()) return false;
            fresh.push_back(std::move(k));
        }
        std::sort(fresh.begin(), fresh.end(), [](const auto& a, const auto& b) {
            return std::tuple{a->cap.resolution, a->cap.max_beams, a->cap.batch_size} <
                   std::tuple{b->cap.resolution, b->cap.max_beams, b->cap.batch_size};
        });
        kernels_ = std::move(fresh);
        groups_.clear();
        for (const auto& kernel : kernels_) {
            const auto c = kernel->cap;
            if (groups_.empty() ||
                std::tie(c.resolution, c.max_beams) !=
                    std::tie(groups_.back().front()->cap.resolution, groups_.back().front()->cap.max_beams))
                groups_.emplace_back();
            groups_.back().push_back(kernel.get());
        }
        queued_.resize(groups_.size());
        return true;
    }

    int32_t row_port_count() const override { return 2 * clients_ + 1; }
    ToolRowPort row_port(int32_t pin) const override {
        const auto y = float(pin + 1) / float(row_port_count() + 1);
        if (pin < int(clients_)) return {ToolPortKind::Argument, 0.f, y, "brick order", sizeof(BrickOrder)};
        if (pin == int(clients_)) return {ToolPortKind::Argument, 0.f, y, "wave trigger", 8};
        return {ToolPortKind::Return, 1.f, y, "brick radiance", sizeof(BrickReply)};
    }

    void execute_stack(ToolStackContext& context) override {
        context.succeeded = false;
        if (!context.row_ports || groups_.empty()) return;
        auto& ports = *context.row_ports;
        for (std::uint32_t edge = 0; edge < clients_; ++edge) {
            BrickOrder order{};
            while (take(ports, edge, order)) {
                order.route = edge;
                const auto bin = classify(order);
                if (bin < groups_.size()) queued_[bin].push_back(order);
                else {
                    if (order.tensor) nodus_tensor_destroy(order.tensor);
                    order.tensor = 0;
                    if (order.ticket) finished_.push_back(BrickReply{order});
                }
                order = {};
            }
        }
        std::uint64_t wave_id{};
        if (take(ports, clients_, wave_id) && wave_id) dispatch(wave_id);
        for (auto at = running_.begin(); at != running_.end();) {
            if (!at->submitted->done()) { ++at; continue; }
            for (auto& task : at->tasks)
                for (auto& reply : task.results) finished_.push_back(reply);
            at = running_.erase(at);
        }
        const auto available = finished_.size();
        for (std::size_t i = 0; i < available; ++i) {
            const auto reply = finished_.front();
            finished_.pop_front();
            if (!give(ports, clients_ + 1 + reply.order.route, reply)) finished_.push_back(reply);
        }
        context.succeeded = true;
    }

private:
    std::size_t classify(const BrickOrder& order) const {
        if (!order.ticket || !order.tensor || !order.resolution) return groups_.size();
        for (std::size_t i = 0; i < groups_.size(); ++i) {
            const auto c = groups_[i].front()->cap;
            if (static_cast<std::int32_t>(order.resolution) <= c.resolution &&
                static_cast<std::int32_t>(order.beams) <= c.max_beams)
                return i;
        }
        return groups_.size();
    }

    void dispatch(std::uint64_t wave_id) {
        BrickWave wave;
        for (std::size_t bin = 0; bin < groups_.size(); ++bin) {
            auto& orders = queued_[bin];
            if (orders.empty()) continue;
            // Morton Z-order sort inside each bin for spatial cache coherence.
            std::sort(orders.begin(), orders.end(),
                      [](const BrickOrder& a, const BrickOrder& b) { return a.morton < b.morton; });
            const auto whole = orders.size();
            std::size_t offset = 0;
            while (offset < whole) {
                const auto remain = whole - offset;
                const auto& choices = groups_[bin];
                const auto next = std::upper_bound(
                    choices.begin(), choices.end(), remain,
                    [](std::size_t n, const BrickKernel* k) { return n < std::size_t(k->cap.batch_size); });
                const auto* kernel = (next == choices.begin()) ? *next : *(next - 1);
                const auto count = std::min(remain, std::size_t(kernel->cap.batch_size));
                BrickTask task{kernel, wave_id, whole, static_cast<std::uint32_t>(bin)};
                task.orders.insert(task.orders.end(), orders.begin() + offset, orders.begin() + offset + count);
                task.results.resize(count);
                wave.tasks.push_back(std::move(task));
                offset += count;
            }
            orders.clear();
        }
        if (wave.tasks.empty()) return;
        if (!pool_) {
            nodus::ThreadPool::Options opts{};
            opts.thread_count = workers_;
            pool_ = std::make_unique<nodus::ThreadPool>(opts);
        }
        running_.push_back(std::move(wave));
        auto& admitted = running_.back();
        std::vector<nodus::ThreadPool::Job> jobs(admitted.tasks.size());
        for (std::size_t i = 0; i < jobs.size(); ++i) {
            jobs[i].fn = &run;
            jobs[i].user = &admitted.tasks[i];
        }
        admitted.submitted = pool_->submit_batch(jobs.data(), static_cast<std::uint32_t>(jobs.size()));
    }

    static void run(const nodus::ThreadPool::Job& job, std::uint32_t) {
        auto& task = *static_cast<BrickTask*>(job.user);
        for (std::size_t i = 0; i < task.orders.size(); ++i) {
            task.results[i] = {task.orders[i], task.wave, task.bin_size, 0, 0, 0, task.bin,
                               static_cast<std::uint32_t>(task.orders.size())};
            task.results[i].order.tensor = 0;
        }
        try { run_kernel(task); }
        catch (...) {}
        for (auto& order : task.orders)
            if (order.tensor) nodus_tensor_destroy(order.tensor);
    }

    static void run_kernel(BrickTask& task) {
        const auto began = now_ns();
        const auto& k = *task.kernel;
        const auto cap = k.cap;
        const std::size_t V = std::size_t(cap.resolution) * cap.resolution * cap.resolution;
        const std::size_t K = std::size_t(cap.max_beams);

        std::vector<std::vector<double>> storage(k.blocks.size());
        std::vector<void*> buffers(k.blocks.size());
        std::array<double*, slot_count> by_slot{};
        for (std::size_t i = 0; i < k.blocks.size(); ++i) {
            storage[i].assign(k.blocks[i].count, 0.0);
            buffers[i] = storage[i].data();
            by_slot[k.blocks[i].slot] = storage[i].data();
        }
        // Safe defaults on unused padded slots so denominators never divide by zero.
        std::fill_n(by_slot[dz], std::size_t(cap.batch_size) * K, 1.0);
        std::fill_n(by_slot[beam_r2], std::size_t(cap.batch_size) * K, 1.0);

        // Input tensor layout per brick: 3 camera xyz + 6*V voxel/medium + 11*K beam floats.
        const std::uint64_t expected = 3 + 6 * V + 11 * K;
        std::vector<bool> valid(task.orders.size(), false);
        std::vector<double> packed(expected);

        for (std::size_t i = 0; i < task.orders.size(); ++i) {
            auto& order = task.orders[i];
            NodusTensorDesc desc{};
            if (nodus_tensor_describe(order.tensor, &desc) == NODUS_OK &&
                desc.rank == 1 && desc.dtype == NODUS_DTYPE_F64 && desc.element_count == expected) {
                const auto bytes = expected * sizeof(double);
                if (nodus_tensor_read(order.tensor, 0, packed.data(), bytes) == static_cast<std::int64_t>(bytes)) {
                    *by_slot[cam_x] = packed[0];
                    *by_slot[cam_y] = packed[1];
                    *by_slot[cam_z] = packed[2];
                    const double* cur = packed.data() + 3;
                    for (Slot s : {vx, vy, vz, sigma_t, albedo, phase_g}) {
                        std::copy_n(cur, V, by_slot[s] + i * V);
                        cur += V;
                    }
                    for (Slot s : {p0x, p0y, p0z, dx, dy, dz, beam_len, beam_r2, flux_r, flux_g, flux_b}) {
                        std::copy_n(cur, K, by_slot[s] + i * K);
                        cur += K;
                    }
                    valid[i] = true;
                }
            }
            nodus_tensor_destroy(order.tensor);
            order.tensor = 0;
        }

        const auto start = now_ns();
        k.call(buffers.data(), nullptr);
        const auto end = now_ns();

        const std::uint64_t out_shape[]{
            static_cast<std::uint64_t>(cap.resolution),
            static_cast<std::uint64_t>(cap.resolution),
            static_cast<std::uint64_t>(cap.resolution),
            3,
        };
        const auto out_bytes = V * 3 * sizeof(double);
        for (std::size_t i = 0; i < task.orders.size(); ++i) {
            auto& reply = task.results[i];
            reply.packing_ns = start - began;
            reply.kernel_begin_ns = start;
            reply.kernel_end_ns = end;
            if (!valid[i]) continue;
            const auto token = nodus_tensor_create(NODUS_DTYPE_F64, 4, out_shape);
            if (!token) continue;
            if (nodus_tensor_write(token, 0, by_slot[radiance_rgb] + i * V * 3, out_bytes) ==
                static_cast<std::int64_t>(out_bytes))
                reply.order.tensor = token;
            else
                nodus_tensor_destroy(token);
        }
    }

    std::uint32_t clients_{4}, workers_{};
    std::vector<std::unique_ptr<BrickKernel>> kernels_;
    std::vector<std::vector<const BrickKernel*>> groups_;
    std::vector<std::vector<BrickOrder>> queued_;
    std::deque<BrickWave> running_;
    std::deque<BrickReply> finished_;
    std::unique_ptr<nodus::ThreadPool> pool_;
};

} // namespace

extern "C" NODUS_PLUGIN_EXPORT ITool* NODUS_PLUGIN_FACTORY_NAME() { return new AdaptiveVolumetricRouter(); }
extern "C" NODUS_PLUGIN_EXPORT void NODUS_PLUGIN_DESTROY_NAME(ITool* tool) { delete tool; }
extern "C" NODUS_PLUGIN_EXPORT const char* NODUS_PLUGIN_SOURCE_NAME() { return __FILE__; }
