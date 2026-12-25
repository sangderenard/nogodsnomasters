/* Host that loads one node library built by the Turing call-out contract and
   times it.  It is a timer for the product, not part of it.
   usage: host NODE.so BATCHES CALLS_PER_BATCH [--report] [--set-home DIR] [--local] [--lazy] [--run PYTHON_CODE]
   build: gcc -O2 host.c -o host -ldl */
#define _GNU_SOURCE
#include <dlfcn.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <time.h>
#include <wchar.h>

static double now(void) {
    struct timespec t; clock_gettime(CLOCK_MONOTONIC, &t);
    return (double)t.tv_sec + (double)t.tv_nsec * 1e-9;
}
static int compare(const void *a, const void *b) {
    double x = *(const double *)a, y = *(const double *)b;
    return x < y ? -1 : x > y;
}
int main(int argc, char **argv) {
    const char *home = NULL, *code = NULL; int report = 0, flags = RTLD_NOW | RTLD_GLOBAL;
    int batches, calls, i, b;
    if (argc < 4) { fprintf(stderr, "usage\n"); return 2; }
    batches = atoi(argv[2]); calls = atoi(argv[3]);
    for (i = 4; i < argc; i++) {
        if (!strcmp(argv[i], "--report")) report = 1;
        else if (!strcmp(argv[i], "--local")) flags = (flags & ~RTLD_GLOBAL) | RTLD_LOCAL;
        else if (!strcmp(argv[i], "--lazy")) flags = (flags & ~RTLD_NOW) | RTLD_LAZY;
        else if (!strcmp(argv[i], "--set-home") && i + 1 < argc) home = argv[++i];
        else if (!strcmp(argv[i], "--run") && i + 1 < argc) code = argv[++i];
    }
    double t0 = now();
    void *node = dlopen(argv[1], flags);
    double t1 = now();
    if (node == NULL) { fprintf(stderr, "dlopen: %s\n", dlerror()); return 1; }
    int (*packed)(void **, size_t) = NULL;
    *(void **)&packed = dlsym(node, "callout_node__root__packed");
    if (packed == NULL) { fprintf(stderr, "no packed entry\n"); return 1; }
    if (home != NULL) {
        void (*set_home)(const wchar_t *) = NULL; wchar_t *(*decode)(const char *, size_t *) = NULL;
        *(void **)&set_home = dlsym(RTLD_DEFAULT, "Py_SetPythonHome");
        *(void **)&decode = dlsym(RTLD_DEFAULT, "Py_DecodeLocale");
        if (set_home == NULL || decode == NULL) { fprintf(stderr, "--set-home: no interpreter in global scope\n"); return 1; }
        set_home(decode(home, NULL));
    }
    int64_t out = 0; void *arguments[1] = { &out };
    double t2 = now();
    int ok = packed(arguments, 1);
    double t3 = now();
    int (*initialized)(void) = NULL;
    *(void **)&initialized = dlsym(RTLD_DEFAULT, "Py_IsInitialized");
    double *per = (double *)malloc(sizeof(double) * (size_t)(batches > 0 ? batches : 1));
    for (b = 0; b < batches; b++) {
        double s = now();
        for (i = 0; i < calls; i++) packed(arguments, 1);
        per[b] = (now() - s) / (double)calls * 1e9;
    }
    qsort(per, (size_t)batches, sizeof(double), compare);
    printf("dlopen_ms=%.3f first_call_ms=%.3f ok=%d out=%lld python_in_global_scope=%d initialized=%d",
           (t1 - t0) * 1e3, (t3 - t2) * 1e3, ok, (long long)out,
           initialized != NULL, initialized != NULL ? initialized() : -1);
    if (batches > 0)
        printf(" per_call_ns_median=%.1f min=%.1f max=%.1f batches=%d calls=%d",
               per[batches / 2], per[0], per[batches - 1], batches, calls);
    printf("\n");
    if (code != NULL) {
        int (*run_code)(const char *) = NULL;
        *(void **)&run_code = dlsym(RTLD_DEFAULT, "PyRun_SimpleString");
        printf("run status=%d\n", run_code != NULL ? run_code(code) : -99); fflush(stdout);
        if (run_code != NULL) run_code("import sys; sys.stdout.flush()");
    }
    if (report) {
        int (*run)(const char *) = NULL; char line[4096]; FILE *maps;
        *(void **)&run = dlsym(RTLD_DEFAULT, "PyRun_SimpleString");
        if (run != NULL)
            run("import sys, os, encodings\n"
                "print('python', sys.version.split()[0])\n"
                "print('prefix', sys.prefix, 'exec_prefix', sys.exec_prefix)\n"
                "print('sys.path', sys.path)\n"
                "print('os from', os.__file__)\n"
                "print('encodings from', encodings.__file__)\n"
                "sys.stdout.flush()\n");
        else printf("PyRun_SimpleString not in global scope\n");
        fflush(stdout);
        maps = fopen("/proc/self/maps", "r");
        while (maps != NULL && fgets(line, sizeof line, maps) != NULL) {
            char *file = strchr(line, '/');
            if (file != NULL && strstr(line, " r-xp ") != NULL
                && (strstr(file, "python") || strstr(file, "callout")))
                printf("mapped: %s", file);
        }
        if (maps != NULL) fclose(maps);
    }
    return ok == 1 && out == 1 ? 0 : 3;
}
