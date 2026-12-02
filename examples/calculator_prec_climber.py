"""An example precedence climbing parser and evaluator for arithmetic expressions.

The grammar is copied from the pest book with the addition of `ident`. See
LICENSE_PEST.txt.

https://pest.rs/book/precedence.html
"""

from collections.abc import Callable
from dataclasses import dataclass
from enum import IntEnum, StrEnum
from math import factorial
from operator import add, mul, neg, sub

from pest import Pair, Pairs, Parser, Rule, Stream

GRAMMAR = r"""
WHITESPACE   =  _{ " " | "\t" | NEWLINE }
  
program      =   { SOI ~ expr ~ EOI }
  expr       =   { prefix* ~ primary ~ postfix* ~ (infix ~ prefix* ~ primary ~ postfix* )* }
    infix    =  _{ add | sub | mul | div | pow }
      add    =   { "+" } // Addition
      sub    =   { "-" } // Subtraction
      mul    =   { "*" } // Multiplication
      div    =   { "/" } // Division
      pow    =   { "^" } // Exponentiation
    prefix   =  _{ neg }
      neg    =   { "-" } // Negation
    postfix  =  _{ fac }
      fac    =   { "!" } // Factorial
    primary  =  _{ ident | int | "(" ~ expr ~ ")" }
      int    =  @{ (ASCII_NONZERO_DIGIT ~ ASCII_DIGIT+ | ASCII_DIGIT) }
      ident  =  @{ ASCII_ALPHA+ }
"""

PARSER = Parser.from_grammar(GRAMMAR, optimize=True)

type Expression = VarExpr | IntExpr | PrefixExpr | InfixExpr | PostfixExpr


class Rules(StrEnum):
    """Grammar rules."""

    EOI = "EOI"
    WHITESPACE = "WHITESPACE"
    PROGRAM = "program"
    EXPR = "expr"
    ADD_SUB = "add_sub"
    ADD_OP = "add_op"
    ADD = "add"
    SUB = "sub"
    MUL_DIV = "mul_div"
    MUL_OP = "mul_op"
    MUL = "mul"
    DIV = "div"
    POW_EXPR = "pow_expr"
    POW_OP = "pow_op"
    POW = "pow"
    PREFIX = "prefix"
    NEG = "neg"
    POSTFIX = "postfix"
    FAC = "fac"
    PRIMARY = "primary"
    INT = "int"
    IDENT = "ident"


class Precedence(IntEnum):
    """Operator precedence."""

    LOWEST = 1
    ADD = 3
    SUB = 3
    MUL = 4
    DIV = 4
    POW = 5
    FAC = 7
    PRE = 8


PRECEDENCES: dict[str, int] = {
    Rules.ADD: Precedence.ADD,
    Rules.SUB: Precedence.SUB,
    Rules.MUL: Precedence.MUL,
    Rules.DIV: Precedence.DIV,
    Rules.POW: Precedence.POW,
    Rules.FAC: Precedence.FAC,
}

INFIX_OPERATORS = frozenset(
    [
        Rules.ADD,
        Rules.SUB,
        Rules.MUL,
        Rules.DIV,
        Rules.POW,
    ]
)

PREFIX_OPERATORS = frozenset(
    [
        Rules.NEG,
    ]
)

POSTFIX_OPERATORS = frozenset(
    [
        Rules.FAC,
    ]
)


class CalculatorSyntaxError(Exception):
    """Exception raised when there is a syntax error in our calculator grammar."""


@dataclass(slots=True)
class VarExpr:
    value: str

    def evaluate(self, variables: dict[str, int | float]) -> int | float:
        return variables[self.value]


@dataclass(slots=True)
class IntExpr:
    value: int

    def evaluate(self, variables: dict[str, int | float]) -> int | float:
        return self.value


@dataclass(slots=True)
class PrefixExpr:
    op: Callable[[int | float], int | float]
    right: Expression

    def evaluate(self, variables: dict[str, int | float]) -> int | float:
        return self.op(self.right.evaluate(variables))


@dataclass(slots=True)
class InfixExpr:
    op: Callable[[int | float, int | float], int | float]
    left: Expression
    right: Expression

    def evaluate(self, variables: dict[str, int | float]) -> int | float:
        return self.op(self.left.evaluate(variables), self.right.evaluate(variables))


@dataclass(slots=True)
class PostfixExpr:
    op: Callable[[int | float], int | float]
    left: Expression

    def evaluate(self, variables: dict[str, int | float]) -> int | float:
        return self.op(self.left.evaluate(variables))


