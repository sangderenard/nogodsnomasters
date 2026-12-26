// Scratch measuring harness (not a product): times nodus::python_row::Interpreter as the generated row plugin uses it.
#include "python_row_tool.h"
#include "tool_api.h"
#include <windows.h>
#include <chrono>
#include <cstdio>
#include <cstdlib>
#include <string>
#include <string_view>
using Clock = std::chrono::steady_clock;
static double ms(Clock::time_point a, Clock::time_point b) { return std::chrono::duration<double, std::milli>(b - a).count(); }
struct Fields {
    double step_s = 0.01, peak_speed = 1.0, step_limit_s = 0.02, next_dt_s = 0;
    int64_t reset = 0;
    double left = 4.5, difference = 0; int32_t right = 3; int64_t sum = 0;
};
int main(int argc, char** argv) {
    using namespace nodus::python_row;
    const std::string mode = argc > 1 ? argv[1] : "trivial";
    const long long n = argc > 2 ? std::atoll(argv[2]) : 0;
    Descriptor d; std::string e;
    if (mode == "dt") {
        if (!read_descriptor(argv[3], &d, &e)) { std::printf("descriptor: %s\n", e.c_str()); return 2; }
    } else {
        d.tool_id = "measure.trivial"; d.tool_name = "trivial"; d.source_path = argv[3];
        d.module_name = "measure_trivial_row"; d.callable_name = "ordered";
        d.inputs = {Port{"left", PrimitiveType::Float64}, Port{"right", PrimitiveType::Int32}};
        d.outputs = {Port{"difference", PrimitiveType::Float64}, Port{"sum", PrimitiveType::Int64}};
    }
    Fields fields; ToolTableObject object{}; object.host = &fields;
    object.field = [](void* host, const char* name, uint64_t* count, const char** storage) -> void* {
        auto& f = *static_cast<Fields*>(host); const std::string_view k(name); *count = 1; *storage = "float64";
        if (k == "step_s") return &f.step_s; if (k == "peak_speed") return &f.peak_speed;
        if (k == "step_limit_s") return &f.step_limit_s; if (k == "next_dt_s") return &f.next_dt_s;
        if (k == "left") return &f.left; if (k == "difference") return &f.difference;
        *storage = "int64"; if (k == "reset") return &f.reset; if (k == "sum") return &f.sum;
        *storage = "int32"; if (k == "right") return &f.right; return nullptr;
    };
    auto t0 = Clock::now();
    Interpreter interpreter(d);
    if (!interpreter.initialize(&e)) { std::printf("initialize: %s\n", e.c_str()); return 3; }
    auto t1 = Clock::now();
    if (interpreter.execute_table(object, &e) != Interpreter::TableResult::Executed) { std::printf("execute: %s\n", e.c_str()); return 4; }
    auto t2 = Clock::now();
    std::printf("initialize_ms=%.3f first_call_ms=%.3f out=%g/%g\n", ms(t0, t1), ms(t1, t2), fields.next_dt_s, fields.difference);
    if (n > 0) {
        auto a = Clock::now();
        for (long long i = 0; i < n; ++i) interpreter.execute_table(object, &e);
        auto b = Clock::now();
        std::printf("per_call_ns=%.1f over %lld calls\n", ms(a, b) * 1e6 / double(n), n);
    }
    if (argc > 4) {   // the generated row plugin itself: what one more Python row costs to map
        auto a = Clock::now(); HMODULE m = LoadLibraryA(argv[4]); auto b = Clock::now();
        std::printf("row_plugin_loadlibrary_ms=%.3f ok=%d\n", ms(a, b), m != nullptr);
    }
    std::fflush(stdout);
    TerminateProcess(GetCurrentProcess(), 0);   // the support library owns no interpreter finalization
}
