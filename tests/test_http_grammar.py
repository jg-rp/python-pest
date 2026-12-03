from typing import Protocol

import pytest

from pest import EitherRule, Interpreter, Pairs, Parser
from pest._generate import tuple_rules


class _Parser(Protocol):
    def parse(self, start_rule: str, text: str) -> Pairs[EitherRule]: ...


@pytest.fixture(
    scope="module",
    params=["unoptimized", "optimized", "generated", "generated optimized"],
)
def parser(request: pytest.FixtureRequest) -> _Parser:
    with open("tests/grammars/http.pest", encoding="utf-8") as fd:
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


def test_method_rule(parser: _Parser) -> None:
    pairs = parser.parse("method", "GET")
    assert pairs.dump() == [
        {"rule": "method", "span": {"str": "GET", "start": 0, "end": 3}, "inner": []}
    ]


def test_uri_rule(parser: _Parser) -> None:
    pairs = parser.parse("uri", "/")
    assert pairs.dump() == [
        {"rule": "uri", "span": {"str": "/", "start": 0, "end": 1}, "inner": []}
    ]


def test_version_rule(parser: _Parser) -> None:
    pairs = parser.parse("version", "1.1")
    assert pairs.dump() == [
        {"rule": "version", "span": {"str": "1.1", "start": 0, "end": 3}, "inner": []}
    ]


def test_header(parser: _Parser) -> None:
    pairs = parser.parse("header", "Connection: keep-alive\n")
    assert pairs.dump() == [
        {
            "rule": "header",
            "span": {"str": "Connection: keep-alive\n", "start": 0, "end": 23},
            "inner": [
                {
                    "rule": "header_name",
                    "span": {"str": "Connection", "start": 0, "end": 10},
                    "inner": [],
                },
                {
                    "rule": "header_value",
                    "span": {"str": "keep-alive", "start": 12, "end": 22},
                    "inner": [],
                },
            ],
        }
    ]


def test_example(parser: _Parser) -> None:
    with open("tests/examples/example.http", encoding="ascii") as fd:
        example = fd.read()

    parser.parse("http", example)
