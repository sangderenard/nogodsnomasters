/* Load two node libraries built from the contract in one process. usage: two_nodes A.so A_entry B.so B_entry global|local */
#define _GNU_SOURCE
#include <dlfcn.h>
#include <stdint.h>
#include <stdio.h>
#include <string.h>
static long rss(void) { char l[256]; long kb = 0; FILE *f = fopen("/proc/self/status", "r"); while (fgets(l, sizeof l, f)) if (!strncmp(l, "VmRSS:", 6)) sscanf(l + 6, "%ld", &kb); fclose(f); return kb; }
int main(int c, char **v) {
    int mode = RTLD_LAZY | (!strcmp(v[5], "global") ? RTLD_GLOBAL : RTLD_LOCAL); int64_t out; void *a[1] = { &out }; void *h[2]; int i;
    printf("start rss=%ld kB\n", rss());
    for (i = 0; i < 2; i++) {
        h[i] = dlopen(v[1 + 2 * i], mode); if (!h[i]) { printf("%s\n", dlerror()); return 1; }
        int (*f)(void **, size_t) = (int (*)(void **, size_t))dlsym(h[i], v[2 + 2 * i]);
        out = 0; int ok = f(a, 1); int (*init)(void) = (int (*)(void))dlsym(h[i], "Py_IsInitialized"); Dl_info d = {0};
        if (init) dladdr((void *)init, &d);
        printf("node %d ok=%d out=%ld own Py_IsInitialized=%d in %s rss=%ld kB\n", i + 1, ok, (long)out, init ? init() : -1, d.dli_fname ? d.dli_fname : "none", rss());
    }
    return 0;
}
