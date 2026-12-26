
int main(int argc, char **argv) {
    LARGE_INTEGER f, a, b; double r = 0; long long n = argc > 1 ? atoll(argv[1]) : 0, i;
    QueryPerformanceFrequency(&f);
    QueryPerformanceCounter(&a); perf_thunk(&r); QueryPerformanceCounter(&b);
    printf("first_call_ms=%.3f result=%.6f\n", 1e3 * (double)(b.QuadPart - a.QuadPart) / (double)f.QuadPart, r);
    if (n > 0) {
        QueryPerformanceCounter(&a);
        for (i = 0; i < n; ++i) perf_thunk(&r);
        QueryPerformanceCounter(&b);
        printf("per_call_ns=%.1f over %lld calls\n", 1e9 * (double)(b.QuadPart - a.QuadPart) / (double)f.QuadPart / (double)n, n);
    }
    return r > 0 ? 0 : 2;
}
