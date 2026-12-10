#include "pest/common.h"

static PyObject *example_add(PyObject *self, PyObject *args)
{
    int a, b;

    if (!PyArg_ParseTuple(args, "ii", &a, &b))
    {
        return NULL;
    }

    return PyLong_FromLong(a * b);
}

static PyMethodDef pest_speedups_methods[] = {
    {"add", example_add, METH_VARARGS, PyDoc_STR("Add two integers.")},
    {NULL, NULL, 0, NULL}};

static struct PyModuleDef pest_speedups_module = {
    PyModuleDef_HEAD_INIT,
    .m_name = "_pest_speedups",
    .m_doc = "Speedups for Python Pest.",
    .m_methods = pest_speedups_methods,
    .m_size = -1,
};

PyMODINIT_FUNC PyInit__pest_speedups(void)
{
    return PyModule_Create(&pest_speedups_module);
}
