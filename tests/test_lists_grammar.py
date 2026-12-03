"""These tests are translated from Rust pest's `grammars.rs`.

https://github.com/pest-parser/pest/blob/master/vm/tests/lists.rs.

See LICENSE_PEST.txt
"""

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
    with open("tests/grammars/lists.pest", encoding="utf-8") as fd:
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


def test_item(parser: _Parser) -> None:
    pairs = parser.parse("lists", "- a")
    assert pairs.dump() == [
        {"rule": "item", "span": {"str": "a", "start": 2, "end": 3}, "inner": []},
        {"rule": "EOI", "span": {"str": "", "start": 3, "end": 3}, "inner": []},
    ]


def test_items(parser: _Parser) -> None:
    pairs = parser.parse("lists", "- a\n- b")
    assert pairs.dump() == [
        {"rule": "item", "span": {"str": "a", "start": 2, "end": 3}, "inner": []},
        {"rule": "item", "span": {"str": "b", "start": 6, "end": 7}, "inner": []},
        {"rule": "EOI", "span": {"str": "", "start": 7, "end": 7}, "inner": []},
    ]


def test_children(parser: _Parser) -> None:
    pairs = parser.parse("children", "  - b")
    assert pairs.dump() == [
        {
            "rule": "children",
            "span": {"str": "  - b", "start": 0, "end": 5},
            "inner": [
                {
                    "rule": "item",
                    "span": {"str": "b", "start": 4, "end": 5},
                    "inner": [],
                }
            ],
        }
    ]


def test_nested_item(parser: _Parser) -> None:
    pairs = parser.parse("lists", "- a\n  - b")
    assert pairs.dump() == [
        {"rule": "item", "span": {"str": "a", "start": 2, "end": 3}, "inner": []},
        {
            "rule": "children",
            "span": {"str": "  - b", "start": 4, "end": 9},
            "inner": [
                {
                    "rule": "item",
                    "span": {"str": "b", "start": 8, "end": 9},
                    "inner": [],
                }
            ],
        },
        {"rule": "EOI", "span": {"str": "", "start": 9, "end": 9}, "inner": []},
    ]


def test_nested_items(parser: _Parser) -> None:
    pairs = parser.parse("lists", "- a\n  - b\n  - c")
    assert pairs.dump() == [
        {"rule": "item", "span": {"str": "a", "start": 2, "end": 3}, "inner": []},
        {
            "rule": "children",
            "span": {"str": "  - b\n  - c", "start": 4, "end": 15},
            "inner": [
                {
                    "rule": "item",
                    "span": {"str": "b", "start": 8, "end": 9},
                    "inner": [],
                },
                {
                    "rule": "item",
                    "span": {"str": "c", "start": 14, "end": 15},
                    "inner": [],
                },
            ],
        },
        {"rule": "EOI", "span": {"str": "", "start": 15, "end": 15}, "inner": []},
    ]


def test_nested_two_levels(parser: _Parser) -> None:
    pairs = parser.parse("lists", "- a\n  - b\n    - c")
    assert pairs.dump() == [
        {"rule": "item", "span": {"str": "a", "start": 2, "end": 3}, "inner": []},
        {
            "rule": "children",
            "span": {"str": "  - b\n    - c", "start": 4, "end": 17},
            "inner": [
                {
                    "rule": "item",
                    "span": {"str": "b", "start": 8, "end": 9},
                    "inner": [],
                },
                {
                    "rule": "children",
                    "span": {"str": "    - c", "start": 10, "end": 17},
                    "inner": [
                        {
                            "rule": "item",
                            "span": {"str": "c", "start": 16, "end": 17},
                            "inner": [],
                        }
                    ],
                },
            ],
        },
        {"rule": "EOI", "span": {"str": "", "start": 17, "end": 17}, "inner": []},
    ]


def test_nested_then_not(parser: _Parser) -> None:
    pairs = parser.parse("lists", "- a\n  - b\n- c")
    assert pairs.dump() == [
        {"rule": "item", "span": {"str": "a", "start": 2, "end": 3}, "inner": []},
        {
            "rule": "children",
            "span": {"str": "  - b", "start": 4, "end": 9},
            "inner": [
                {
                    "rule": "item",
                    "span": {"str": "b", "start": 8, "end": 9},
                    "inner": [],
                }
            ],
        },
        {"rule": "item", "span": {"str": "c", "start": 12, "end": 13}, "inner": []},
        {"rule": "EOI", "span": {"str": "", "start": 13, "end": 13}, "inner": []},
    ]
