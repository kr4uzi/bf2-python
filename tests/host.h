/* Exercise BF2-style callbacks, data imports and exception propagation. */
#ifndef BF2_TEST_HOST_H
#define BF2_TEST_HOST_H

#include <Python.h>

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

static int init_host(void)
{
    static PyMethodDef methods[] = {
        {"roundtrip", roundtrip, METH_VARARGS, NULL},
        {NULL, NULL, 0, NULL}
    };
    return Py_InitModule("host", methods) != NULL;
}

static int test_host(void)
{
    return PyRun_SimpleString(
        "import host\n"
        "args = (7, 1.5, 'bf2', None)\n"
        "assert host.roundtrip(*args) == args\n"
        "try: host.roundtrip()\n"
        "except RuntimeError: pass\n"
        "else: raise AssertionError('missing host exception')\n");
}

#endif
