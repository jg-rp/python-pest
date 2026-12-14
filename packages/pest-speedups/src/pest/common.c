#include "pest/common.h"

int PEST_unicode_startswith(PyObject *s, PyObject *t, Py_ssize_t i)
{
    Py_ssize_t result = PyUnicode_Tailmatch(s, t, i, PY_SSIZE_T_MAX, -1);
    if (result == -1)
    {
        return -1;
    }

    return (int)result;
}

int PEST_unicode_istartswith(PyObject *s, PyObject *t, Py_ssize_t i,
                             PyObject *casefold_name)
{
    Py_ssize_t s_len = PyUnicode_GetLength(s);
    if (s_len < 0)
    {
        return -1;
    }

    Py_ssize_t start = i < 0 ? s_len + i : i;
    if (start < 0)
    {
        start = 0;
    }
    if (start > s_len)
    {
        start = s_len;
    }

    PyObject *s_slice;
    PyObject *s_folded;
    PyObject *t_folded;
    Py_ssize_t result = -1;

    s_slice = PyUnicode_Substring(s, start, s_len);
    if (s_slice == NULL)
    {
        goto cleanup;
    }

    s_folded = PyObject_CallMethodObjArgs(s_slice, casefold_name, NULL);
    if (s_folded == NULL)
    {
        goto cleanup;
    }

    t_folded = PyObject_CallMethodObjArgs(t, casefold_name, NULL);
    if (t_folded == NULL)
    {
        goto cleanup;
    }

    result = PyUnicode_Tailmatch(s_folded, t_folded, 0, PY_SSIZE_T_MAX, -1);

cleanup:
    Py_XDECREF(s_slice);
    Py_XDECREF(s_folded);
    Py_XDECREF(t_folded);

    return (int)result;
}
