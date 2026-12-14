#include "pest/interpreter.h"

static int push_state(PEST_Interpreter *i, PEST_State state);
static PEST_State pop_state(PEST_Interpreter *i);

/// @brief Push pos onto the position history stack.
/// @return -1 on error with an exception set.
static int push_pos(PEST_Interpreter *i, Py_ssize_t pos);

/// @brief Pop a position off the position history stack.
/// @return The popped position, or -1 on error with an exception set.
static int pop_pos(PEST_Interpreter *i);

static int checkpoint(PEST_Interpreter *i);
static int ok(PEST_Interpreter *i);
static int restore(PEST_Interpreter *i);

static PEST_Modifier get_modifier(PyObject *rule);
static PEST_Modifier get_effective_modifier(PEST_Interpreter *i,
                                            PyObject *expr);

/// @brief Lookup expr kind in the parse table and call its parse function.
/// @return 1 if expr matched, 0 if expr did not match, -1 on error with an
/// exception set.
static int parse_expr(PEST_Interpreter *i, PyObject *expr,
                      PyObject *out_pairs);

static int parse_any_expr(PEST_Interpreter *i, PyObject *expr,
                          PyObject *out_pairs);

static int parse_choice_expr(PEST_Interpreter *i, PyObject *expr,
                             PyObject *out_pairs);

static int parse_ci_string_expr(PEST_Interpreter *i, PyObject *expr,
                                PyObject *out_pairs);

static int parse_drop_expr(PEST_Interpreter *i, PyObject *expr,
                           PyObject *out_pairs);

static int parse_eoi_expr(PEST_Interpreter *i, PyObject *expr,
                          PyObject *out_pairs);

static int parse_group_expr(PEST_Interpreter *i, PyObject *expr,
                            PyObject *out_pairs);

static int parse_ident_expr(PEST_Interpreter *i, PyObject *expr,
                            PyObject *out_pairs);

static int parse_negative_predicate_expr(PEST_Interpreter *i, PyObject *expr,
                                         PyObject *out_pairs);

static int parse_optional_expr(PEST_Interpreter *i, PyObject *expr,
                               PyObject *out_pairs);

static int parse_peek_all_expr(PEST_Interpreter *i, PyObject *expr,
                               PyObject *out_pairs);

static int parse_peek_slice_expr(PEST_Interpreter *i, PyObject *expr,
                                 PyObject *out_pairs);

static int parse_peek_expr(PEST_Interpreter *i, PyObject *expr,
                           PyObject *out_pairs);

static int parse_pop_all_expr(PEST_Interpreter *i, PyObject *expr,
                              PyObject *out_pairs);

static int parse_pop_expr(PEST_Interpreter *i, PyObject *expr,
                          PyObject *out_pairs);

static int parse_positive_predicate_expr(PEST_Interpreter *i, PyObject *expr,
                                         PyObject *out_pairs);

static int parse_push_literal_expr(PEST_Interpreter *i, PyObject *expr,
                                   PyObject *out_pairs);

static int parse_push_expr(PEST_Interpreter *i, PyObject *expr,
                           PyObject *out_pairs);

static int parse_range_expr(PEST_Interpreter *i, PyObject *expr,
                            PyObject *out_pairs);

static int parse_regex_expr(PEST_Interpreter *i, PyObject *expr,
                            PyObject *out_pairs);

static int parse_repeat_exact_expr(PEST_Interpreter *i, PyObject *expr,
                                   PyObject *out_pairs);

static int parse_repeat_max_expr(PEST_Interpreter *i, PyObject *expr,
                                 PyObject *out_pairs);

static int parse_repeat_min_max_expr(PEST_Interpreter *i, PyObject *expr,
                                     PyObject *out_pairs);

static int parse_repeat_min_expr(PEST_Interpreter *i, PyObject *expr,
                                 PyObject *out_pairs);

static int parse_repeat_once_expr(PEST_Interpreter *i, PyObject *expr,
                                  PyObject *out_pairs);

static int parse_repeat_expr(PEST_Interpreter *i, PyObject *expr,
                             PyObject *out_pairs);

static int parse_sequence_expr(PEST_Interpreter *i, PyObject *expr,
                               PyObject *out_pairs);

static int parse_skip_until_expr(PEST_Interpreter *i, PyObject *expr,
                                 PyObject *out_pairs);

static int parse_soi_expr(PEST_Interpreter *i, PyObject *expr,
                          PyObject *out_pairs);

static int parse_string_expr(PEST_Interpreter *i, PyObject *expr,
                             PyObject *out_pairs);

static int parse_rule_expr(PEST_Interpreter *i, PyObject *expr,
                           PyObject *out_pairs);

typedef int (*ParseFn)(PEST_Interpreter *i, PyObject *expr,
                       PyObject *out_pairs);

