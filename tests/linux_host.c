/* Build once with 2.3.4 headers, then load each release via its BF2 SONAME. */
#include <Python.h>
#include <stdio.h>
#include <string.h>

static PyObject *roundtrip(PyObject *self, PyObject *args)
{
    static int token;
    PyObject *obj;
    if (args->ob_type != &PyTuple_Type || PyTuple_Size(args) != 4 ||
        PyTuple_GetItem(args, 0)->ob_type != &PyInt_Type ||
        PyTuple_GetItem(args, 1)->ob_type != &PyFloat_Type ||
        PyTuple_GetItem(args, 2)->ob_type != &PyString_Type ||
        PyTuple_GetItem(args, 3) != Py_None) {
        PyErr_SetString(PyExc_RuntimeError, "Unexpected argument types");
        return NULL;
    }
    obj = PyCObject_FromVoidPtr(&token, NULL);
    if (!obj)
        return NULL;
    if (obj->ob_type != &PyCObject_Type || PyCObject_AsVoidPtr(obj) != &token) {
        Py_DECREF(obj);
        PyErr_SetString(PyExc_RuntimeError, "PyCObject conversion failed");
        return NULL;
    }
    Py_DECREF(obj);
    Py_INCREF(args);
    return args;
}

int main(int argc, char **argv)
{
    static PyMethodDef methods[] = {
        {"roundtrip", roundtrip, METH_VARARGS, NULL},
        {NULL, NULL, 0, NULL}
    };
    int failed;
    if (argc != 2 || strncmp(Py_GetVersion(), argv[1], strlen(argv[1])))
        return 1;
    printf("2.3 host loaded %s\n", Py_GetVersion());
    Py_NoSiteFlag = 1;
    Py_VerboseFlag = 0;
    Py_Initialize();
    if (!Py_InitModule("host", methods)) {
        PyErr_Print();
        return 1;
    }
    failed = PyRun_SimpleString(
        "import host, re\n"
        "args = (7, 1.5, 'bf2', None)\n"
        "assert host.roundtrip(*args) == args\n"
        "try: host.roundtrip()\n"
        "except RuntimeError: pass\n"
        "else: raise AssertionError('missing host exception')\n");
    Py_Finalize();
    return failed != 0;
}
