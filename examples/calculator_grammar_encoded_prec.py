"""An example parser and evaluator for arithmetic expressions."""

from collections.abc import Callable
from dataclasses import dataclass
from enum import StrEnum
from math import factorial
from operator import add, mul, neg, sub

from pest import Pair, Pairs, Parser, Rule

GRAMMAR = r"""
// Calculator grammar with operator precedence encoded in the grammar itself.
//
// Precedence (lowest → highest):
//   1. + -      (add_sub)
//   2. * /      (mul_div)
//   3. ^        (pow_expr)
//   4. prefix   (negation)
//   5. postfix  (factorial)
//   6. primary  (numbers, variables, parentheses)

WHITESPACE  = _{ " " | "\t" | NEWLINE }

program     =  { SOI ~ expr ~ EOI }
expr        =  { add_sub }   // top-level expression

add_sub     =  { mul_div ~ (add_op ~ mul_div)* }
add_op      = _{ add | sub }
  add       =  { "+" }
  sub       =  { "-" }

mul_div     =  { pow_expr ~ (mul_op ~ pow_expr)* }
mul_op      = _{ mul | div }
  mul       =  { "*" }
  div       =  { "/" }

pow_expr    =  { prefix ~ (pow_op ~ pow_expr)? } // right-associative
pow_op      = _{ pow }
  pow       =  { "^" }

prefix      =  { (neg)* ~ postfix }
  neg       =  { "-" }

postfix     =  { primary ~ (fac)* }
  fac       =  { "!" }

primary     = _{ int | ident | "(" ~ expr ~ ")" }
  int       = @{ (ASCII_NONZERO_DIGIT ~ ASCII_DIGIT* | "0") }
  ident     = @{ ASCII_ALPHA+ }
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


def parse_program(pairs: Pairs[Rule]) -> Expression:
    return parse_expr(pairs.first().inner().first())


def parse_expr(pair: Pair[Rule]) -> Expression:
    match pair:
        case Pair(Rules.EXPR, [expr]):
            return parse_add_sub(expr)
        case _:
            raise CalculatorSyntaxError(f"expected program, got {pair!r}")


def parse_add_sub(pair: Pair[Rule]) -> Expression:
    match pair:
        case Pair(Rules.ADD_SUB, [first, *rest]):
            left = parse_mul_div(first)
            return parse_add_sub_inner(left, rest)
        case _:
            raise CalculatorSyntaxError(f"unexpected structure in add_sub: {pair!r}")


def parse_add_sub_inner(left: Expression, pairs: list[Pair[Rule]]) -> Expression:
    match pairs:
        case []:
            return left
        case [op, right, *tail]:
            func = add if op.name == "add" else sub
            right_expr = parse_mul_div(right)
            new_left = InfixExpr(func, left, right_expr)
            return parse_add_sub_inner(new_left, tail)
        case _:
            raise CalculatorSyntaxError(f"unexpected remainder in add_sub: {pairs}")


def parse_mul_div(pair: Pair[Rule]) -> Expression:
    match pair:
        case Pair(Rules.MUL_DIV, [first, *rest]):
            left = parse_pow_expr(first)
            return parse_mul_div_inner(left, rest)
        case _:
            raise CalculatorSyntaxError(f"unexpected structure in mul_div: {pair!r}")


def _floordiv(left: int | float, right: int | float) -> int | float:
    return left // right


def parse_mul_div_inner(left: Expression, pairs: list[Pair[Rule]]) -> Expression:
    match pairs:
        case []:
            return left
        case [op, right, *tail]:
            func = mul if op.name == "mul" else _floordiv
            right_expr = parse_pow_expr(right)
            new_left = InfixExpr(func, left, right_expr)
            return parse_mul_div_inner(new_left, tail)
        case _:
            raise CalculatorSyntaxError(f"unexpected remainder in mul_div: {pairs}")


def parse_pow_expr(pair: Pair[Rule]) -> Expression:
    match pair:
        case Pair(Rules.POW_EXPR, [Pair(Rules.PREFIX)]):
            return parse_prefix(pair.inner().first())
        case Pair(Rules.POW_EXPR, [first, *rest]):
            left = parse_prefix(first)
            return parse_pow_expr_inner(left, rest)
        case _:
            raise CalculatorSyntaxError(f"unexpected structure in pow_expr: {pair!r}")


def parse_pow_expr_inner(left: Expression, pairs: list[Pair[Rule]]) -> Expression:
    match pairs:
        case [Pair(Rules.POW), right]:
            right_expr = parse_pow_expr(right)
            return InfixExpr(pow, left, right_expr)

        case [Pair(Rules.POW), right, *tail]:
            right_expr = parse_pow_expr(right)
            expr = InfixExpr(pow, left, right_expr)
            return parse_pow_expr_inner(expr, tail)

        case _:
            raise CalculatorSyntaxError(f"unexpected remainder in pow_expr: {pairs}")


def parse_prefix(pair: Pair[Rule]) -> Expression:
    match pair:
        case Pair(Rules.PREFIX, [Pair(Rules.POSTFIX)]):
            return parse_postfix(pair.inner().first())
        case Pair(Rules.PREFIX, [Pair(Rules.NEG), *rest]):
            expr = parse_prefix_inner(rest)
            return PrefixExpr(neg, expr)
        case _:
            raise CalculatorSyntaxError(f"unexpected structure in prefix: {pair!r}")


def parse_prefix_inner(pairs: list[Pair[Rule]]) -> Expression:
    match pairs:
        case [Pair(Rules.NEG), *rest]:
            expr = parse_prefix_inner(rest)
            return PrefixExpr(neg, expr)
        case [postfix]:
            return parse_postfix(postfix)
        case _:
            raise CalculatorSyntaxError(f"unexpected remainder in prefix: {pairs}")


def parse_postfix(pair: Pair[Rule]) -> Expression:
    match pair:
        case Pair(Rules.POSTFIX, [first, *rest]):
            expr = parse_primary(first)
            return parse_postfix_inner(expr, rest)
        case _:
            raise CalculatorSyntaxError(f"unexpected structure in postfix: {pair!r}")


def parse_postfix_inner(expr: Expression, pairs: list[Pair[Rule]]) -> Expression:
    match pairs:
        case []:
            return expr
        case [Pair(Rules.FAC), *tail]:
            new_expr = PostfixExpr(lambda n: factorial(int(n)), expr)
            return parse_postfix_inner(new_expr, tail)
        case _:
            raise CalculatorSyntaxError(f"unexpected remainder in postfix: {pairs}")


def parse_primary(pair: Pair[Rule]) -> Expression:
    match pair:
        case Pair(Rules.INT):
            return IntExpr(int(pair.text))
        case Pair(Rules.IDENT):
            return VarExpr(pair.text)
        case Pair(Rules.EXPR, [inner]):
            return parse_add_sub(inner)
        case _:
            raise CalculatorSyntaxError(f"unexpected structure in primary: {pair!r}")


def parse(expression: str, parser: Parser = PARSER) -> Expression:
    pairs = parser.parse(Rules.PROGRAM, expression)
    return parse_program(pairs)


def evaluate(
    expression: str, variables: dict[str, float | int] | None = None
) -> int | float:
    prog = parse(expression)
    return prog.evaluate(variables or {})


if __name__ == "__main__":
    print(evaluate("-5 * x", {"x": 42}))
