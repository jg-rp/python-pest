"""These tests are translated from Rust pest's `grammars.rs`.

https://github.com/pest-parser/pest/blob/master/vm/tests/surround.rs.

See LICENSE_PEST.txt
"""

import pytest

from pest import Parser


@pytest.fixture(params=["optimized", "unoptimized"], scope="module")
def parser(request: pytest.FixtureRequest) -> Parser:
    with open("tests/grammars/surround.pest", encoding="utf-8") as fd:
        grammar = fd.read()

    if request.param == "optimized":
        return Parser.from_grammar(grammar)

    return Parser.from_grammar(grammar, optimizer=None)


def test_item(parser: Parser) -> None:
    pairs = parser.parse("Quote", "(abc)")
    assert pairs.dump() == [
        {
            "rule": "QuoteChars",
            "span": {"str": "abc", "start": 1, "end": 4},
            "inner": [],
        }
    ]
