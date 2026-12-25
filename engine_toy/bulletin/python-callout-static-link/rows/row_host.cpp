// Timer for Nodus's own nodus::python_row::Interpreter (src/python_row_tool.cpp, unmodified), Linux.
// usage: row_host trivial|bridge|import SOURCE.py CALLS
#include "python_row_tool.h"
#include "tool_api.h"
#include <chrono>
#include <cstdio>
#include <cstdlib>
#include <string>
#include <string_view>
#include <unistd.h>
using Clock = std::chrono::steady_clock;
static double ms(Clock::time_point a, Clock::time_point b) { return std::chrono::duration<double, std::milli>(b - a).count(); }
struct Fields { double left = 4.5, difference = 0; int32_t right = 3; int64_t sum = 0, request = 0, serial = 5, response = 7, completed = 5, reply = 0, done = 0; };
int main(int argc, char** argv) {
    using namespace nodus::python_row;
    const std::string mode = argv[1]; const long long n = std::atoll(argv[3]);
    Descriptor d; std::string e; d.source_path = argv[2]; d.tool_id = "measure." + mode; d.tool_name = mode; d.module_name = "measure_" + mode;
    if (mode == "trivial") {
        d.callable_name = "ordered";
        d.inputs = {Port{"left", PrimitiveType::Float64}, Port{"right", PrimitiveType::Int32}};
        d.outputs = {Port{"difference", PrimitiveType::Float64}, Port{"sum", PrimitiveType::Int64}};
    } else {   // speaktome_bridge.exchange with serial == completed: returns before any request, session or credential
        d.callable_name = "exchange";
        d.inputs = {Port{"request", PrimitiveType::Int64}, Port{"serial", PrimitiveType::Int64}, Port{"response", PrimitiveType::Int64}, Port{"completed", PrimitiveType::Int64}};
        d.outputs = {Port{"reply", PrimitiveType::Int64}, Port{"done", PrimitiveType::Int64}};
    }
    Fields fields; ToolTableObject object{}; object.host = &fields;
    object.field = [](void* host, const char* name, uint64_t* count, const char** storage) -> void* {
        auto& f = *static_cast<Fields*>(host); const std::string_view k(name); *count = 1; *storage = "float64";
        if (k == "left") return &f.left;
        if (k == "difference") return &f.difference;
        *storage = "int32"; if (k == "right") return &f.right;
        *storage = "int64";
        if (k == "sum") return &f.sum;
        if (k == "request") return &f.request;
        if (k == "serial") return &f.serial;
        if (k == "response") return &f.response;
        if (k == "completed") return &f.completed;
        if (k == "reply") return &f.reply;
        if (k == "done") return &f.done;
        return nullptr;
    };
    auto t0 = Clock::now(); Interpreter interpreter(d);
    if (!interpreter.initialize(&e)) { std::printf("initialize: %s\n", e.c_str()); return 3; }
    auto t1 = Clock::now();
    if (interpreter.execute_table(object, &e) != Interpreter::TableResult::Executed) { std::printf("execute: %s\n", e.c_str()); return 4; }
    auto t2 = Clock::now();
    const bool ok = mode == "trivial" ? fields.difference == 1.5 && fields.sum == 7 : fields.reply == 7 && fields.done == 5;
    for (long long i = 0; i < n; ++i) interpreter.execute_table(object, &e);
    auto t3 = Clock::now();
    std::printf("initialize_ms=%.3f first_call_ms=%.3f per_call_ns=%.1f ok=%d\n", ms(t0, t1), ms(t1, t2), ms(t2, t3) * 1e6 / double(n), ok);
    std::fflush(stdout); _exit(ok ? 0 : 5);
}
