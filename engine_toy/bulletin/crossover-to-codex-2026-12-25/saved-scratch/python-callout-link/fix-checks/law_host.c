/* What Nodus's law worker does: load, reset, call the packed entry, take. */
#include <windows.h>
#include <stdint.h>
#include <stdio.h>
int main(int argc, char **argv) {
    HMODULE m = LoadLibraryExA(argv[1], NULL, LOAD_WITH_ALTERED_SEARCH_PATH); int64_t out = -7; void *slots[1] = {&out};
    if (!m) { printf("load failed %lu\n", GetLastError()); return 2; }
    int (*entry)(void **, size_t) = (void *)GetProcAddress(m, argv[2]);
    void (*reset)(void) = (void *)GetProcAddress(m, "turing_validation_error_reset");
    uint32_t (*take)(void) = (void *)GetProcAddress(m, "turing_validation_error_take");
    printf("entry=%d reset=%d take=%d\n", entry != NULL, reset != NULL, take != NULL); if (!entry || !take) return 3;
    for (int i = 0; i < 2; ++i) { reset(); int ok = entry(slots, 1); printf("returned=%d output=%lld fault=%u\n", ok, (long long)out, (unsigned)take()); }
    return 0;
}
