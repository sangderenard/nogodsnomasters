/* Python-calling form with the same frozen start-up modules: open the shared interpreter beside this library, as the
   adapter does, and hand it the table before the adapter starts it. The adapter then finds it in the global scope. */
#define _GNU_SOURCE
#include <dlfcn.h>
#include <stddef.h>
#include <stdlib.h>
#include <string.h>
#include <wchar.h>
struct _frozen { const char *name; const unsigned char *code; int size; int is_package; int (*get_code)(void); };
extern const struct _frozen turing_measure_table[];
__attribute__((constructor)) static void shared_node_support(void) {
    Dl_info self; char *path, *slash, *full; void *python; const struct _frozen **table;
    void *process = dlopen(NULL, RTLD_NOW);
    if (process != NULL && dlsym(process, "Py_IsInitialized") != NULL) return;
    if (!dladdr((void *)&shared_node_support, &self) || (path = realpath(self.dli_fname, NULL)) == NULL) return;
    slash = strrchr(path, '/'); *slash = '\0'; full = malloc(strlen(path) + 40);
    strcpy(full, path); strcat(full, "/libpython3.12.so.1.0"); python = dlopen(full, RTLD_NOW | RTLD_GLOBAL); free(full);
    if (python == NULL) return;
    table = (const struct _frozen **)dlsym(python, "PyImport_FrozenModules"); if (table != NULL) *table = turing_measure_table;
    ((void (*)(const wchar_t *))dlsym(python, "Py_SetPythonHome"))(((wchar_t *(*)(const char *, size_t *))dlsym(python, "Py_DecodeLocale"))(path, NULL));
}