static ParseFn parse_table[] = {
    [PEST_ANY] = parse_any_expr,
    [PEST_CHOICE] = parse_choice_expr,
    [PEST_CI_STRING] = parse_ci_string_expr,
    [PEST_DROP] = parse_drop_expr,
    [PEST_EOI] = parse_eoi_expr,
    [PEST_GROUP] = parse_group_expr,
    [PEST_IDENT] = parse_ident_expr,
    [PEST_NEGATIVE_PREDICATE] = parse_negative_predicate_expr,
    [PEST_OPTIONAL] = parse_optional_expr,
    [PEST_PEEK_ALL] = parse_peek_all_expr,
    [PEST_PEEK_SLICE] = parse_peek_slice_expr,
    [PEST_PEEK] = parse_peek_expr,
    [PEST_POP_ALL] = parse_pop_all_expr,
    [PEST_POP] = parse_pop_expr,
    [PEST_POSITIVE_PREDICATE] = parse_positive_predicate_expr,
    [PEST_PUSH_LITERAL] = parse_push_literal_expr,
    [PEST_PUSH] = parse_push_expr,
    [PEST_RANGE] = parse_range_expr,
    [PEST_REGEX] = parse_regex_expr,
    [PEST_REPEAT_EXACT] = parse_repeat_exact_expr,
    [PEST_REPEAT_MAX] = parse_repeat_max_expr,
    [PEST_REPEAT_MIN_MAX] = parse_repeat_min_max_expr,
    [PEST_REPEAT_MIN] = parse_repeat_min_expr,
    [PEST_REPEAT_ONCE] = parse_repeat_once_expr,
    [PEST_REPEAT] = parse_repeat_expr,
    [PEST_SEQUENCE] = parse_sequence_expr,
    [PEST_SKIP_UNTIL] = parse_skip_until_expr,
    [PEST_SOI] = parse_soi_expr,
    [PEST_STRING] = parse_string_expr,
    [PEST_TUPLE_RULE] = parse_rule_expr,
};

PEST_Interpreter *PEST_Interpreter_new(PEST_module_state *module_state,
                                       PyObject *rules, PyObject *text,
                                       Py_ssize_t start_pos, PyObject *pair)
{
    Py_ssize_t length = PyUnicode_GetLength(text);
    if (length == -1)
    {
        return NULL;
    }

    PEST_Interpreter *interpreter = PyMem_Malloc(sizeof(PEST_Interpreter));
    if (!interpreter)
    {
        PyErr_NoMemory();
        return NULL;
    }

    Py_INCREF(rules);
    Py_INCREF(text);
    Py_INCREF(pair);

    interpreter->module_state = module_state;

    interpreter->rules = rules;
    interpreter->pair = pair;

    interpreter->text = text;
    interpreter->length = length;

    interpreter->pos = start_pos;
    interpreter->pos_stack = NULL;
    interpreter->pos_capacity = 0;
    interpreter->pos_top = 0;

    interpreter->atomic_depth = 0;
    interpreter->neg_pred_depth = 0;

    interpreter->state = NULL;
    interpreter->state_capacity = 0;
    interpreter->state_top = 0;

    return interpreter;
}

void PEST_Interpreter_free(PEST_Interpreter *i)
{
    Py_DECREF(i->rules);
    Py_DECREF(i->text);
    Py_DECREF(i->pair);

    PyMem_Free(i->pos_stack);
    i->pos_stack = NULL;
    i->pos_capacity = 0;
    i->pos_top = 0;
    i->pos = 0;

    i->atomic_depth = 0;
    i->neg_pred_depth = 0;

    PyMem_Free(i->state);
    i->state = NULL;
    i->state_capacity = 0;
    i->state_top = 0;

    PyMem_Free(i);
}

