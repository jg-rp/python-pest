from collections.abc import Callable
from functools import partial

import pytest
from pest import Parser, PestParsingError

from examples.calculator_grammar_encoded_prec import (
    GRAMMAR,
    Expression,
    InfixExpr,
    IntExpr,
    PostfixExpr,
    PrefixExpr,
    VarExpr,
)
from examples.calculator_grammar_encoded_prec import (
    parse as parse_,
)


@pytest.fixture(scope="module", params=["optimized", "unoptimized"])
def parse(request: pytest.FixtureRequest) -> Callable[[str], Expression]:
    if request.param == "optimized":
        parser_ = Parser.from_grammar(GRAMMAR)
    else:
        parser_ = Parser.from_grammar(GRAMMAR, optimizer=None)
    return partial(parse_, parser=parser_)


@pytest.mark.parametrize(
    ("source", "expected"),
    [
        ("0", 0),
        ("42", 42),
        ("123", 123),
    ],
)
def test_simple_literals(
    parse: Callable[[str], Expression],
    source: str,
    expected: int,
) -> None:
    expr = parse(source)
    assert isinstance(expr, IntExpr)
    assert expr.evaluate({}) == expected


@pytest.mark.parametrize(
    ("source", "expected"),
    [
        ("1 + 2", 3),
        ("7 - 3", 4),
        ("2 * 3 + 4", 10),
        ("2 + 3 * 4", 14),
        ("10 / 2", 5),
        ("(1 + 2) * 3", 9),
    ],
)
def test_basic_arithmetic(
    parse: Callable[[str], Expression],
    source: str,
    expected: int,
) -> None:
    assert parse(source).evaluate({}) == expected


@pytest.mark.parametrize(
    ("source", "expected"),
    [
        ("-5", -5),
        ("--5", 5),
        ("5!", 120),
        ("3!!", 720),
        ("-(3!)", -6),
    ],
)
def test_prefix_and_postfix(
    parse: Callable[[str], Expression],
    source: str,
    expected: int,
) -> None:
    assert parse(source).evaluate({}) == expected


@pytest.mark.parametrize(
    ("source", "expected"),
    [
        ("2 ^ 3", 8),
        ("2 ^ 3 ^ 2", 512),  # right-associative
        ("2 * 3 ^ 2", 18),
    ],
)
def test_exponentiation_and_precedence(
    parse: Callable[[str], Expression],
    source: str,
    expected: int,
) -> None:
    assert parse(source).evaluate({}) == expected


@pytest.mark.parametrize(
    ("source", "variables", "expected"),
    [
        ("x + y", {"x": 2, "y": 3}, 5),
        ("x * y + 1", {"x": 2, "y": 3}, 7),
        ("(x + 1) * y", {"x": 2, "y": 3}, 9),
        ("n!", {"n": 4}, 24),
        ("n!!", {"n": 3}, 720),
    ],
)
def test_variables_and_factorials(
    parse: Callable[[str], Expression],
    source: str,
    variables: dict[str, int | float],
    expected: int,
) -> None:
    assert parse(source).evaluate(variables) == expected


@pytest.mark.parametrize(
    ("source", "expected_type"),
    [
        ("1 + 2 * 3", InfixExpr),
        ("-x", PrefixExpr),
        ("5!", PostfixExpr),
        ("x", VarExpr),
    ],
)
def test_ast_shapes(
    parse: Callable[[str], Expression],
    source: str,
    expected_type: type[Expression],
) -> None:
    expr = parse(source)
    assert isinstance(expr, expected_type)


@pytest.mark.parametrize(
    ("source", "exc_type"),
    [
        ("1 +", PestParsingError),
        ("1 + * 2", PestParsingError),
        ("x + 1", KeyError),
    ],
)
def test_error_conditions(
    parse: Callable[[str], Expression],
    source: str,
    exc_type: type[Exception],
) -> None:
    with pytest.raises(exc_type):
        parse(source).evaluate({})
