#include <stddef.h>
#include <stdint.h>
#include <stdbool.h>
#include <stdlib.h>
#if defined(_WIN32)
#  define TURING_EXPORT __declspec(dllexport)
#else
#  define TURING_EXPORT __attribute__((visibility("default")))
#endif
extern void callout_node__root(int64_t *);

TURING_EXPORT int callout_node__root__packed(void **arguments, size_t argument_count) {
    if (argument_count != 1) return 0;
    if (argument_count != 0 && arguments == NULL) return 0;
    callout_node__root((int64_t *)arguments[0]);
    return 1;
}

#include <stddef.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#if defined(_WIN32)
#include <windows.h>
#define TURING_PY_EXPORT __declspec(dllexport)
typedef HMODULE TuringPyLibrary;
#define TURING_PY_SYMBOL(name) ((void *)GetProcAddress(turing_python_module, name))
#else
#include <dlfcn.h>
#include <wchar.h>
#define TURING_PY_EXPORT __attribute__((visibility("default")))
typedef void *TuringPyLibrary;
#define TURING_PY_SYMBOL(name) dlsym(turing_python_module, name)
#endif
typedef intptr_t TuringPySsizeT;
typedef struct _object TuringPyObject;
typedef struct {
    void (*Py_Initialize)(void); int (*Py_IsInitialized)(void);
    TuringPyObject *(*PyImport_ImportModule)(const char *);
    TuringPyObject *(*PyObject_GetAttrString)(TuringPyObject *, const char *);
    TuringPyObject *(*PyObject_Call)(TuringPyObject *, TuringPyObject *, TuringPyObject *);
    TuringPyObject *(*PyTuple_New)(size_t);
    int (*PyTuple_SetItem)(TuringPyObject *, size_t, TuringPyObject *);
    TuringPyObject *(*PyDict_New)(void);
    int (*PyDict_SetItemString)(TuringPyObject *, const char *, TuringPyObject *);
    TuringPyObject *(*PyLong_FromLongLong)(long long);
    long long (*PyLong_AsLongLong)(TuringPyObject *);
    TuringPyObject *(*PyFloat_FromDouble)(double);
    double (*PyFloat_AsDouble)(TuringPyObject *);
    TuringPyObject *(*PyBool_FromLong)(long);
    int (*PyObject_IsTrue)(TuringPyObject *);
    TuringPyObject *(*PyBytes_FromStringAndSize)(const char *, size_t);
    const char *(*PyUnicode_AsUTF8AndSize)(TuringPyObject *, TuringPySsizeT *);
    TuringPyObject *(*PyUnicode_FromKindAndData)(int, const void *, TuringPySsizeT);
    void (*Py_DecRef)(TuringPyObject *); void (*Py_IncRef)(TuringPyObject *);
    void (*PyErr_Print)(void);
    int *Py_IsolatedFlag; int *Py_IgnoreEnvironmentFlag;
    int *Py_NoSiteFlag; int *Py_DontWriteBytecodeFlag;
} TuringPythonAPI;
static TuringPythonAPI py = {0};
static TuringPyLibrary turing_python_module = NULL;
static TuringPyObject **turing_python_handles = NULL;
static size_t turing_python_handle_count = 0, turing_python_handle_capacity = 0;
#if !defined(_WIN32)
typedef struct { const char *dli_fname; void *dli_fbase; const char *dli_sname; void *dli_saddr; } TuringDlInfo;
static int turing_python_start(void);
static int turing_python_open(void) {
    void *process = dlopen(NULL, RTLD_NOW);
    int (*address_info)(const void *, TuringDlInfo *) = NULL;
    void (*set_home)(const wchar_t *) = NULL;
    wchar_t *(*decode)(const char *, size_t *) = NULL;
    char *(*real_path)(const char *, char *) = NULL;
    TuringDlInfo self = {0}; const char *slash; size_t directory_length;
    char *located, *path; wchar_t *home;
    if (process != NULL && dlsym(process, "Py_IsInitialized") != NULL) {
        turing_python_module = process; return 1;
    }
    if (process != NULL) {
        *(void **)&address_info = dlsym(process, "dladdr");
        *(void **)&real_path = dlsym(process, "realpath");
    }
    /* glibc names the main program by its argv[0]; a bare name came
       from PATH, and /proc/self/exe is then the file itself. */
    located = (address_info == NULL || real_path == NULL
        || !address_info((const void *)&turing_python_start, &self)
        || self.dli_fname == NULL) ? NULL
        : real_path(strchr(self.dli_fname, '/') != NULL ? self.dli_fname : "/proc/self/exe", NULL);
    if (located == NULL) {
        fprintf(stderr, "private CPython runtime: cannot locate this artifact (dladdr/realpath)\n");
        return 0;
    }
    slash = strrchr(located, '/');
    directory_length = (size_t)(slash - located);
    path = (char *)malloc(directory_length + 22);
    if (path == NULL) { free(located); return 0; }
    memcpy(path, located, directory_length); free(located);
    path[directory_length] = '/'; memcpy(path + directory_length + 1, "libpython3.12.so.1.0", 21);
    turing_python_module = dlopen(path, RTLD_NOW | RTLD_GLOBAL);
    if (turing_python_module == NULL) {
        fprintf(stderr, "private CPython runtime: %s\n", dlerror()); free(path); return 0;
    }
    *(void **)&set_home = dlsym(turing_python_module, "Py_SetPythonHome");
    *(void **)&decode = dlsym(turing_python_module, "Py_DecodeLocale");
    if (set_home == NULL || decode == NULL) {
        fprintf(stderr, "private CPython runtime: %s exports no Py_SetPythonHome\n", path);
        free(path); turing_python_module = NULL; return 0;
    }
    path[directory_length] = '\0'; home = decode(path, NULL); free(path);
    if (home == NULL) { turing_python_module = NULL; return 0; }
    set_home(home); /* CPython keeps this pointer; it lives with the process. */
    return 1;
}
#endif
static int turing_python_start(void) {
    if (turing_python_module == NULL) {
#if defined(_WIN32)
        turing_python_module = LoadLibraryW(L"libpython3.12.so.1.0");
        if (turing_python_module == NULL) return 0;
#else
        if (!turing_python_open()) return 0;
#endif
#define TURING_PY_LOAD(name) *(void **)&py.name = TURING_PY_SYMBOL(#name)
        TURING_PY_LOAD(Py_Initialize); TURING_PY_LOAD(Py_IsInitialized);
        TURING_PY_LOAD(PyImport_ImportModule); TURING_PY_LOAD(PyObject_GetAttrString);
        TURING_PY_LOAD(PyObject_Call); TURING_PY_LOAD(PyTuple_New);
        TURING_PY_LOAD(PyTuple_SetItem); TURING_PY_LOAD(PyLong_FromLongLong);
        TURING_PY_LOAD(PyDict_New); TURING_PY_LOAD(PyDict_SetItemString);
        TURING_PY_LOAD(PyLong_AsLongLong); TURING_PY_LOAD(PyFloat_FromDouble);
        TURING_PY_LOAD(PyFloat_AsDouble); TURING_PY_LOAD(PyBool_FromLong);
        TURING_PY_LOAD(PyObject_IsTrue); TURING_PY_LOAD(PyBytes_FromStringAndSize);
        TURING_PY_LOAD(PyUnicode_AsUTF8AndSize); TURING_PY_LOAD(PyUnicode_FromKindAndData);
        TURING_PY_LOAD(Py_DecRef); TURING_PY_LOAD(Py_IncRef); TURING_PY_LOAD(PyErr_Print);
        TURING_PY_LOAD(Py_IsolatedFlag); TURING_PY_LOAD(Py_IgnoreEnvironmentFlag);
        TURING_PY_LOAD(Py_NoSiteFlag); TURING_PY_LOAD(Py_DontWriteBytecodeFlag);
#undef TURING_PY_LOAD
        if (py.Py_Initialize == NULL || py.Py_IsInitialized == NULL ||
            py.PyImport_ImportModule == NULL || py.PyObject_GetAttrString == NULL ||
            py.PyObject_Call == NULL || py.PyTuple_New == NULL ||
            py.PyTuple_SetItem == NULL || py.PyDict_New == NULL ||
            py.PyDict_SetItemString == NULL || py.Py_DecRef == NULL ||
            py.Py_IncRef == NULL) return 0;
    }
    if (!py.Py_IsInitialized()) {
        if (py.Py_IsolatedFlag != NULL) *py.Py_IsolatedFlag = 1;
        if (py.Py_IgnoreEnvironmentFlag != NULL) *py.Py_IgnoreEnvironmentFlag = 1;
        if (py.Py_NoSiteFlag != NULL) *py.Py_NoSiteFlag = 1;
        if (py.Py_DontWriteBytecodeFlag != NULL) *py.Py_DontWriteBytecodeFlag = 1;
        py.Py_Initialize();
    }
    return py.Py_IsInitialized();
}
static TuringPyObject *turing_python_handle(int64_t handle) {
    if (handle <= 0 || (size_t)handle > turing_python_handle_count) return NULL;
    return turing_python_handles[(size_t)handle - 1];
}
static TuringPyObject *turing_python_resolve(TuringPyObject *root, const char *qualname) {
    TuringPyObject *current = root, *next; const char *start = qualname, *dot;
    char *component; size_t length; py.Py_IncRef(current);
    while (start != NULL && *start != '\0') {
        dot = strchr(start, '.'); length = dot ? (size_t)(dot - start) : strlen(start);
        component = (char *)malloc(length + 1);
        if (component == NULL) { py.Py_DecRef(current); return NULL; }
        memcpy(component, start, length); component[length] = '\0';
        next = py.PyObject_GetAttrString(current, component); free(component);
        py.Py_DecRef(current); if (next == NULL) return NULL; current = next;
        start = dot ? dot + 1 : NULL;
    }
    return current;
}
static int64_t turing_python_retain(TuringPyObject *value) {
    TuringPyObject **grown; size_t capacity;
    if (value == NULL) return 0;
    if (turing_python_handle_count == turing_python_handle_capacity) {
        capacity = turing_python_handle_capacity ? turing_python_handle_capacity * 2 : 64;
        grown = (TuringPyObject **)realloc(turing_python_handles, capacity * sizeof(*grown));
        if (grown == NULL) return 0;
        turing_python_handles = grown; turing_python_handle_capacity = capacity;
    }
    turing_python_handles[turing_python_handle_count++] = value;
    return (int64_t)turing_python_handle_count;
}
static TuringPyObject *turing_python_int(int64_t value) { return py.PyLong_FromLongLong(value); }
static TuringPyObject *turing_python_float(double value) { return py.PyFloat_FromDouble(value); }
static TuringPyObject *turing_python_bool(int value) { return py.PyBool_FromLong(value); }
static TuringPyObject *turing_python_text(const int64_t *data, const int64_t *length) {
    TuringPyObject *value; uint32_t *units; int64_t count, index;
    if (length == NULL || py.PyUnicode_FromKindAndData == NULL) return NULL;
    count = *length;
    if (count < 0 || (count > 0 && data == NULL)) return NULL;
    if ((uint64_t)count > (uint64_t)(SIZE_MAX / sizeof(uint32_t)) || (uint64_t)count > (uint64_t)INTPTR_MAX) return NULL;
    units = (uint32_t *)malloc((size_t)(count > 0 ? count : 1) * sizeof(uint32_t));
    if (units == NULL) return NULL;
    for (index = 0; index < count; ++index) {
        if (data[index] < 0 || data[index] > 0x10FFFF) { free(units); return NULL; }
        units[index] = (uint32_t)data[index];
    }
    value = py.PyUnicode_FromKindAndData(4, units, (TuringPySsizeT)count);
    free(units);
    return value;
}
TURING_PY_EXPORT int64_t turing_cpython_retain_bytes(const uint8_t *data, size_t length) {
    TuringPyObject *value; if (!turing_python_start()) return 0;
    value = py.PyBytes_FromStringAndSize((const char *)data, length);
    return turing_python_retain(value);
}
void turing_external_reference_2f28209685454307f085(double *result) {
    TuringPyObject *module = NULL, *callable = NULL, *args = NULL, *kwargs = NULL;
    TuringPyObject *item = NULL, *returned = NULL;
    if (!turing_python_start()) goto failed;
    module = py.PyImport_ImportModule("time");
    if (module != NULL) callable = turing_python_resolve(module, "perf_counter");
    args = py.PyTuple_New(0);
    if (module == NULL || callable == NULL || args == NULL) goto failed;
    returned = py.PyObject_Call(callable, args, kwargs);
    if (returned == NULL) goto failed;
    *result = py.PyFloat_AsDouble(returned);
    if (returned != NULL) py.Py_DecRef(returned);
    if (kwargs != NULL) py.Py_DecRef(kwargs);
    py.Py_DecRef(args); py.Py_DecRef(callable); py.Py_DecRef(module);
    return;
failed:
    if (py.PyErr_Print != NULL) py.PyErr_Print();
    if (returned != NULL) py.Py_DecRef(returned);
    if (args != NULL) py.Py_DecRef(args);
    if (kwargs != NULL) py.Py_DecRef(kwargs);
    if (callable != NULL) py.Py_DecRef(callable);
    if (module != NULL) py.Py_DecRef(module);
    *result = 0;
}
