#ifndef PEST_MODULE_H
#define PEST_MODULE_H

#include "pest/common.h"

typedef struct PEST_module_state
{
    PyObject *str_casefold;
} PEST_module_state;

PEST_module_state *PEST_get_module_state(PyObject *module);

#endif