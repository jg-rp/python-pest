#ifndef PEST_Interpreter_H
#define PEST_Interpreter_H

#include "pest/common.h"
#include "pest/module.h"

typedef enum PEST_State
{
    PEST_ANY = 0,
    PEST_CHOICE,
    PEST_CI_STRING,
    PEST_DROP,
    PEST_EOI,
    PEST_GROUP,
    PEST_IDENT,
    PEST_NEGATIVE_PREDICATE,
    PEST_OPTIONAL,
    PEST_PEEK_ALL,
    PEST_PEEK_SLICE,
    PEST_PEEK,
    PEST_POP_ALL,
    PEST_POP,
    PEST_POSITIVE_PREDICATE,
    PEST_PUSH_LITERAL,
    PEST_PUSH,
    PEST_RANGE,
    PEST_REGEX,
    PEST_REPEAT_EXACT,
    PEST_REPEAT_MAX,
    PEST_REPEAT_MIN_MAX,
    PEST_REPEAT_MIN,
    PEST_REPEAT_ONCE,
    PEST_REPEAT,
    PEST_SEQUENCE,
    PEST_SKIP_UNTIL,
    PEST_SOI,
    PEST_STRING,
    PEST_TUPLE_RULE,
} PEST_State;

typedef enum PEST_Modifier
{
    PEST_SILENT = 2,
    PEST_ATOMIC = 4,
    PEST_COMPOUND = 8,
    PEST_NONATOMIC = 16,
} PEST_Modifier;

typedef struct PEST_Interpreter
{
    PEST_module_state *module_state;

    PyObject *rules; // dict[str, TupleRule]
    PyObject *pair;  // type[Pair]

    PyObject *text;    // source str to parse
    Py_ssize_t length; // length of text

    Py_ssize_t pos; // current index into text
    Py_ssize_t *pos_stack;
    Py_ssize_t pos_capacity;
    Py_ssize_t pos_top;

    Py_ssize_t atomic_depth;
    Py_ssize_t neg_pred_depth;

    PEST_State *state; // stack of interpreter states
    Py_ssize_t state_capacity;
    Py_ssize_t state_top;
} PEST_Interpreter;

/// @brief Allocate and initialize a new PEST_Interpreter.
/// @return The new interpreter, or NULL of failure with an exception set.
PEST_Interpreter *PEST_Interpreter_new(PEST_module_state *module_state,
                                       PyObject *rules, PyObject *text,
                                       Py_ssize_t start_pos, PyObject *pair);

void PEST_Interpreter_free(PEST_Interpreter *i);

/// @param rule TupleRule to start parsing from.
/// @param out_pairs list[Pair[TupleRule]]
/// @return 1 if the rule matched, 0 if the rule did not match,
///   -1 on failure with an exception set.
int PEST_Interpreter_parse_rule(PEST_Interpreter *i, PyObject *rule,
                                PyObject *out_pairs);
#endif
