"""Example Pratt parser for a calculator grammar.

The grammar, `./calculator.pest`, was copied from the pest book
(https://pest.rs/book/precedence.html) and modified to support simple
variables.

If running this from the root of the Python pest repo, use
`python -m examples.calculator.pratt`
"""

from math import factorial
from operator import add, floordiv, mul, neg, sub
from typing import ClassVar

from pest import Pair, Parser, PrattParser

from ._ast import Expression, InfixExpr, IntExpr, PostfixExpr, PrefixExpr, VarExpr
from ._rule import Rule

with open("examples/calculator/calculator.pest") as fd:
    PARSER = Parser.from_grammar(fd.read())


class CalculatorSyntaxError(Exception):
    """Exception raised when there is a syntax error in our calculator grammar."""


class CalculatorParser(PrattParser[Expression]):
    """Example Pratt parser for a calculator grammar."""

    PREFIX_OPS: ClassVar[dict[str, int]] = {Rule.NEG: 6}

    POSTFIX_OPS: ClassVar[dict[str, int]] = {Rule.FAC: 7}

    INFIX_OPS: ClassVar[dict[str, tuple[int, bool]]] = {
        Rule.ADD: (3, PrattParser.LEFT_ASSOC),
        Rule.SUB: (3, PrattParser.LEFT_ASSOC),
        Rule.MUL: (4, PrattParser.LEFT_ASSOC),
        Rule.DIV: (4, PrattParser.LEFT_ASSOC),
        Rule.POW: (5, PrattParser.RIGHT_ASSOC),
    }

    PARSER = PARSER

    def parse(self, program: str) -> Expression:
        pairs = self.PARSER.parse(Rule.PROGRAM, program)
        return self.parse_expr(pairs.first().inner().first().stream())

    def parse_primary(self, pair: Pair) -> Expression:
        match pair:
            case Pair(Rule.INT):
                return IntExpr(int(pair.text))
            case Pair(Rule.IDENT):
                return VarExpr(pair.text)
            case Pair(Rule.EXPR):
                return self.parse_expr(pair.stream())
            case _:
                raise CalculatorSyntaxError(f"unexpected {pair.text!r}")

    def parse_prefix(self, op: Pair, rhs: Expression) -> Expression:
        if op.name == Rule.NEG:
            return PrefixExpr(neg, rhs)
        raise CalculatorSyntaxError(f"unknown prefix operator {op.text!r}")

    def parse_postfix(self, lhs: Expression, op: Pair) -> Expression:
        if op.name == Rule.FAC:
            return PostfixExpr(factorial, lhs)
        raise CalculatorSyntaxError(f"unknown postfix operator {op.text!r}")

    def parse_infix(self, lhs: Expression, op: Pair, rhs: Expression) -> Expression:
        match op.name:
            case Rule.ADD:
                return InfixExpr(add, lhs, rhs)
            case Rule.SUB:
                return InfixExpr(sub, lhs, rhs)
            case Rule.MUL:
                return InfixExpr(mul, lhs, rhs)
            case Rule.DIV:
                return InfixExpr(floordiv, lhs, rhs)
            case Rule.POW:
                return InfixExpr(pow, lhs, rhs)
            case _:
                raise CalculatorSyntaxError(f"unknown infix operator {op.text!r}")


def example() -> None:
    parser = CalculatorParser()
    expr = parser.parse("x + y")
    print(expr.evaluate({"x": 4, "y": 5}))  # noqa: T201


if __name__ == "__main__":
    example()
