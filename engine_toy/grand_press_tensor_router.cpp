// Collect one uncapped wave of ticketed sheets and submit the retained Turing
// kernels together to Nodus's worker pool. The row never steps the graph.
#include "tool_api.h"
#include "common/thread_pool.h"
#include "common/tensors/abstraction/tensor_abi.h"
#include <algorithm>
#include <array>
#include <chrono>
#include <cstddef>
#include <cmath>
#include <cstdint>
#include <cstring>
#include <deque>
#include <filesystem>
#include <memory>
#include <stdexcept>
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
constexpr int glyph_w = 9, glyph_h = 18, type_count = 95, glyph_pixels = glyph_w * glyph_h;
constexpr int letter_spacing = 2, line_spacing = 10;

struct Order {
    std::uint64_t ticket{}, tensor{};
    std::uint32_t width{}, height{}, characters{}, route{};
};
struct Reply {
    Order order{};
    std::uint64_t wave{}, bin_size{}, packing_ns{}, kernel_begin_ns{}, kernel_end_ns{};
    std::uint32_t bin{}, sheets_per_call{};
};
struct Capacity { int width, height, characters, pages; };
struct Block { std::uint32_t slot; std::uint64_t count; };
enum Slot {
    blank, atlas, indices, cols, rows, xj, yj, gx, gy, height, width, glyph_width,
    glyph_height, ls, lines, margin, gradient, mask, pigment, ink, windows, box,
    paper, sheet, slot_count
};

using Entry = void (*)(void**, std::int32_t*);
struct Kernel {
    Capacity cap{};
    std::string library, symbol;
    std::vector<Block> blocks;
    void* module{};
    Entry call{};

    ~Kernel() {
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
        if (module) call = reinterpret_cast<Entry>(GetProcAddress(static_cast<HMODULE>(module),symbol.c_str()));
#else
        module = dlopen(library.c_str(),RTLD_NOW | RTLD_LOCAL);
        if (module) call = reinterpret_cast<Entry>(dlsym(module,symbol.c_str()));
#endif
        return call != nullptr;
    }
};

struct Task {
    const Kernel* kernel{};
    std::uint64_t wave{}, bin_size{};
    std::uint32_t bin{};
    std::vector<Order> orders;
    std::vector<Reply> results;
};
struct Wave {
    std::vector<Task> tasks;
    std::shared_ptr<nodus::JobBatch> submitted;
};

std::uint64_t now_ns() {
    using namespace std::chrono;
    return duration_cast<nanoseconds>(steady_clock::now().time_since_epoch()).count();
}
template<class T>
bool take(const ToolRowPortAccess& ports, int pin, T& value) {
    std::size_t bytes{};
    return ports.consume(ports.host,pin,&value,sizeof(value),&bytes) && bytes==sizeof(value);
}
template<class T>
bool give(const ToolRowPortAccess& ports, int pin, const T& value) {
    return ports.publish(ports.host,pin,&value,sizeof(value)) != 0;
}

class TensorRouter final : public ITool {
public:
    const char* id_cstr() const noexcept override { return "nodus.studio.grand_press.tensor_router"; }
    const char* name_cstr() const noexcept override { return "Grand Printing Press tensor router"; }
    void initialize(const ToolInitContext&) override {}
    void shutdown() override {
        pool_.reset();
        for (const auto& queue : queued_)
            for (const auto& order : queue) if (order.tensor) nodus_tensor_destroy(order.tensor);
        for (const auto& wave : running_)
            for (const auto& task : wave.tasks)
                for (const auto& reply : task.results)
                    if (reply.order.tensor) nodus_tensor_destroy(reply.order.tensor);
        for (const auto& reply : finished_) if (reply.order.tensor) nodus_tensor_destroy(reply.order.tensor);
        queued_.clear();
        running_.clear();
        finished_.clear();
    }
    void tick(double, HostAPI&) override {}
    void render(RenderContext&) override {}

    bool serialize(OutputArchive& out) const override {
        const auto count = static_cast<std::uint32_t>(kernels_.size());
        if (!out.write(&clients_,4) || !out.write(&workers_,4) || !out.write(&count,4)) return false;
        auto str = [&](const std::string& s) {
            auto n = static_cast<std::uint32_t>(s.size());
            return out.write(&n,4) && out.write(s.data(),n);
        };
        for (const auto& k : kernels_) {
            if (!out.write(&k->cap,sizeof(k->cap)) || !str(k->library) || !str(k->symbol)) return false;
            for (const auto& b : k->blocks)
                if (!out.write(&b.slot,4) || !out.write(&b.count,8)) return false;
        }
        return true;
    }

