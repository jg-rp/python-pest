#ifndef PEST_COMMON_H
#define PEST_COMMON_H

#include <Python.h>
#include <stdbool.h>
#include <stdint.h>

#define PYPEST_TODO()                                                         \
    do                                                                        \
    {                                                                         \
        PyErr_Format(PyExc_NotImplementedError,                               \
                     "TODO: not implemented (%s:%d)", __FILE__, __LINE__);    \
        return NULL;                                                          \
    } while (0)

#define PYPEST_TODO_I()                                                       \
    do                                                                        \
    {                                                                         \
        PyErr_Format(PyExc_NotImplementedError,                               \
                     "TODO: not implemented (%s:%d)", __FILE__, __LINE__);    \
        return -1;                                                            \
    } while (0)

#define PYPEST_DEBUG_PRINT(obj)                                               \
    do                                                                        \
    {                                                                         \
        PyObject *_repr = PyObject_Repr(obj);                                 \
        if (_repr)                                                            \
        {                                                                     \
            PyObject *_bytes =                                                \
                PyUnicode_AsEncodedString(_repr, "utf-8", "strict");          \
            if (_bytes)                                                       \
            {                                                                 \
                char *_str = PyBytes_AsString(_bytes);                        \
                if (_str)                                                     \
                {                                                             \
                    printf("%s = %s\n", #obj, _str);                          \
                }                                                             \
                Py_DECREF(_bytes);                                            \
            }                                                                 \
            Py_DECREF(_repr);                                                 \
        }                                                                     \
    } while (0)

/// @brief Equivalent to Python's s.startswith(t, i).
/// @return 1 on match, 0 on mismatch, -1 on error with Python exception set.
int PEST_unicode_startswith(PyObject *s, PyObject *t, Py_ssize_t i);

/// @brief Case-insensitive equivalent to Python's s.startswith(t, i).
/// @return 1 on match, 0 on mismatch, -1 on error with Python exception set.
int PEST_unicode_istartswith(PyObject *s, PyObject *t, Py_ssize_t i,
                             PyObject *casefold_name);

#endif
