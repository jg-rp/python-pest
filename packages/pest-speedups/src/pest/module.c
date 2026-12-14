#include "pest/module.h"
#include "pest/interpreter.h"

PEST_module_state *PEST_get_module_state(PyObject *module)
{
    void *state = PyModule_GetState(module);
    if (state == NULL)
    {
        return NULL;
    }

    return (PEST_module_state *)state;
}

static PyObject *interpret(PyObject *self, PyObject *args)
{
    PEST_module_state *state = PEST_get_module_state(self);
    if (state == NULL)
    {
        return NULL;
    }

    // TODO:
    PYPEST_TODO();
}

static int pest_speedups_exec(PyObject *module)
{
    PEST_module_state *state = PEST_get_module_state(module);
    if (state == NULL)
    {
        return -1;
    }

    state->str_casefold = PyUnicode_InternFromString("casefold");
    if (state->str_casefold == NULL)
    {
        return -1;
    }

    // TODO: Py_CLEAR interned strings on error if adding more later.
    return 0;
}

static int pest_speedups_traverse(PyObject *module, visitproc visit, void *arg)
{
    PEST_module_state *state = PEST_get_module_state(module);
    if (state == NULL)
    {
        return -1;
    }

    Py_VISIT(state->str_casefold);
    return 0;
}

static int pest_speedups_clear(PyObject *module)
{
    PEST_module_state *state = PEST_get_module_state(module);
    if (state == NULL)
    {
        return -1;
    }

    Py_CLEAR(state->str_casefold);
    return 0;
}

static int pest_speedups_free(void *module)
{
    pest_speedups_clear((PyObject *)module);
}

static PyModuleDef_Slot pest_speedups_slots[] = {
    {Py_mod_exec, pest_speedups_exec}, {0, NULL}};

static PyMethodDef pest_speedups_methods[] = {
    {"interpret", interpret, METH_VARARGS,
     PyDoc_STR("Parse `text` from `rules`.")},
    {NULL, NULL, 0, NULL}};

static struct PyModuleDef pest_speedups_module = {
    PyModuleDef_HEAD_INIT,
    .m_name = "_pest_speedups",
    .m_doc = "Speedups for Python Pest.",
    .m_size = sizeof(PEST_module_state),
    .m_methods = pest_speedups_methods,
    .m_slots = pest_speedups_slots,
    .m_traverse = pest_speedups_traverse,
    .m_clear = pest_speedups_clear,
    .m_free = pest_speedups_free,
};

PyMODINIT_FUNC PyInit__pest_speedups(void)
{
    return PyModuleDef_Init(&pest_speedups_module);
}