    bool deserialize(InputArchive& in) override {
        if (!running_.empty() || pool_) return false;
        std::uint32_t count{};
        if (!in.read(&clients_,4) || !in.read(&workers_,4) || !in.read(&count,4) ||
            !clients_ || clients_ > 30 || !count) return false;
        auto str = [&](std::string& s) {
            std::uint32_t n{};
            if (!in.read(&n,4) || !n || n > 32768) return false;
            s.resize(n);
            return in.read(s.data(),n);
        };
        std::vector<std::unique_ptr<Kernel>> fresh;
        for (std::uint32_t i=0;i<count;++i) {
            auto k=std::make_unique<Kernel>();
            if (!in.read(&k->cap,sizeof(k->cap)) || !str(k->library) || !str(k->symbol) ||
                k->cap.width < 1 || k->cap.height < 1 || k->cap.characters < 1 || k->cap.pages < 1) return false;
            std::array<bool,slot_count> present{};
            for (int j=0;j<slot_count;++j) {
                Block b{};
                if (!in.read(&b.slot,4) || !in.read(&b.count,8) || b.slot>=slot_count ||
                    present[b.slot] || !b.count) return false;
                present[b.slot]=true;
                k->blocks.push_back(b);
            }
            if (!k->open()) return false;
            fresh.push_back(std::move(k));
        }
        std::sort(fresh.begin(),fresh.end(),[](const auto& a,const auto& b){
            const auto key=[](const auto& p) {
                const auto c=p->cap;
                return std::tuple{std::int64_t(c.width)*c.height,c.characters,c.width,c.height,c.pages};
            };
            return key(a)<key(b);
        });
        kernels_=std::move(fresh);
        groups_.clear();
        for (const auto& kernel:kernels_) {
            const auto c=kernel->cap;
            if (groups_.empty() || std::tie(c.width,c.height,c.characters) !=
                std::tie(groups_.back().front()->cap.width,groups_.back().front()->cap.height,
                         groups_.back().front()->cap.characters)) groups_.emplace_back();
            groups_.back().push_back(kernel.get());
        }
        queued_.resize(groups_.size());
        return true;
    }

    int32_t row_port_count() const override { return 2*clients_+1; }
    ToolRowPort row_port(int32_t pin) const override {
        const auto y=float(pin+1)/float(row_port_count()+1);
        if (pin<int(clients_)) return {ToolPortKind::Argument,0.f,y,"press order",sizeof(Order)};
        if (pin==int(clients_)) return {ToolPortKind::Argument,0.f,y,"handwheel",8};
        return {ToolPortKind::Return,1.f,y,"ticketed sheet",sizeof(Reply)};
    }

    void execute_stack(ToolStackContext& context) override {
        context.succeeded=false;
        if (!context.row_ports || groups_.empty()) return;
        auto& ports=*context.row_ports;
        for (std::uint32_t edge=0;edge<clients_;++edge) {
            Order order{};
            while (take(ports,edge,order)) {
                order.route=edge;
                const auto bin=classify(order);
                if (bin<groups_.size()) queued_[bin].push_back(order);
                else {
                    if (order.tensor) nodus_tensor_destroy(order.tensor);
                    order.tensor=0;
                    if (order.ticket) finished_.push_back(Reply{order});
                }
                order={};
            }
        }
        std::uint64_t turn{};
        if (take(ports,clients_,turn) && turn) dispatch(turn);
        for (auto at=running_.begin();at!=running_.end();) {
            if (!at->submitted->done()) { ++at; continue; }
            for (auto& task:at->tasks)
                for (auto& reply:task.results) finished_.push_back(reply);
            at=running_.erase(at);
        }
        const auto available=finished_.size();
        for (std::size_t i=0;i<available;++i) {
            const auto reply=finished_.front();
            finished_.pop_front();
            if (!give(ports,clients_+1+reply.order.route,reply)) finished_.push_back(reply);
        }
        context.succeeded=true;
    }

private:
    std::size_t classify(const Order& order) const {
        if (!order.ticket || !order.tensor || !order.width || !order.height) return groups_.size();
        for (std::size_t i=0;i<groups_.size();++i) {
            const auto c=groups_[i].front()->cap;
            if (order.width<=c.width && order.height<=c.height && order.characters<=c.characters) return i;
        }
        return groups_.size();
    }

