"""An example Pratt parser and evaluator for arithmetic expressions.

The grammar is copied from the pest book with the addition of `ident`. See
LICENSE_PEST.txt.

https://pest.rs/book/precedence.html
"""

from collections.abc import Callable
from dataclasses import dataclass
from enum import StrEnum
from math import factorial
from operator import add, mul, neg, sub
from typing import ClassVar

from pest import EitherRule, Pair, Parser, PrattParser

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


def _floordiv(left: int | float, right: int | float) -> int | float:
    return left // right


class CalculatorParser(PrattParser[Expression, EitherRule]):
    """Example Pratt parser for a calculator grammar."""

    PREFIX_OPS: ClassVar[dict[str, int]] = {Rules.NEG: 6}

    POSTFIX_OPS: ClassVar[dict[str, int]] = {Rules.FAC: 7}

    INFIX_OPS: ClassVar[dict[str, tuple[int, bool]]] = {
        Rules.ADD: (3, PrattParser.LEFT_ASSOC),
        Rules.SUB: (3, PrattParser.LEFT_ASSOC),
        Rules.MUL: (4, PrattParser.LEFT_ASSOC),
        Rules.DIV: (4, PrattParser.LEFT_ASSOC),
        Rules.POW: (5, PrattParser.RIGHT_ASSOC),
    }

    def __init__(self, parser: Parser = PARSER) -> None:
        super().__init__()
        self.parser = parser

    def parse(self, program: str) -> Expression:
        pairs = self.parser.parse(Rules.PROGRAM, program)
        return self.parse_expr(pairs.first().inner().first().stream())

    def parse_primary(self, pair: Pair[EitherRule]) -> Expression:
        match pair:
            case Pair(Rules.INT):
                return IntExpr(int(pair.text))
            case Pair(Rules.IDENT):
                return VarExpr(pair.text)
            case Pair(Rules.EXPR):
                return self.parse_expr(pair.stream())
            case _:
                raise CalculatorSyntaxError(f"unexpected {pair.text!r}")

    def parse_prefix(self, op: Pair[EitherRule], rhs: Expression) -> Expression:
        if op.name == Rules.NEG:
            return PrefixExpr(neg, rhs)
        raise CalculatorSyntaxError(f"unknown prefix operator {op.text!r}")

    def parse_postfix(self, lhs: Expression, op: Pair[EitherRule]) -> Expression:
        if op.name == Rules.FAC:
            return PostfixExpr(lambda n: factorial(int(n)), lhs)
        raise CalculatorSyntaxError(f"unknown postfix operator {op.text!r}")

    def parse_infix(
        self, lhs: Expression, op: Pair[EitherRule], rhs: Expression
    ) -> Expression:
        match op.name:
            case Rules.ADD:
                return InfixExpr(add, lhs, rhs)
            case Rules.SUB:
                return InfixExpr(sub, lhs, rhs)
            case Rules.MUL:
                return InfixExpr(mul, lhs, rhs)
            case Rules.DIV:
                return InfixExpr(_floordiv, lhs, rhs)
            case Rules.POW:
                return InfixExpr(pow, lhs, rhs)
            case _:
                raise CalculatorSyntaxError(f"unknown infix operator {op.text!r}")


def parse(expression: str, parser: Parser = PARSER) -> Expression:
    return CalculatorParser(parser).parse(expression)


def evaluate(
    expression: str, variables: dict[str, float | int] | None = None
) -> int | float:
    prog = parse(expression)
    return prog.evaluate(variables or {})


if __name__ == "__main__":
    print(evaluate("x + y", {"x": 4, "y": 5}))
