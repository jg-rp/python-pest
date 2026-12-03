import json

from .._modifiers import modifier_to_str
from . import _ast
from ._ast import TupleExpression


def serialize_expression(expression: TupleExpression) -> str:
    match expression:
        case (_ast.IDENT, tag, name):
            tag_ = f"#{tag}=" if tag else ""
            return f"{tag_}{name}"

        case (_ast.TUPLE_RULE, name, expr, modifier):
            modifier_ = modifier_to_str(modifier)
            return f"{name} = {modifier_}{{ {serialize_expression(expr)} }}"

        case (_ast.CHOICE, expressions):
            return " | ".join(serialize_expression(e) for e in expressions)

        case (_ast.SEQUENCE, expressions):
            return " ~ ".join(serialize_expression(e) for e in expressions)

        case (_ast.GROUP, tag, expr):
            tag_ = f"#{tag}=" if tag else ""
            return f"{tag_}({serialize_expression(expr)})"

        case (_ast.POSITIVE_PREDICATE, tag, expr):
            tag_ = f"#{tag}=" if tag else ""
            return f"{tag_}&{serialize_expression(expr)}"

        case (_ast.NEGATIVE_PREDICATE, tag, expr):
            tag_ = f"#{tag}=" if tag else ""
            return f"{tag_}!{serialize_expression(expr)}"

        case (_ast.OPTIONAL, expr):
            return f"{serialize_expression(expr)}?"

        case (_ast.REPEAT, expr):
            return f"{serialize_expression(expr)}*"

        case (_ast.REPEAT_ONCE, expr):
            return f"{serialize_expression(expr)}+"

        case (_ast.REPEAT_EXACT, expr, n):
            return f"{serialize_expression(expr)}{{{n}}}"

        case (_ast.REPEAT_MIN, expr, n):
            return f"{serialize_expression(expr)}{{{n},}}"

        case (_ast.REPEAT_MAX, expr, n):
            return f"{serialize_expression(expr)}{{,{n}}}"

        case (_ast.REPEAT_MIN_MAX, expr, n, m):
            return f"{serialize_expression(expr)}{{{n},{m}}}"

        case (_ast.PUSH_LITERAL, tag, value):
            tag_ = f"#{tag}=" if tag else ""
            return f"{tag_}PUSH({json.dumps(value)})"

        case (_ast.PUSH, tag, expr):
            tag_ = f"#{tag}=" if tag else ""
            return f"{tag_}PUSH( {serialize_expression(expr)} )"

        case (_ast.PEEK_SLICE, tag, start, stop):
            tag_ = f"#{tag}=" if tag else ""
            return f"{tag_}PEEK[{start or ''}..{stop or ''}]"

        case (_ast.PEEK, tag):
            tag_ = f"#{tag}=" if tag else ""
            return f"{tag_}PEEK"

        case (_ast.PEEK_ALL, tag):
            tag_ = f"#{tag}=" if tag else ""
            return f"{tag_}PEEK_ALL"

        case (_ast.POP, tag):
            tag_ = f"#{tag}=" if tag else ""
            return f"{tag_}POP"

        case (_ast.POP_ALL, tag):
            tag_ = f"#{tag}=" if tag else ""
            return f"{tag_}POP_ALL"

        case (_ast.DROP, tag):
            tag_ = f"#{tag}=" if tag else ""
            return f"{tag_}DROP"

        case (_ast.STRING, value):
            return json.dumps(value)

        case (_ast.CI_STRING, value):
            return f"^{json.dumps(value)}"

        case (_ast.RANGE, tag, start, stop):
            tag_ = f"#{tag}=" if tag else ""
            return f"{tag_}{start!r}..{stop!r}"

        case (_ast.REGEX, pattern):
            return f"`{pattern}`"

        case (
            _ast.SOI,
            _,
        ):
            return "SOI"

        case (_ast.EOI, _):
            return "EOI"

        case (_ast.ANY, _):
            return "ANY"

        case (_ast.SKIP_UNTIL, subs):
            _subs = [repr(s)[1:-1] for s in subs]
            strings = " | ".join(f'"{s}"' for s in _subs)
            return f"(!({strings}) ~ ANY)*"
