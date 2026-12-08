import pytest

from pest import Parser

GRAMMAR = """\
expr = {
  SOI ~
  #prefix=(STAR)? ~ #suffix=DOT?
  ~ EOI
}

STAR={"*"}
DOT={"."}"""


@pytest.fixture(params=["optimized", "unoptimized"], scope="module")
def parser(request: pytest.FixtureRequest) -> Parser:
    if request.param == "optimized":
        return Parser.from_grammar(GRAMMAR)
    return Parser.from_grammar(GRAMMAR, optimizer=None)


def test_opt_tag_star(parser: Parser) -> None:
    pairs = parser.parse("expr", "*")
    assert pairs.find_first_tagged("prefix") is not None
    assert pairs.find_first_tagged("suffix") is None


def test_opt_tag_empty(parser: Parser) -> None:
    pairs = parser.parse("expr", "")
    assert pairs.find_first_tagged("prefix") is None
    assert pairs.find_first_tagged("suffix") is None


def test_opt_tag_dot(parser: Parser) -> None:
    pairs = parser.parse("expr", ".")
    assert pairs.find_first_tagged("prefix") is None
    assert pairs.find_first_tagged("suffix") is not None