def parse_program(program: Pairs[Rule]) -> Expression:
    """Entry point for parsing tokens from our calculator grammar.

    Unwraps top-level `program` and `expr` token pairs. For the example
    program `1 + 2`, we expect this token tree structure.

    ```
    [{'rule': 'program',
    'span': {'str': '1 + 2', 'start': 0, 'end': 5},
    'inner': [{'rule': 'expr',
                'span': {'str': '1 + 2', 'start': 0, 'end': 5},
                'inner': [{'rule': 'int',
                            'span': {'str': '1', 'start': 0, 'end': 1},
                            'inner': []},
                        {'rule': 'add',
                            'span': {'str': '+', 'start': 2, 'end': 3},
                            'inner': []},
                        {'rule': 'int',
                            'span': {'str': '2', 'start': 4, 'end': 5},
                            'inner': []}]},
                {'rule': 'EOI',
                'span': {'str': '', 'start': 5, 'end': 5},
                'inner': []}]}]
    ```
    """
    # A successful pest parse with our grammar guarantees root pairs contain
    # exactly one child and that child was parsed with the `program` rule.
    assert len(program) == 1
    assert program[0].name == "program"

    # We unwrap the program token pair and get its child token pairs.
    pairs = program.first().inner()

    # Similarly, our grammar guarantees there's exactly two children for the
    # top-level program. One `expr` and one `EOI`.
    assert len(pairs) == 2  # noqa: PLR2004
    assert pairs[0].name == "expr"
    assert pairs[1].name == "EOI"

    # We only need the inner `expr` child. All these assertions are strictly
    # unnecessary. A `PestParsingError` would have been raised before reaching
    # this function if the input was not valid.
    expr = pairs.first()

    # Finally we pass children of the top-level expression to `parse_expr` as
    # a stream of inner token pairs. A stream lets us step through token pairs
    # and peek ahead if needed.
    return parse_expr(expr.stream())


def parse_expr(pairs: Stream[Rule], precedence: int = Precedence.LOWEST) -> Expression:
    """Parse an expression from a stream of pest Pairs, handling operator precedence.

    This function implements a precedence-climbing parser. It recursively
    parses subexpressions based on the current precedence level.
    """
    pair = pairs.next()

    if pair is None:
        raise CalculatorSyntaxError("unexpected end of expression")

    # Parse the left-hand side (the "prefix" part)
    #
    # If we see a prefix operator (e.g. unary minus), handle that first.
    # Otherwise, parse a primary expression (number or parenthesized expression).
    if pair.name in PREFIX_OPERATORS:
        left: Expression = parse_prefix_expression(pair, pairs)
    else:
        left = parse_primary(pair)

    pair = pairs.next()

    # Handle infix operators (e.g. +, -, *, /, ^)
    #
    # This is the heart of "precedence climbing". Operators of higher precedence
    # trigger deeper recursion. Lower-precedence operators end the current level.
    while pair and pair.name in INFIX_OPERATORS:
        if PRECEDENCES.get(pair.name, Precedence.LOWEST) >= precedence:
            left = parse_infix_expression(pair, pairs, left)
            pair = pairs.next()
        else:
            # Put the pair back so it can be processed by the caller
            pairs.backup()
            return left

    # Handle postfix operators (e.g. factorial)
    #
    # Postfix operators bind *tighter* than infix ones, so we handle them after
    # finishing all infix climbing. Each postfix operator simply wraps the current
    # expression node.
    while pair and pair.name in POSTFIX_OPERATORS:
        left = parse_postfix_expression(pair, left)
        pair = pairs.next()

    if not pair or pair.name == Rules.EOI:
        return left

    raise CalculatorSyntaxError(f"unexpected {pair.text!r}")


def parse_prefix_expression(pair: Pair[Rule], pairs: Stream[Rule]) -> PrefixExpr:
    if pair.name == Rules.NEG:
        return PrefixExpr(neg, parse_expr(pairs, Precedence.PRE))

    raise CalculatorSyntaxError(f"unknown prefix operator {pair.text!r}")


def _floordiv(left: int | float, right: int | float) -> int | float:
    return left // right


def parse_infix_expression(
    op: Pair[Rule], pairs: Stream[Rule], left: Expression
) -> InfixExpr:
    precedence = PRECEDENCES.get(op.name, Precedence.LOWEST)
    right = parse_expr(pairs, precedence)

    match op:
        case Pair(Rules.ADD):
            return InfixExpr(add, left, right)
        case Pair(Rules.SUB):
            return InfixExpr(sub, left, right)
        case Pair(Rules.MUL):
            return InfixExpr(mul, left, right)
        case Pair(Rules.DIV):
            return InfixExpr(_floordiv, left, right)
        case Pair(Rules.POW):
            return InfixExpr(pow, left, right)
        case _:
            raise CalculatorSyntaxError(f"unknown infix operator {op.text!r}")


def parse_postfix_expression(op: Pair[Rule], left: Expression) -> PostfixExpr:
    if op.name == Rules.FAC:
        return PostfixExpr(lambda n: factorial(int(n)), left)

    raise CalculatorSyntaxError(f"unknown postfix operator {op.text!r}")


def parse_primary(pair: Pair[Rule]) -> Expression:
    match pair:
        case Pair(Rules.INT):
            return IntExpr(int(pair.text))
        case Pair(Rules.IDENT):
            return VarExpr(pair.text)
        case Pair(Rules.EXPR):
            return parse_expr(pair.inner().stream())
        case _:
            raise CalculatorSyntaxError(f"unexpected {pair.text!r}")


def parse(expression: str, parser: Parser = PARSER) -> Expression:
    pairs = parser.parse(Rules.PROGRAM, expression)
    return parse_program(pairs)


def evaluate(
    expression: str, variables: dict[str, float | int] | None = None
) -> int | float:
    prog = parse(expression)
    return prog.evaluate(variables or {})


if __name__ == "__main__":
    print(evaluate("1 + 2 + x", {"x": 42}))
