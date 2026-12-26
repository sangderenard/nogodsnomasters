/* Scratch measuring harness (not a product): the same call the emitted thunk makes, bound at link time. */
#ifdef PY_STATIC
#define PYDATA extern
#else
#define PYDATA extern __declspec(dllimport)
#endif
typedef struct _object PyObject;
PYDATA int Py_IsolatedFlag, Py_IgnoreEnvironmentFlag, Py_NoSiteFlag, Py_DontWriteBytecodeFlag;
int Py_IsInitialized(void); void Py_Initialize(void);
PyObject *PyImport_ImportModule(const char *); PyObject *PyObject_GetAttrString(PyObject *, const char *);
PyObject *PyTuple_New(long long); PyObject *PyObject_Call(PyObject *, PyObject *, PyObject *);
double PyFloat_AsDouble(PyObject *); void Py_DecRef(PyObject *);
#include <windows.h>
#include <stdio.h>
#include <stdlib.h>
static void perf_thunk(double *result) {
    PyObject *module, *callable, *args, *returned;
    if (!Py_IsInitialized()) {
        Py_IsolatedFlag = 1; Py_IgnoreEnvironmentFlag = 1; Py_NoSiteFlag = 1; Py_DontWriteBytecodeFlag = 1;
        Py_Initialize();
    }
    module = PyImport_ImportModule("time");
    callable = PyObject_GetAttrString(module, "perf_counter");
    args = PyTuple_New(0);
    returned = PyObject_Call(callable, args, NULL);
    *result = PyFloat_AsDouble(returned);
    Py_DecRef(returned); Py_DecRef(args); Py_DecRef(callable); Py_DecRef(module);
}