int PEST_Interpreter_parse_rule(PEST_Interpreter *i, PyObject *rule,
                                PyObject *out_pairs)
{
    PyObject *children = NULL;
    PyObject *pair = NULL;
    PyObject *args = NULL;

    PyObject *name = PyTuple_GetItem(rule, 1);
    if (!name)
    {
        return -1;
    }

    PyObject *expr = PyTuple_GetItem(rule, 2);
    if (!expr)
    {
        return -1;
    }

    PEST_Modifier modifier = get_modifier(rule);

    children = PyList_New(0);
    if (!children)
    {
        return -1;
    }

    // TODO: push rule onto rule stack for failure tracking

    Py_ssize_t start = i->pos;
    Py_ssize_t depth = i->atomic_depth;
    int result = -1;

    if (modifier & (PEST_ATOMIC | PEST_COMPOUND) ||
        PyUnicode_CompareWithASCIIString(name, "WHITESPACE") == 0 ||
        PyUnicode_CompareWithASCIIString(name, "COMMENT") == 0)
    {
        i->atomic_depth++;
        result = parse_expr(i, expr, children);
        i->atomic_depth = depth;
    }
    else if (modifier & PEST_NONATOMIC)
    {
        i->atomic_depth = 0;
        result = parse_expr(i, expr, children);
        i->atomic_depth = depth;
    }
    else
    {
        result = parse_expr(i, expr, children);
    }

    // TODO: pop rule from stack

    if (result < 1)
    {
        goto cleanup;
    }

    if (modifier & PEST_SILENT)
    {
        if (PyList_SetSlice(out_pairs, PY_SSIZE_T_MAX, PY_SSIZE_T_MAX,
                            children) == -1)
        {
            result = -1;
        }

        goto cleanup;
    }

    if (modifier & PEST_ATOMIC)
    {
        if (get_effective_modifier(i, expr) & PEST_ATOMIC)
        {
            // Atomic rule silences children
            if (PyList_SetSlice(children, 0, PY_SSIZE_T_MAX, NULL) == -1)
            {
                result = -1;
                goto cleanup;
            }
        }
    }

    // TODO: pop tag and pass as last argument
    args = Py_BuildValue("(O, n, n, O, O, O, O)", i->text, start, i->pos, rule,
                         name, children, Py_NewRef(Py_None));

    if (!args)
    {
        goto cleanup;
    }

    pair = PyObject_CallObject(i->pair, args);
    if (!pair)
    {
        result = -1;
        goto cleanup;
    }

    if (PyList_Append(out_pairs, pair) < 0)
    {
        result = -1;
    }

cleanup:
    Py_XDECREF(children);
    Py_XDECREF(args);
    Py_XDECREF(pair);
    return result;
}

static int parse_expr(PEST_Interpreter *i, PyObject *expr, PyObject *out_pairs)
{
    PyObject *kind_obj = PyTuple_GetItem(expr, 0);
    if (!kind_obj)
    {
        return -1;
    }

    size_t kind = PyLong_AsSize_t(kind_obj);
    if (PyErr_Occurred())
    {
        return -1;
    }

    ParseFn fn = parse_table[kind];

    if (!fn)
    {
        PyErr_SetString(PyExc_RuntimeError, "unknown parser state");
        return -1;
    }

    // TODO: recursion depth tracking

    return fn(i, expr, out_pairs);
}

static PEST_Modifier get_effective_modifier(PEST_Interpreter *i,
                                            PyObject *expr)
{
    PyObject *kind_obj = PyTuple_GetItem(expr, 0);
    if (!kind_obj)
    {
        return 0;
    }

    size_t kind = PyLong_AsSize_t(kind_obj);
    if (PyErr_Occurred())
    {
        return 0;
    }

    PyObject *key;
    PyObject *rule;

    switch (kind)
    {
    case PEST_TUPLE_RULE:
        return get_modifier(expr);
    case PEST_IDENT:
        key = PyTuple_GetItem(expr, 2);
        if (!key)
        {
            return 0;
        }

        rule = PyDict_GetItem(i->rules, key);
        if (!key)
        {
            return 0;
        }

        return get_modifier(rule);
    default:
        return 0;
    }
}

static int push_pos(PEST_Interpreter *i, Py_ssize_t pos)
{
    if (i->pos_top >= i->pos_capacity)
    {
        Py_ssize_t new_size = i->pos_capacity ? i->pos_capacity * 2 : 8;
        Py_ssize_t *new_stack = NULL;

        if (!i->pos_stack)
        {
            new_stack = PyMem_Malloc(sizeof(Py_ssize_t) * new_size);
        }
        else
        {
            new_stack =
                PyMem_Realloc(i->pos_stack, sizeof(Py_ssize_t) * new_size);
        }

        if (!new_stack)
        {
            PyErr_NoMemory();
            return -1;
        }

        i->pos_stack = new_stack;
        i->pos_capacity = new_size;
    }

    i->pos_stack[i->pos_top++] = pos;
    return 0;
}

static int pop_pos(PEST_Interpreter *i)
{
    if (!i->pos_top)
    {
        PyErr_SetString(PyExc_RuntimeError, "pop from empty position stack");
        return -1;
    }

    return i->pos_stack[--i->pos_top];
}

static int checkpoint(PEST_Interpreter *i)
{
    return push_pos(i, i->pos);
}

static int ok(PEST_Interpreter *i)
{
    return pop_pos(i);
}

static int restore(PEST_Interpreter *i)
{
    Py_ssize_t new_pos = pop_pos(i);
    if (new_pos < 0)
    {
        return -1;
    }

    i->pos = new_pos;
    return 1;
}