    void dispatch(std::uint64_t wave_id) {
        Wave wave;
        for (std::size_t bin=0;bin<groups_.size();++bin) {
            auto& orders=queued_[bin];
            const auto whole=orders.size();
            std::size_t offset=0;
            while (offset<whole) {
                const auto remain=whole-offset;
                const auto& choices=groups_[bin];
                const auto next=std::upper_bound(choices.begin(),choices.end(),remain,
                    [](std::size_t n,const Kernel* k){ return n<std::size_t(k->cap.pages); });
                const auto* kernel=next==choices.begin()? *next : *(next-1);
                const auto count=std::min(remain,std::size_t(kernel->cap.pages));
                Task task{kernel,wave_id,whole,static_cast<std::uint32_t>(bin)};
                task.orders.insert(task.orders.end(),orders.begin()+offset,orders.begin()+offset+count);
                task.results.resize(count);
                wave.tasks.push_back(std::move(task));
                offset+=count;
            }
            orders.clear();
        }
        if (wave.tasks.empty()) return;
        if (!pool_) {
            nodus::ThreadPool::Options opts{};
            opts.thread_count=workers_;
            pool_=std::make_unique<nodus::ThreadPool>(opts);
        }
        running_.push_back(std::move(wave));
        auto& admitted=running_.back();
        std::vector<nodus::ThreadPool::Job> jobs(admitted.tasks.size());
        for (std::size_t i=0;i<jobs.size();++i) {
            jobs[i].fn=&run;
            jobs[i].user=&admitted.tasks[i];
        }
        admitted.submitted=pool_->submit_batch(jobs.data(),static_cast<std::uint32_t>(jobs.size()));
    }

    static void run(const nodus::ThreadPool::Job& job,std::uint32_t) {
        auto& task=*static_cast<Task*>(job.user);
        for (std::size_t i=0;i<task.orders.size();++i) {
            task.results[i]={task.orders[i],task.wave,task.bin_size,0,0,0,task.bin,
                             static_cast<std::uint32_t>(task.orders.size())};
            task.results[i].order.tensor=0;
        }
        try { run_kernel(task); }
        catch (...) {
            // A zero tensor is a failed ticket. Leave each ticket on its original route.
        }
        for (auto& order:task.orders)
            if (order.tensor) nodus_tensor_destroy(order.tensor);
    }

    static void run_kernel(Task& task) {
        const auto began=now_ns();
        const auto& k=*task.kernel;
        const auto cap=k.cap;
        std::vector<std::vector<std::byte>> storage(k.blocks.size());
        std::vector<void*> buffers(k.blocks.size());
        std::array<void*,slot_count> by_slot{};
        for (std::size_t i=0;i<k.blocks.size();++i) {
            storage[i].resize(k.blocks[i].count * sizeof(std::uint64_t));
            buffers[i]=storage[i].data();
            by_slot[k.blocks[i].slot]=buffers[i];
        }
        auto integer=[&](Slot s){return static_cast<std::int64_t*>(by_slot[s]);};
        auto real=[&](Slot s){return static_cast<double*>(by_slot[s]);};
        *integer(height)=cap.height*cap.pages;
        *integer(width)=cap.width;
        *integer(glyph_width)=glyph_w;
        *integer(glyph_height)=glyph_h;
        *integer(ls)=letter_spacing;
        *integer(lines)=line_spacing;
        *real(paper)=1.;
        std::fill_n(real(box),9,1./9.);
        std::fill_n(integer(cols),std::size_t(cap.characters)*cap.pages,-10);
        for (int i=0;i<glyph_pixels;++i) {
            integer(gx)[i]=i%glyph_w;
            integer(gy)[i]=i/glyph_w;
        }
        std::vector<bool> valid(task.orders.size());
        for (std::size_t i=0;i<task.orders.size();++i) {
            auto& order=task.orders[i];
            valid[i]=load(order,order.tensor,cap,static_cast<int>(i),
                integer(indices),integer(cols),integer(rows),integer(xj),integer(yj),
                real(atlas),integer(windows),{real(gradient),real(mask),real(pigment),real(ink)});
            nodus_tensor_destroy(order.tensor);
            order.tensor=0;
        }
        const auto start=now_ns();
        k.call(buffers.data(),nullptr);
        const auto end=now_ns();
        for (std::size_t i=0;i<task.orders.size();++i) {
            auto& reply=task.results[i];
            reply.packing_ns=start-began;
            reply.kernel_begin_ns=start;
            reply.kernel_end_ns=end;
            if (!valid[i]) continue;
            const auto& order=task.orders[i];
            const std::uint64_t shape[]{order.height,order.width};
            const auto token=nodus_tensor_create(NODUS_DTYPE_F64,2,shape);
            if (!token) continue;
            const auto bytes=order.width*sizeof(double);
            bool copied=true;
            for (std::uint32_t y=0;copied && y<order.height;++y)
                copied=nodus_tensor_write(token,y*bytes,real(sheet)+(i*cap.height+y)*cap.width,bytes)==
                    static_cast<std::int64_t>(bytes);
            if (copied) reply.order.tensor=token;
            else nodus_tensor_destroy(token);
        }
    }
    static int reflected(int x, int width) {
        if (width == 1) return 0;
        if (x < 0) return -x;
        return x < width ? x : 2 * width - x - 2;
    }

