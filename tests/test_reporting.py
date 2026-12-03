"""These tests are translated from Rust pest's `reporting.rs`.

https://github.com/pest-parser/pest/blob/master/derive/tests/reporting.rs.

See LICENSE_PEST.txt
"""

from typing import Protocol

import pytest

from pest import EitherRule, Interpreter, Pairs, Parser, PestParsingError
from pest._generate import tuple_rules


class _Parser(Protocol):
    def parse(self, start_rule: str, text: str) -> Pairs[EitherRule]: ...


@pytest.fixture(
    scope="module",
    params=["unoptimized", "optimized", "generated", "generated optimized"],
)
def parser(request: pytest.FixtureRequest) -> _Parser:
    with open("tests/grammars/reporting.pest", encoding="utf-8") as fd:
        grammar = fd.read()

    match request.param:
        case "unoptimized":
            return Parser.from_grammar(grammar, optimize=False)

        case "optimized":
            return Parser.from_grammar(grammar, optimize=True)

        case "generated":
            parser_ = Parser.from_grammar(grammar, optimize=False)
            return Interpreter(tuple_rules(parser_.rules))

        case "generated optimized":
            parser_ = Parser.from_grammar(grammar, optimize=True)
            return Interpreter(tuple_rules(parser_.rules))

        case _:
            pass

    pytest.fail(f"unknown fixture param {request.param!r}")


def test_choices(parser: _Parser) -> None:
    with pytest.raises(PestParsingError) as exec_info:
        parser.parse("choices", "x")

    err = exec_info.value
    assert list(err.furthest_expected) == ["a", "b", "c"]
    assert list(err.furthest_unexpected) == []
    assert err.furthest_pos == 0


def test_choice_no_progress(parser: _Parser) -> None:
    with pytest.raises(PestParsingError) as exec_info:
        parser.parse("choices_no_progress", "x")

    err = exec_info.value
    # XXX: we differ from Rust pest here
    assert list(err.furthest_expected) == ["a", "b", "c"]
    assert list(err.furthest_unexpected) == []
    assert err.furthest_pos == 0


def test_choice_a_progress(parser: _Parser) -> None:
    with pytest.raises(PestParsingError) as exec_info:
        parser.parse("choices_a_progress", "a")

    err = exec_info.value
    assert list(err.furthest_expected) == ["a"]
    assert list(err.furthest_unexpected) == []
    assert err.furthest_pos == 1


def test_choice_b_progress(parser: _Parser) -> None:
    with pytest.raises(PestParsingError) as exec_info:
        parser.parse("choices_b_progress", "b")

    err = exec_info.value
    assert list(err.furthest_expected) == ["b"]
    assert list(err.furthest_unexpected) == []
    assert err.furthest_pos == 1


def test_nested(parser: _Parser) -> None:
    with pytest.raises(PestParsingError) as exec_info:
        parser.parse("level1", "x")

    err = exec_info.value
    assert list(err.furthest_expected) == ["a", "b", "c"]
    assert list(err.furthest_unexpected) == []
    assert err.furthest_pos == 0


def test_negative(parser: _Parser) -> None:
    with pytest.raises(PestParsingError) as exec_info:
        parser.parse("negative", "x")

    err = exec_info.value
    assert list(err.furthest_expected) == []
    assert list(err.furthest_unexpected) == ["d"]
    assert err.furthest_pos == 0


def test_negative_match(parser: _Parser) -> None:
    with pytest.raises(PestParsingError) as exec_info:
        parser.parse("negative_match", "x")

    err = exec_info.value
    assert list(err.furthest_expected) == ["b"]
    assert list(err.furthest_unexpected) == []
    assert err.furthest_pos == 0


def test_mixed(parser: _Parser) -> None:
    with pytest.raises(PestParsingError) as exec_info:
        parser.parse("mixed", "x")

    err = exec_info.value
    assert list(err.furthest_expected) == ["a"]
    assert list(err.furthest_unexpected) == ["d"]
    assert err.furthest_pos == 0


def test_mixed_progress(parser: _Parser) -> None:
    with pytest.raises(PestParsingError) as exec_info:
        parser.parse("mixed_progress", "b")

    err = exec_info.value
    assert list(err.furthest_expected) == ["a"]
    assert list(err.furthest_unexpected) == []
    assert err.furthest_pos == 1
