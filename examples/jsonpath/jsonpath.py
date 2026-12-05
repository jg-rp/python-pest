from __future__ import annotations

from pest import EitherRule, Pair, Parser, PestParsingError

from ._ast import (
    AbsoluteQuery,
    AndExpr,
    BoolExpr,
    ChildSegment,
    DescendantSegment,
    EqExpr,
    Expression,
    FilterSelector,
    FloatExpr,
    FunctionExpr,
    GeExpr,
    GroupExpr,
    GtExpr,
    IndexSelector,
    IntExpr,
    LeExpr,
    LtExpr,
    NameSelector,
    NeExpr,
    NotExpr,
    NullExpr,
    OrExpr,
    RelativeQuery,
    Segment,
    Selector,
    SliceSelector,
    StringExpr,
    WildcardSelector,
)
from ._rule import Rules
from .exceptions import JSONPathError, JSONPathSyntaxError, JSONPathTypeError
from .functions import (
    LOGICAL_TYPE,
    NODES_TYPE,
    VALUE_TYPE,
    Count,
    ExpressionType,
    FunctionExtension,
    Length,
    Match,
    Search,
    Value,
)
from .query import JSONPathQuery
from .unescape import unescape_string

with open("examples/jsonpath/jsonpath.pest") as fd:
    GRAMMAR = fd.read()

PARSER = Parser.from_grammar(GRAMMAR)


