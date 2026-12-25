#include <stdint.h>
#include <stdio.h>
#include <windows.h>
static double now(void) { LARGE_INTEGER c, f; QueryPerformanceCounter(&c); QueryPerformanceFrequency(&f); return (double)c.QuadPart / (double)f.QuadPart; }
int main(int argc, char **argv) {
    int64_t out = 0; void *a[1] = { &out }; double t0 = now(), t1, t2, t3; int i;
    HMODULE m = LoadLibraryExA(argv[1], NULL, LOAD_WITH_ALTERED_SEARCH_PATH); t1 = now();
    if (!m) { printf("LoadLibrary error %lu\n", GetLastError()); return 1; }
    int (*f)(void **, size_t) = (int (*)(void **, size_t))GetProcAddress(m, "callout_node__root__packed");
    if (!f) return 2;
    double s = now(); int ok = f(a, 1) == 1 && out == 1; t2 = now();
    for (i = 0; i < 1000000; i++) f(a, 1); t3 = now();
    printf("load_ms=%.3f first_ms=%.3f per_call_ns=%.1f ok=%d\n", (t1 - t0) * 1e3, (t2 - s) * 1e3, (t3 - t2) * 1e3, ok);
    fflush(stdout); return ok ? 0 : 3;
}
