/* Link input for the static form: pull from the static interpreter archive the
   C-API names the Turing adapter resolves by name, and whatever they need.
   Passed to compile_fortran_module_c_shell through native_libraries. */
EXTERN(Py_Initialize Py_IsInitialized PyImport_ImportModule PyObject_GetAttrString
       PyObject_Call PyTuple_New PyTuple_SetItem PyDict_New PyDict_SetItemString
       PyLong_FromLongLong PyLong_AsLongLong PyFloat_FromDouble PyFloat_AsDouble
       PyBool_FromLong PyObject_IsTrue PyBytes_FromStringAndSize
       PyUnicode_AsUTF8AndSize PyUnicode_FromKindAndData Py_DecRef Py_IncRef
       PyErr_Print Py_IsolatedFlag Py_IgnoreEnvironmentFlag Py_NoSiteFlag
       Py_DontWriteBytecodeFlag Py_SetPythonHome Py_DecodeLocale PyRun_SimpleString)
INPUT(/usr/lib/python3.12/config-3.12-x86_64-linux-gnu/libpython3.12-pic.a)
INPUT(-lexpat -lz -lm -ldl)
