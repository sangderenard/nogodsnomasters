/* Linked into the static node beside the compiler's own objects (contract_build.py --c-object).
   Three things the static form needs before Nodus's loader (dlopen RTLD_NOW | RTLD_LOCAL) can use it: */
#define _GNU_SOURCE
#include <dlfcn.h>
#include <stddef.h>
#include <stdlib.h>
#include <string.h>
#include <wchar.h>
extern void *PyExc_ImportError; extern void PyErr_SetString(void *, const char *);
extern void Py_SetPythonHome(const wchar_t *); extern wchar_t *Py_DecodeLocale(const char *, size_t *);
extern int Py_IsInitialized(void);
/* 1. Ubuntu's libpython3.12-pic.a refers to SHA-2 objects it does not contain. hashlib uses OpenSSL's _hashlib. */
void *PyInit__sha2(void) { PyErr_SetString(PyExc_ImportError, "_sha2 is not in Ubuntu's static Python archive"); return NULL; }
__attribute__((constructor)) static void static_node_support(void) {
    Dl_info self; char *slash, *directory;
    void *process = dlopen(NULL, RTLD_NOW);
    if (process != NULL && dlsym(process, "Py_IsInitialized") != NULL) return; /* an interpreter is already there */
    if (!dladdr((void *)&static_node_support, &self) || self.dli_fname == NULL) return;
    /* 2. The Turing adapter looks for an interpreter in the process's global scope: put this library there. */
    dlopen(self.dli_fname, RTLD_NOW | RTLD_NOLOAD | RTLD_GLOBAL);
    /* 3. Python's home is this library's own folder, as the adapter sets it for the shared form. */
    directory = realpath(self.dli_fname, NULL); if (directory == NULL) return;
    slash = strrchr(directory, '/'); if (slash != NULL) *slash = '\0';
    Py_SetPythonHome(Py_DecodeLocale(directory, NULL)); free(directory);
}