class JSONPathParser:
    FUNCTION_EXTENSIONS: dict[str, FunctionExtension] = {
        "count": Count(),
        "length": Length(),
        "match": Match(),
        "search": Search(),
        "value": Value(),
    }

    MAX_INT_INDEX = (2**53) - 1
    MIN_INT_INDEX = -(2**53) + 1

    def __init__(self, parser: Parser = PARSER) -> None:
        self.parser = parser

    def parse(self, query: str) -> JSONPathQuery:
        try:
            segments = self.parser.parse(Rules.JSONPATH, query)
        except PestParsingError as err:
            # TODO: derive better error message from Pest token.
            raise JSONPathSyntaxError(str(err)) from err

        return JSONPathQuery(
            [self.parse_segment(pair) for pair in segments if pair.name != "EOI"]
        )

    def parse_segment(self, segment: Pair[EitherRule]) -> Segment:
        match segment:
            case Pair(Rules.CHILD_SEGMENT, [inner]):
                return ChildSegment(segment, self.parse_segment_inner(inner))

            case Pair(Rules.DESCENDANT_SEGMENT, [inner]):
                return DescendantSegment(segment, self.parse_segment_inner(inner))

            case Pair(Rules.NAME_SEGMENT, [inner]) | Pair(Rules.INDEX_SEGMENT, [inner]):
                return ChildSegment(segment, [self.parse_selector(inner)])

            case _:
                raise JSONPathSyntaxError("expected a segment", segment)

    def parse_segment_inner(self, inner: Pair[EitherRule]) -> list[Selector]:
        match inner:
            case Pair(Rules.BRACKETED_SELECTION, selectors):
                return [self.parse_selector(selector) for selector in selectors]

            case Pair(Rules.WILDCARD_SELECTOR):
                return [WildcardSelector(inner)]

            case Pair(Rules.MEMBER_NAME_SHORTHAND):
                return [NameSelector(inner, inner.text)]

            case _:
                raise JSONPathSyntaxError(
                    "expected a shorthand selector or bracketed selection", inner
                )

    def parse_selector(self, selector: Pair[EitherRule]) -> Selector:
        match selector:
            case Pair(Rules.DOUBLE_QUOTED):
                return NameSelector(
                    selector, unescape_string(selector.text, selector, '"')
                )

            case Pair(Rules.SINGLE_QUOTED):
                return NameSelector(
                    selector, unescape_string(selector.text, selector, "'")
                )

            case Pair(Rules.WILDCARD_SELECTOR):
                return WildcardSelector(selector)

            case Pair(Rules.SLICE_SELECTOR):
                return self.parse_slice_selector(selector)

            case Pair(Rules.INDEX_SELECTOR):
                return IndexSelector(
                    selector, self._i_json_int(selector, str(selector))
                )

            case Pair(Rules.FILTER_SELECTOR, [expression]):
                return FilterSelector(
                    selector,
                    self.parse_logical_or_expression(
                        expression, function_argument=False
                    ),
                )

            case Pair(Rules.MEMBER_NAME_SHORTHAND):
                return NameSelector(selector, str(selector))

            case _:
                raise JSONPathSyntaxError("expected a selector", selector)

    def parse_slice_selector(self, selector: Pair[EitherRule]) -> SliceSelector:
        start: int | None = None
        stop: int | None = None
        step: int | None = None

        for rule in selector:
            match rule.name:
                case Rules.START:
                    start = self._i_json_int(rule, rule.text)
                case Rules.STOP:
                    stop = self._i_json_int(rule, rule.text)
                case Rules.STEP:
                    step = self._i_json_int(rule, rule.text)
                case _:
                    raise JSONPathSyntaxError("expected a slice index", selector)

        return SliceSelector(selector, slice(start, stop, step))

    def parse_logical_or_expression(
        self, expression: Pair[EitherRule], *, function_argument: bool
    ) -> Expression:
        it = iter(expression)
        or_expr: Expression = self.parse_logical_and_expression(
            next(it), function_argument=function_argument
        )
        for expr in it:
            right = self.parse_logical_and_expression(
                expr, function_argument=function_argument
            )
            or_expr = OrExpr(expr, or_expr, right)
        return or_expr

    def parse_logical_and_expression(
        self, expression: Pair[EitherRule], *, function_argument: bool
    ) -> Expression:
        it = iter(expression)
        and_expr: Expression = self.parse_basic_expression(next(it))

        if not function_argument:
            self._raise_for_not_compared(and_expr)

        for expr in it:
            right = self.parse_basic_expression(expr)
            if not function_argument:
                self._raise_for_not_compared(right)
            and_expr = AndExpr(expr, and_expr, right)
        return and_expr

    def parse_basic_expression(self, expression: Pair[EitherRule]) -> Expression:
        match expression:
            case Pair(Rules.PAREN_EXPR, [not_expr, or_expr]):
                expr = self.parse_logical_or_expression(
                    or_expr, function_argument=False
                )
                self._raise_for_not_compared(expr)
                return GroupExpr(expression, NotExpr(not_expr, expr))

            case Pair(Rules.PAREN_EXPR, [or_expr]):
                expr = self.parse_logical_or_expression(
                    or_expr, function_argument=False
                )
                self._raise_for_not_compared(expr)
                return GroupExpr(expression, expr)

            case Pair(Rules.COMPARISON_EXPR):
                return self.parse_comparison_expression(expression)

            case Pair(Rules.TEST_EXPR, [not_expr, test_expr]):
                return NotExpr(
                    not_expr,
                    self.parse_test_expression(test_expr),
                )

            case Pair(Rules.TEST_EXPR, [test_expr]):
                return self.parse_test_expression(test_expr)

            case _:
                raise JSONPathSyntaxError("expected a basic expression", expression)

    def parse_comparison_expression(self, expression: Pair[EitherRule]) -> Expression:
        left, op, right = expression

        match op.text:
            case "==":
                return EqExpr(
                    op, self.parse_comparable(left), self.parse_comparable(right)
                )

            case "!=":
                return NeExpr(
                    op, self.parse_comparable(left), self.parse_comparable(right)
                )

            case "<":
                return LtExpr(
                    op, self.parse_comparable(left), self.parse_comparable(right)
                )

            case "<=":
                return LeExpr(
                    op, self.parse_comparable(left), self.parse_comparable(right)
                )

            case ">":
                return GtExpr(
                    op, self.parse_comparable(left), self.parse_comparable(right)
                )

            case ">=":
                return GeExpr(
                    op, self.parse_comparable(left), self.parse_comparable(right)
                )

            case _:
                raise JSONPathSyntaxError("expected a comparison operator", expression)

    def parse_test_expression(self, expression: Pair[EitherRule]) -> Expression:
        match expression:
            case Pair(Rules.REL_QUERY, segments):
                return RelativeQuery(
                    expression, JSONPathQuery([self.parse_segment(s) for s in segments])
                )
            case Pair(Rules.ROOT_QUERY, segments):
                return AbsoluteQuery(
                    expression, JSONPathQuery([self.parse_segment(s) for s in segments])
                )
            case Pair(Rules.FUNCTION_EXPR, [name, *rest]):
                func = self.FUNCTION_EXTENSIONS[name.text]

                return FunctionExpr(
                    expression,
                    name.text,
                    self._assert_well_typed(
                        name,
                        name.text,
                        func,
                        [self.parse_function_argument(e) for e in rest],
                    ),
                    func,
                )
            case _:
                raise JSONPathSyntaxError("expected a test expression", expression)

    def parse_comparable(self, expression: Pair[EitherRule]) -> Expression:
        match expression:
            case Pair(Rules.NUMBER):
                return self.parse_number(expression)

            case Pair(Rules.DOUBLE_QUOTED):
                return StringExpr(
                    expression, unescape_string(expression.text, expression, '"')
                )

            case Pair(Rules.SINGLE_QUOTED):
                return StringExpr(
                    expression, unescape_string(expression.text, expression, "'")
                )

            case Pair(Rules.TRUE_LITERAL):
                return BoolExpr(expression, value=True)

            case Pair(Rules.FALSE_LITERAL):
                return BoolExpr(expression, value=False)

            case Pair(Rules.NULL):
                return NullExpr(expression)

            case Pair(Rules.REL_SINGULAR_QUERY, inner):
                return RelativeQuery(
                    expression, JSONPathQuery([self.parse_segment(s) for s in inner])
                )

            case Pair(Rules.ABS_SINGULAR_QUERY, inner):
                return AbsoluteQuery(
                    expression, JSONPathQuery([self.parse_segment(s) for s in inner])
                )

            case Pair(Rules.FUNCTION_EXPR, [name, *rest]):
                func = self.FUNCTION_EXTENSIONS[name.text]

                if func.return_type != VALUE_TYPE:
                    raise JSONPathTypeError(f"result of {name} is not comparable", name)

                return FunctionExpr(
                    expression,
                    name.text,
                    self._assert_well_typed(
                        name,
                        name.text,
                        func,
                        [self.parse_function_argument(e) for e in rest],
                    ),
                    func,
                )

            case _:
                raise JSONPathSyntaxError("expected a comparable", expression)

    def parse_number(self, expression: Pair[EitherRule]) -> Expression:
        match expression:
            case Pair(Rules.NUMBER, []):
                return IntExpr(expression, int(expression.text))

            case Pair(Rules.NUMBER, [Pair(Rules.INT)]):
                return IntExpr(expression, int(expression.text))

            case Pair(Rules.NUMBER, [Pair(Rules.INT), Pair(Rules.FRAC)]):
                return FloatExpr(expression, float(expression.text))

            case Pair(
                Rules.NUMBER, [Pair(Rules.INT), Pair(Rules.FRAC), Pair(Rules.EXP)]
            ):
                return FloatExpr(expression, float(expression.text))

            case Pair(Rules.NUMBER, [Pair(Rules.INT), Pair(Rules.EXP)]):
                if "-" in expression.children[-1].text:
                    return FloatExpr(expression, float(expression.text))
                return IntExpr(expression, int(float(expression.text)))

            case _:
                raise JSONPathSyntaxError("expected a number", expression)

    def parse_function_argument(self, expression: Pair[EitherRule]) -> Expression:
        match expression:
            case Pair(Rules.NUMBER):
                return self.parse_number(expression)

            case Pair(Rules.DOUBLE_QUOTED):
                return StringExpr(
                    expression, unescape_string(expression.text, expression, '"')
                )

            case Pair(Rules.SINGLE_QUOTED):
                return StringExpr(
                    expression, unescape_string(expression.text, expression, "'")
                )

            case Pair(Rules.TRUE_LITERAL):
                return BoolExpr(expression, value=True)

            case Pair(Rules.FALSE_LITERAL):
                return BoolExpr(expression, value=False)

            case Pair(Rules.NULL):
                return NullExpr(expression)

            case Pair(Rules.REL_QUERY, inner):
                return RelativeQuery(
                    expression, JSONPathQuery([self.parse_segment(s) for s in inner])
                )

            case Pair(Rules.ROOT_QUERY, inner):
                return AbsoluteQuery(
                    expression, JSONPathQuery([self.parse_segment(s) for s in inner])
                )

            case Pair(Rules.FUNCTION_EXPR, [name, *rest]):
                func = self.FUNCTION_EXTENSIONS[name.text]
                return FunctionExpr(
                    expression,
                    name.text,
                    self._assert_well_typed(
                        name,
                        name.text,
                        func,
                        [self.parse_function_argument(e) for e in rest],
                    ),
                    func,
                )

            case Pair(Rules.LOGICAL_OR_EXPR):
                return self.parse_logical_or_expression(
                    expression, function_argument=True
                )

            case Pair(Rules.LOGICAL_AND_EXPR):
                return self.parse_logical_and_expression(
                    expression, function_argument=True
                )

            case _:
                raise JSONPathSyntaxError("expected a function argument", expression)

    def _i_json_int(self, token: Pair[EitherRule], value: str | float) -> int:
        i = int(value)
        if i < self.MIN_INT_INDEX or i > self.MAX_INT_INDEX:
            raise JSONPathError("index out of range", token)
        return i

    def _assert_well_typed(
        self,
        token: Pair[EitherRule],
        name: str,
        func: FunctionExtension,
        args: list[Expression],
    ) -> list[Expression]:
        # Correct number of arguments?
        if len(args) != len(func.arg_types):
            plural = "" if len(func.arg_types) == 1 else "s"
            raise JSONPathTypeError(
                f"{name}() requires {len(func.arg_types)} argument{plural}", token
            )

        # Argument types
        for idx, typ in enumerate(func.arg_types):
            arg = args[idx]

            if typ == VALUE_TYPE:
                if not self._is_value_type_expression(arg):
                    raise JSONPathTypeError(
                        f"{name}() argument {idx} must be of ValueType",
                        token=token,
                    )

            elif typ == LOGICAL_TYPE:
                if not isinstance(
                    arg,
                    (
                        AbsoluteQuery,
                        RelativeQuery,
                        AndExpr,
                        OrExpr,
                        EqExpr,
                        NeExpr,
                        LeExpr,
                        LtExpr,
                        GeExpr,
                        GtExpr,
                    ),
                ):
                    raise JSONPathTypeError(
                        f"{name}() argument {idx} must be of LogicalType",
                        token=token,
                    )

            elif typ == NODES_TYPE and not (
                isinstance(arg, (AbsoluteQuery, RelativeQuery))
                or self._function_return_type(arg) == NODES_TYPE
            ):
                raise JSONPathTypeError(
                    f"{name}() argument {idx} must be of NodesType",
                    token=token,
                )

        return args

    def _function_return_type(self, expr: Expression) -> ExpressionType | None:
        if not isinstance(expr, FunctionExpr):
            return None

        return expr.func.return_type

    def _is_value_type_expression(self, expr: Expression) -> bool:
        if isinstance(expr, (NullExpr, BoolExpr, StringExpr, IntExpr, FloatExpr)):
            return True

        if (
            isinstance(expr, (AbsoluteQuery, RelativeQuery))
            and expr.query.singular_query()
        ):
            return True

        return self._function_return_type(expr) == VALUE_TYPE

    def _raise_for_not_compared(self, expr: Expression) -> None:
        if isinstance(expr, (NullExpr, BoolExpr, StringExpr, IntExpr, FloatExpr)):
            raise JSONPathTypeError(
                "expression literals must be compared",
                token=expr.token,
            )

        if (
            isinstance(expr, FunctionExpr)
            and self._function_return_type(expr) == VALUE_TYPE
        ):
            raise JSONPathTypeError(
                f"result of {expr.name!r} must be compared",
                token=expr.token,
            )