static PEST_Modifier get_modifier(PyObject *rule)
{
    PyObject *modifier_obj = PyTuple_GetItem(rule, 3);
    if (!modifier_obj)
    {
        return 0;
    }

    size_t modifier = PyLong_AsSize_t(modifier_obj);
    if (PyErr_Occurred())
    {
        return 0;
    }

    return modifier;
}

static int parse_any_expr(PEST_Interpreter *i, PyObject *expr,
                          PyObject *out_pairs)
{
    if (i->pos < i->length)
    {
        return 1;
    }

    return 0;
}

static int parse_choice_expr(PEST_Interpreter *i, PyObject *expr,
                             PyObject *out_pairs)
{
    PyObject *choices = PyTuple_GetItem(expr, 1);
    if (!choices)
    {
        return -1;
    }

    Py_ssize_t n_choices = PyTuple_Size(choices);
    if (!n_choices)
    {
        return -1;
    }

    PyObject *children = PyList_New(0);
    if (!children)
    {
        return -1;
    }

    PyObject *choice;
    int result = -1;

    for (Py_ssize_t i = 0; i <= n_choices; i++)
    {
        choice = PyTuple_GetItem(choices, i);
        if (!choice)
        {
            goto cleanup;
        }

        if (checkpoint(i) < 0)
        {
            goto cleanup;
        }

        int matched = parse_expr(i, choice, children);
        if (matched < 0)
        {
            goto cleanup;
        }

        if (matched == 1)
        {
            if (ok(i) < 0)
            {
                goto cleanup;
            }

            // Extend out_pairs with children.
            if (PyList_SetSlice(out_pairs, PY_SSIZE_T_MAX, PY_SSIZE_T_MAX,
                                children) == -1)
            {
                goto cleanup;
            }

            result = 1;
            goto cleanup;
        }

        if (restore(i) < 0)
        {
            goto cleanup;
        }

        // Clear children.
        if (PyList_SetSlice(children, 0, PY_SSIZE_T_MAX, NULL) == -1)
        {
            goto cleanup;
        }
    }

    result = 0;

cleanup:
    Py_XDECREF(children);
    return result;
}

static int parse_ci_string_expr(PEST_Interpreter *i, PyObject *expr,
                                PyObject *out_pairs)
{
    PyObject *value = PyTuple_GetItem(expr, 1);
    if (!value)
    {
        return -1;
    }

    int matched = PEST_unicode_istartswith(i->text, value, i->pos,
                                           i->module_state->str_casefold);

    if (matched == -1)
    {
        return -1;
    }

    Py_ssize_t length = PyUnicode_GetLength(value);
    if (length < 0)
    {
        return -1;
    }

    if (matched == 0)
    {
        return 0;
    }

    i->pos += length;
    return 1;
}

static int parse_drop_expr(PEST_Interpreter *i, PyObject *expr,
                           PyObject *out_pairs)
{
    // TODO: user stack
    PYPEST_TODO_I();
}

static int parse_eoi_expr(PEST_Interpreter *i, PyObject *expr,
                          PyObject *out_pairs)
{
    return i->pos >= i->length;
}

static int parse_group_expr(PEST_Interpreter *i, PyObject *expr,
                            PyObject *out_pairs)
{
    PyObject *ex = PyTuple_GetItem(expr, 2);
    if (!ex)
    {
        return -1;
    }

    // TODO: with tag

    return parse_expr(i, ex, out_pairs);
}

static int parse_ident_expr(PEST_Interpreter *i, PyObject *expr,
                            PyObject *out_pairs)
{
    PyObject *name = PyTuple_GetItem(expr, 2);
    if (!name)
    {
        return -1;
    }

    // TODO: with tag

    PyObject *rule = PyDict_GetItem(i->rules, name);
    if (rule == NULL)
    {
        PyErr_SetString(PyExc_RuntimeError, "unknown rule");
        return -1;
    }

    return parse_expr(i, rule, out_pairs);
}

static int parse_negative_predicate_expr(PEST_Interpreter *i, PyObject *expr,
                                         PyObject *out_pairs)
{
    PyObject *ex = PyTuple_GetItem(expr, 2);
    if (!ex)
    {
        return -1;
    }

    if (checkpoint(i) < 0)
    {
        return -1;
    }

    PyObject *children = PyList_New(0);
    if (!children)
    {
        return -1;
    }

    int result = -1;

    i->neg_pred_depth += 1;
    int matched = parse_expr(i, ex, children);
    i->neg_pred_depth -= 1;

    if (restore(i) < 0)
    {
        goto cleanup;
    }

    if (matched < 0)
    {
        goto cleanup;
    }

    if (matched == 0)
    {
        result = 1;
    }
    else
    {
        // TODO: record failure
        result = 0;
    }

cleanup:
    Py_XDECREF(children);
    return result;
}

static int parse_optional_expr(PEST_Interpreter *i, PyObject *expr,
                               PyObject *out_pairs)
{
    // TODO:
}