    static bool load(const Order& order, std::uint64_t handle, const Capacity& cap, int slot,
                     std::int64_t* ids, std::int64_t* cols, std::int64_t* rows,
                     std::int64_t* xj, std::int64_t* yj, double* atlas, std::int64_t* windows,
                     std::array<double*,4> planes) {
        const auto chars = order.characters;
        const auto char_to = slot * cap.characters;
        const auto page = static_cast<std::uint64_t>(order.height) * order.width;
        const auto stride = cap.width;
        const auto base_y = slot * cap.height;
        const auto expected = 5 * chars + type_count * glyph_pixels + 4 * page;
        NodusTensorDesc desc{};
        if (nodus_tensor_describe(handle,&desc) != NODUS_OK || desc.rank != 1 ||
            desc.dtype != NODUS_DTYPE_F64 || desc.element_count != expected) return false;
        std::vector<double> source(expected);
        const auto bytes = expected * sizeof(double);
        if (nodus_tensor_read(handle,0,source.data(),bytes) != static_cast<std::int64_t>(bytes)) return false;
        for (std::uint32_t i = 0; i < 5 * chars; ++i)
            if (!std::isfinite(source[i]) || source[i] != std::floor(source[i]) || std::abs(source[i]) > 32768) return false;
        if (!std::all_of(source.begin() + 5*chars, source.begin() + 5*chars + type_count*glyph_pixels,
                         [](double n) { return n >= 0. && n <= 255. && n == std::floor(n); }) ||
            !std::all_of(source.begin() + 5*chars + type_count*glyph_pixels, source.end(),
                         [](double n) { return n >= 0. && n <= 1.; })) return false;
        for (std::uint32_t i = 0; i < chars; ++i) {
            const auto x = source[chars+i]*(glyph_w+letter_spacing)+source[3*chars+i];
            const auto y = source[2*chars+i]*(glyph_h+line_spacing)+source[4*chars+i];
            if (source[i] < 0 || source[i] >= type_count || x < 0 || y < 0 ||
                x+glyph_w > order.width || y+glyph_h > order.height) return false;
        }
        for (std::uint32_t i = 0; i < chars; ++i) {
            ids[char_to+i] = static_cast<std::int64_t>(source[i]) + slot*type_count;
            cols[char_to+i] = static_cast<std::int64_t>(source[chars+i]);
            rows[char_to+i] = static_cast<std::int64_t>(source[2*chars+i]);
            xj[char_to+i] = static_cast<std::int64_t>(source[3*chars+i]);
            yj[char_to+i] = static_cast<std::int64_t>(source[4*chars+i]) + base_y;
        }
        const auto* first_plane = source.data() + 5*chars + type_count*glyph_pixels;
        std::copy_n(source.data()+5*chars,type_count*glyph_pixels,atlas+slot*type_count*glyph_pixels);
        for (unsigned y = 0; y < order.height; ++y) {
            const auto line = (base_y+y)*stride;
            for (int p = 0; p < 4; ++p)
                std::copy_n(first_plane+p*page+y*order.width,order.width,planes[p]+line);
            for (unsigned x = 0; x < order.width; ++x) {
                auto* window = windows + (line+x)*9;
                for (int dy = -1; dy <= 1; ++dy)
                    for (int dx = -1; dx <= 1; ++dx)
                        *window++ = (base_y+reflected(static_cast<int>(y)+dy,order.height))*stride+
                            reflected(static_cast<int>(x)+dx,order.width);
            }
        }
        return true;
    }

    std::uint32_t clients_{6},workers_{};
    std::vector<std::unique_ptr<Kernel>> kernels_;
    std::vector<std::vector<const Kernel*>> groups_;
    std::vector<std::vector<Order>> queued_;
    std::deque<Wave> running_;
    std::deque<Reply> finished_;
    std::unique_ptr<nodus::ThreadPool> pool_;
};
}

extern "C" NODUS_PLUGIN_EXPORT ITool* NODUS_PLUGIN_FACTORY_NAME(){ return new TensorRouter(); }
extern "C" NODUS_PLUGIN_EXPORT void NODUS_PLUGIN_DESTROY_NAME(ITool* tool){ delete tool; }
extern "C" NODUS_PLUGIN_EXPORT const char* NODUS_PLUGIN_SOURCE_NAME(){ return __FILE__; }
