"""These tests are translated from Rust pest's `grammars.rs`.

https://github.com/pest-parser/pest/blob/master/vm/tests/grammar.rs.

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
    with open("tests/grammars/grammar.pest", encoding="utf-8") as fd:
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


def test_string_rule(parser: _Parser) -> None:
    pairs = parser.parse("string", "abc")
    assert pairs.dump() == [
        {"rule": "string", "span": {"str": "abc", "start": 0, "end": 3}, "inner": []}
    ]


def test_insensitive_rule(parser: _Parser) -> None:
    pairs = parser.parse("insensitive", "aBC")
    assert pairs.dump() == [
        {
            "rule": "insensitive",
            "span": {"str": "aBC", "start": 0, "end": 3},
            "inner": [],
        }
    ]


def test_range_rule(parser: _Parser) -> None:
    pairs = parser.parse("range", "6")
    assert pairs.dump() == [
        {
            "rule": "range",
            "span": {"str": "6", "start": 0, "end": 1},
            "inner": [],
        }
    ]


def test_ident_rule(parser: _Parser) -> None:
    pairs = parser.parse("ident", "abc")
    assert pairs.dump() == [
        {
            "rule": "ident",
            "span": {"str": "abc", "start": 0, "end": 3},
            "inner": [
                {
                    "rule": "string",
                    "span": {"str": "abc", "start": 0, "end": 3},
                    "inner": [],
                }
            ],
        }
    ]


def test_pos_pred_rule(parser: _Parser) -> None:
    pairs = parser.parse("pos_pred", "abc")
    assert pairs.dump() == [
        {
            "rule": "pos_pred",
            "span": {"str": "", "start": 0, "end": 0},
            "inner": [],
        }
    ]


def test_neg_pred_rule(parser: _Parser) -> None:
    pairs = parser.parse("neg_pred", "")
    assert pairs.dump() == [
        {
            "rule": "neg_pred",
            "span": {"str": "", "start": 0, "end": 0},
            "inner": [],
        }
    ]


def test_double_neg_pred_rule(parser: _Parser) -> None:
    pairs = parser.parse("double_neg_pred", "abc")
    assert pairs.dump() == [
        {
            "rule": "double_neg_pred",
            "span": {"str": "", "start": 0, "end": 0},
            "inner": [],
        }
    ]


def test_sequence_rule(parser: _Parser) -> None:
    pairs = parser.parse("sequence", "abc   abc")
    assert pairs.dump() == [
        {
            "rule": "sequence",
            "span": {"str": "abc   abc", "start": 0, "end": 9},
            "inner": [
                {
                    "rule": "string",
                    "span": {"str": "abc", "start": 0, "end": 3},
                    "inner": [],
                },
                {
                    "rule": "string",
                    "span": {"str": "abc", "start": 6, "end": 9},
                    "inner": [],
                },
            ],
        }
    ]


def test_sequence_compound_rule(parser: _Parser) -> None:
    pairs = parser.parse("sequence_compound", "abcabc")
    assert pairs.dump() == [
        {
            "rule": "sequence_compound",
            "span": {"str": "abcabc", "start": 0, "end": 6},
            "inner": [
                {
                    "rule": "string",
                    "span": {"str": "abc", "start": 0, "end": 3},
                    "inner": [],
                },
                {
                    "rule": "string",
                    "span": {"str": "abc", "start": 3, "end": 6},
                    "inner": [],
                },
            ],
        }
    ]


def test_sequence_atomic_rule(parser: _Parser) -> None:
    pairs = parser.parse("sequence_atomic", "abcabc")
    assert pairs.dump() == [
        {
            "rule": "sequence_atomic",
            "span": {"str": "abcabc", "start": 0, "end": 6},
            "inner": [],
        }
    ]


def test_sequence_non_atomic_rule(parser: _Parser) -> None:
    pairs = parser.parse("sequence_non_atomic", "abc   abc")
    assert pairs.dump() == [
        {
            "rule": "sequence_non_atomic",
            "span": {"str": "abc   abc", "start": 0, "end": 9},
            "inner": [
                {
                    "rule": "sequence",
                    "span": {"str": "abc   abc", "start": 0, "end": 9},
                    "inner": [
                        {
                            "rule": "string",
                            "span": {"str": "abc", "start": 0, "end": 3},
                            "inner": [],
                        },
                        {
                            "rule": "string",
                            "span": {"str": "abc", "start": 6, "end": 9},
                            "inner": [],
                        },
                    ],
                }
            ],
        }
    ]


def test_atomic_space(parser: _Parser) -> None:
    with pytest.raises(PestParsingError):
        parser.parse("sequence_atomic", "abc abc")


def test_sequence_atomic_compound_rule(parser: _Parser) -> None:
    pairs = parser.parse("sequence_atomic_compound", "abcabc")
    assert pairs.dump() == [
        {
            "rule": "sequence_atomic_compound",
            "span": {"str": "abcabc", "start": 0, "end": 6},
            "inner": [
                {
                    "rule": "sequence_compound",
                    "span": {"str": "abcabc", "start": 0, "end": 6},
                    "inner": [
                        {
                            "rule": "string",
                            "span": {"str": "abc", "start": 0, "end": 3},
                            "inner": [],
                        },
                        {
                            "rule": "string",
                            "span": {"str": "abc", "start": 3, "end": 6},
                            "inner": [],
                        },
                    ],
                }
            ],
        }
    ]


def test_sequence_compound_nested_rule(parser: _Parser) -> None:
    pairs = parser.parse("sequence_compound_nested", "abcabc")
    assert pairs.dump() == [
        {
            "rule": "sequence_compound_nested",
            "span": {"str": "abcabc", "start": 0, "end": 6},
            "inner": [
                {
                    "rule": "sequence_nested",
                    "span": {"str": "abcabc", "start": 0, "end": 6},
                    "inner": [
                        {
                            "rule": "string",
                            "span": {"str": "abc", "start": 0, "end": 3},
                            "inner": [],
                        },
                        {
                            "rule": "string",
                            "span": {"str": "abc", "start": 3, "end": 6},
                            "inner": [],
                        },
                    ],
                }
            ],
        }
    ]


def test_sequence_compound_nested_space(parser: _Parser) -> None:
    with pytest.raises(PestParsingError):
        parser.parse("sequence_compound_nested", "abc abc")


def test_choice_string(parser: _Parser) -> None:
    pairs = parser.parse("choice", "abc")
    assert pairs.dump() == [
        {
            "rule": "choice",
            "span": {"str": "abc", "start": 0, "end": 3},
            "inner": [
                {
                    "rule": "string",
                    "span": {"str": "abc", "start": 0, "end": 3},
                    "inner": [],
                }
            ],
        }
    ]


def test_choice_range(parser: _Parser) -> None:
    pairs = parser.parse("choice", "0")
    assert pairs.dump() == [
        {
            "rule": "choice",
            "span": {"str": "0", "start": 0, "end": 1},
            "inner": [
                {
                    "rule": "range",
                    "span": {"str": "0", "start": 0, "end": 1},
                    "inner": [],
                }
            ],
        }
    ]


def test_optional_string(parser: _Parser) -> None:
    pairs = parser.parse("optional", "abc")
    assert pairs.dump() == [
        {
            "rule": "optional",
            "span": {"str": "abc", "start": 0, "end": 3},
            "inner": [
                {
                    "rule": "string",
                    "span": {"str": "abc", "start": 0, "end": 3},
                    "inner": [],
                }
            ],
        }
    ]


def test_optional_empty(parser: _Parser) -> None:
    pairs = parser.parse("optional", "")
    assert pairs.dump() == [
        {"rule": "optional", "span": {"str": "", "start": 0, "end": 0}, "inner": []}
    ]


def test_repeat_empty(parser: _Parser) -> None:
    pairs = parser.parse("repeat", "")
    assert pairs.dump() == [
        {"rule": "repeat", "span": {"str": "", "start": 0, "end": 0}, "inner": []}
    ]


def test_repeat_strings(parser: _Parser) -> None:
    pairs = parser.parse("repeat", "abc   abc")
    assert pairs.dump() == [
        {
            "rule": "repeat",
            "span": {"str": "abc   abc", "start": 0, "end": 9},
            "inner": [
                {
                    "rule": "string",
                    "span": {"str": "abc", "start": 0, "end": 3},
                    "inner": [],
                },
                {
                    "rule": "string",
                    "span": {"str": "abc", "start": 6, "end": 9},
                    "inner": [],
                },
            ],
        }
    ]


def test_repeat_atomic_empty(parser: _Parser) -> None:
    pairs = parser.parse("repeat_atomic", "")
    assert pairs.dump() == [
        {
            "rule": "repeat_atomic",
            "span": {"str": "", "start": 0, "end": 0},
            "inner": [],
        }
    ]


def test_repeat_atomic_strings(parser: _Parser) -> None:
    pairs = parser.parse("repeat_atomic", "abcabc")
    assert pairs.dump() == [
        {
            "rule": "repeat_atomic",
            "span": {"str": "abcabc", "start": 0, "end": 6},
            "inner": [],
        }
    ]


# NOTE: We differ from Rust pest here.
# I think `!parses_to` asserts EOF for every test case.
def test_repeat_atomic_space(parser: _Parser) -> None:
    pairs = parser.parse("repeat_atomic", "abc abc")
    # We match the first `abc` then stop at the space.
    assert pairs.dump() == [
        {
            "rule": "repeat_atomic",
            "span": {"str": "abc", "start": 0, "end": 3},
            "inner": [],
        }
    ]


def test_repeat_once_empty(parser: _Parser) -> None:
    with pytest.raises(PestParsingError):
        parser.parse("repeat_once", "")


def test_repeat_once_strings(parser: _Parser) -> None:
    pairs = parser.parse("repeat_once", "abc   abc")
    assert pairs.dump() == [
        {
            "rule": "repeat_once",
            "span": {"str": "abc   abc", "start": 0, "end": 9},
            "inner": [
                {
                    "rule": "string",
                    "span": {"str": "abc", "start": 0, "end": 3},
                    "inner": [],
                },
                {
                    "rule": "string",
                    "span": {"str": "abc", "start": 6, "end": 9},
                    "inner": [],
                },
            ],
        }
    ]


def test_repeat_once_atomic_empty(parser: _Parser) -> None:
    with pytest.raises(PestParsingError):
        parser.parse("repeat_once_atomic", "")


def test_repeat_once_atomic_strings(parser: _Parser) -> None:
    pairs = parser.parse("repeat_once_atomic", "abcabc")
    assert pairs.dump() == [
        {
            "rule": "repeat_once_atomic",
            "span": {"str": "abcabc", "start": 0, "end": 6},
            "inner": [],
        }
    ]


# NOTE: We differ from Rust pest here.
# I think `!parses_to` asserts EOF for every test case.
def test_repeat_once_atomic_space(parser: _Parser) -> None:
    pairs = parser.parse("repeat_once_atomic", "abc abc")
    assert pairs.dump() == [
        {
            "rule": "repeat_once_atomic",
            "span": {"str": "abc", "start": 0, "end": 3},
            "inner": [],
        }
    ]


def test_repeat_min_max_twice(parser: _Parser) -> None:
    pairs = parser.parse("repeat_min_max", "abc abc")
    assert pairs.dump() == [
        {
            "rule": "repeat_min_max",
            "span": {"str": "abc abc", "start": 0, "end": 7},
            "inner": [
                {
                    "rule": "string",
                    "span": {"str": "abc", "start": 0, "end": 3},
                    "inner": [],
                },
                {
                    "rule": "string",
                    "span": {"str": "abc", "start": 4, "end": 7},
                    "inner": [],
                },
            ],
        }
    ]


def test_repeat_min_max_thrice(parser: _Parser) -> None:
    pairs = parser.parse("repeat_min_max", "abc abc abc")
    assert pairs.dump() == [
        {
            "rule": "repeat_min_max",
            "span": {"str": "abc abc abc", "start": 0, "end": 11},
            "inner": [
                {
                    "rule": "string",
                    "span": {"str": "abc", "start": 0, "end": 3},
                    "inner": [],
                },
                {
                    "rule": "string",
                    "span": {"str": "abc", "start": 4, "end": 7},
                    "inner": [],
                },
                {
                    "rule": "string",
                    "span": {"str": "abc", "start": 8, "end": 11},
                    "inner": [],
                },
            ],
        }
    ]


def test_repeat_min_max_atomic_twice(parser: _Parser) -> None:
    pairs = parser.parse("repeat_min_max_atomic", "abcabc")
    assert pairs.dump() == [
        {
            "rule": "repeat_min_max_atomic",
            "span": {"str": "abcabc", "start": 0, "end": 6},
            "inner": [],
        }
    ]


def test_repeat_min_max_atomic_thrice(parser: _Parser) -> None:
    pairs = parser.parse("repeat_min_max_atomic", "abcabcabc")
    assert pairs.dump() == [
        {
            "rule": "repeat_min_max_atomic",
            "span": {"str": "abcabcabc", "start": 0, "end": 9},
            "inner": [],
        }
    ]


def test_repeat_min_max_atomic_space(parser: _Parser) -> None:
    with pytest.raises(PestParsingError):
        parser.parse("repeat_min_max_atomic", "abc abc")


def test_repeat_exact(parser: _Parser) -> None:
    pairs = parser.parse("repeat_exact", "abc abc")
    assert pairs.dump() == [
        {
            "rule": "repeat_exact",
            "span": {"str": "abc abc", "start": 0, "end": 7},
            "inner": [
                {
                    "rule": "string",
                    "span": {"str": "abc", "start": 0, "end": 3},
                    "inner": [],
                },
                {
                    "rule": "string",
                    "span": {"str": "abc", "start": 4, "end": 7},
                    "inner": [],
                },
            ],
        }
    ]


def test_repeat_min_once(parser: _Parser) -> None:
    with pytest.raises(PestParsingError):
        parser.parse("repeat_min", "abc")


def test_repeat_min_twice(parser: _Parser) -> None:
    pairs = parser.parse("repeat_min", "abc abc")
    assert pairs.dump() == [
        {
            "rule": "repeat_min",
            "span": {"str": "abc abc", "start": 0, "end": 7},
            "inner": [
                {
                    "rule": "string",
                    "span": {"str": "abc", "start": 0, "end": 3},
                    "inner": [],
                },
                {
                    "rule": "string",
                    "span": {"str": "abc", "start": 4, "end": 7},
                    "inner": [],
                },
            ],
        }
    ]


def test_repeat_min_thrice(parser: _Parser) -> None:
    pairs = parser.parse("repeat_min", "abc abc  abc")
    assert pairs.dump() == [
        {
            "rule": "repeat_min",
            "span": {"str": "abc abc  abc", "start": 0, "end": 12},
            "inner": [
                {
                    "rule": "string",
                    "span": {"str": "abc", "start": 0, "end": 3},
                    "inner": [],
                },
                {
                    "rule": "string",
                    "span": {"str": "abc", "start": 4, "end": 7},
                    "inner": [],
                },
                {
                    "rule": "string",
                    "span": {"str": "abc", "start": 9, "end": 12},
                    "inner": [],
                },
            ],
        }
    ]


def test_repeat_min_atomic_once(parser: _Parser) -> None:
    with pytest.raises(PestParsingError):
        parser.parse("repeat_min_atomic", "abc")


def test_repeat_min_atomic_twice(parser: _Parser) -> None:
    pairs = parser.parse("repeat_min_atomic", "abcabc")
    assert pairs.dump() == [
        {
            "rule": "repeat_min_atomic",
            "span": {"str": "abcabc", "start": 0, "end": 6},
            "inner": [],
        }
    ]


def test_repeat_min_atomic_thrice(parser: _Parser) -> None:
    pairs = parser.parse("repeat_min_atomic", "abcabcabc")
    assert pairs.dump() == [
        {
            "rule": "repeat_min_atomic",
            "span": {"str": "abcabcabc", "start": 0, "end": 9},
            "inner": [],
        }
    ]


def test_repeat_min_atomic_space(parser: _Parser) -> None:
    with pytest.raises(PestParsingError):
        parser.parse("repeat_min_atomic", "abc abc")


def test_repeat_max_once(parser: _Parser) -> None:
    pairs = parser.parse("repeat_max", "abc")
    assert pairs.dump() == [
        {
            "rule": "repeat_max",
            "span": {"str": "abc", "start": 0, "end": 3},
            "inner": [
                {
                    "rule": "string",
                    "span": {"str": "abc", "start": 0, "end": 3},
                    "inner": [],
                }
            ],
        }
    ]


def test_repeat_max_twice(parser: _Parser) -> None:
    pairs = parser.parse("repeat_max", "abc abc")
    assert pairs.dump() == [
        {
            "rule": "repeat_max",
            "span": {"str": "abc abc", "start": 0, "end": 7},
            "inner": [
                {
                    "rule": "string",
                    "span": {"str": "abc", "start": 0, "end": 3},
                    "inner": [],
                },
                {
                    "rule": "string",
                    "span": {"str": "abc", "start": 4, "end": 7},
                    "inner": [],
                },
            ],
        }
    ]


# NOTE: typo in Rust `repeat_max_thrice`?
# NOTE: `!parses_to` asserts EOF for every test case. We assert a partial parse.
def test_repeat_max_thrice(parser: _Parser) -> None:
    pairs = parser.parse("repeat_max", "abc abc abc")
    assert pairs.dump() == [
        {
            "rule": "repeat_max",
            "span": {"str": "abc abc", "start": 0, "end": 7},
            "inner": [
                {
                    "rule": "string",
                    "span": {"str": "abc", "start": 0, "end": 3},
                    "inner": [],
                },
                {
                    "rule": "string",
                    "span": {"str": "abc", "start": 4, "end": 7},
                    "inner": [],
                },
            ],
        }
    ]


def test_repeat_max_atomic_once(parser: _Parser) -> None:
    pairs = parser.parse("repeat_max_atomic", "abc")
    assert pairs.dump() == [
        {
            "rule": "repeat_max_atomic",
            "span": {"str": "abc", "start": 0, "end": 3},
            "inner": [],
        }
    ]


def test_repeat_max_atomic_twice(parser: _Parser) -> None:
    pairs = parser.parse("repeat_max_atomic", "abcabc")
    assert pairs.dump() == [
        {
            "rule": "repeat_max_atomic",
            "span": {"str": "abcabc", "start": 0, "end": 6},
            "inner": [],
        }
    ]


# NOTE: `!parses_to` asserts EOF for every test case. We assert a partial parse.
def test_repeat_max_atomic_thrice(parser: _Parser) -> None:
    pairs = parser.parse("repeat_max_atomic", "abcabcabc")
    assert pairs.dump() == [
        {
            "rule": "repeat_max_atomic",
            "span": {"str": "abcabc", "start": 0, "end": 6},
            "inner": [],
        }
    ]


def test_repeat_max_atomic_space(parser: _Parser) -> None:
    pairs = parser.parse("repeat_max_atomic", "abc abc")
    # Not end of input
    assert pairs.dump() == [
        {
            "rule": "repeat_max_atomic",
            "span": {"str": "abc", "start": 0, "end": 3},
            "inner": [],
        }
    ]


def test_repeat_comment(parser: _Parser) -> None:
    pairs = parser.parse("repeat_once", "abc$$$ $$$abc")
    assert pairs.dump() == [
        {
            "rule": "repeat_once",
            "span": {"str": "abc$$$ $$$abc", "start": 0, "end": 13},
            "inner": [
                {
                    "rule": "string",
                    "span": {"str": "abc", "start": 0, "end": 3},
                    "inner": [],
                },
                {
                    "rule": "string",
                    "span": {"str": "abc", "start": 10, "end": 13},
                    "inner": [],
                },
            ],
        }
    ]


def test_soi_at_start(parser: _Parser) -> None:
    pairs = parser.parse("soi_at_start", "abc")
    assert pairs.dump() == [
        {
            "rule": "soi_at_start",
            "span": {"str": "abc", "start": 0, "end": 3},
            "inner": [
                {
                    "rule": "string",
                    "span": {"str": "abc", "start": 0, "end": 3},
                    "inner": [],
                }
            ],
        }
    ]


def test_peek(parser: _Parser) -> None:
    pairs = parser.parse("peek_", "0111")
    assert pairs.dump() == [
        {
            "rule": "peek_",
            "span": {"str": "0111", "start": 0, "end": 4},
            "inner": [
                {
                    "rule": "range",
                    "span": {"str": "0", "start": 0, "end": 1},
                    "inner": [],
                },
                {
                    "rule": "range",
                    "span": {"str": "1", "start": 1, "end": 2},
                    "inner": [],
                },
            ],
        }
    ]


def test_peek_all(parser: _Parser) -> None:
    pairs = parser.parse("peek_all", "0110")
    assert pairs.dump() == [
        {
            "rule": "peek_all",
            "span": {"str": "0110", "start": 0, "end": 4},
            "inner": [
                {
                    "rule": "range",
                    "span": {"str": "0", "start": 0, "end": 1},
                    "inner": [],
                },
                {
                    "rule": "range",
                    "span": {"str": "1", "start": 1, "end": 2},
                    "inner": [],
                },
            ],
        }
    ]


def test_peek_slice_23(parser: _Parser) -> None:
    pairs = parser.parse("peek_slice_23", "0123412")
    assert pairs.dump() == [
        {
            "rule": "peek_slice_23",
            "span": {"str": "0123412", "start": 0, "end": 7},
            "inner": [
                {
                    "rule": "range",
                    "span": {"str": "0", "start": 0, "end": 1},
                    "inner": [],
                },
                {
                    "rule": "range",
                    "span": {"str": "1", "start": 1, "end": 2},
                    "inner": [],
                },
                {
                    "rule": "range",
                    "span": {"str": "2", "start": 2, "end": 3},
                    "inner": [],
                },
                {
                    "rule": "range",
                    "span": {"str": "3", "start": 3, "end": 4},
                    "inner": [],
                },
                {
                    "rule": "range",
                    "span": {"str": "4", "start": 4, "end": 5},
                    "inner": [],
                },
            ],
        }
    ]


def test_pop(parser: _Parser) -> None:
    pairs = parser.parse("pop_", "0110")
    assert pairs.dump() == [
        {
            "rule": "pop_",
            "span": {"str": "0110", "start": 0, "end": 4},
            "inner": [
                {
                    "rule": "range",
                    "span": {"str": "0", "start": 0, "end": 1},
                    "inner": [],
                },
                {
                    "rule": "range",
                    "span": {"str": "1", "start": 1, "end": 2},
                    "inner": [],
                },
            ],
        }
    ]


def test_pop_all(parser: _Parser) -> None:
    pairs = parser.parse("pop_all", "0110")
    assert pairs.dump() == [
        {
            "rule": "pop_all",
            "span": {"str": "0110", "start": 0, "end": 4},
            "inner": [
                {
                    "rule": "range",
                    "span": {"str": "0", "start": 0, "end": 1},
                    "inner": [],
                },
                {
                    "rule": "range",
                    "span": {"str": "1", "start": 1, "end": 2},
                    "inner": [],
                },
            ],
        }
    ]


def test_pop_fail(parser: _Parser) -> None:
    pairs = parser.parse("pop_fail", "010")
    assert pairs.dump() == [
        {
            "rule": "pop_fail",
            "span": {"str": "010", "start": 0, "end": 3},
            "inner": [
                {
                    "rule": "range",
                    "span": {"str": "0", "start": 0, "end": 1},
                    "inner": [],
                },
                {
                    "rule": "range",
                    "span": {"str": "1", "start": 1, "end": 2},
                    "inner": [],
                },
            ],
        }
    ]


def test_repeat_mutate_stack(parser: _Parser) -> None:
    pairs = parser.parse("repeat_mutate_stack", "a,b,c,cba")
    assert pairs.dump() == [
        {
            "rule": "repeat_mutate_stack",
            "span": {"str": "a,b,c,cba", "start": 0, "end": 9},
            "inner": [],
        }
    ]


def test_checkpoint_restore(parser: _Parser) -> None:
    pairs = parser.parse("checkpoint_restore", "a")
    assert pairs.dump() == [
        {
            "rule": "checkpoint_restore",
            "span": {"str": "a", "start": 0, "end": 1},
            "inner": [
                {
                    "rule": "EOI",
                    "span": {"str": "", "start": 1, "end": 1},
                    "inner": [],
                }
            ],
        }
    ]


def test_ascii_digits(parser: _Parser) -> None:
    pairs = parser.parse("ascii_digits", "6")
    assert pairs.dump() == [
        {
            "rule": "ascii_digits",
            "span": {"str": "6", "start": 0, "end": 1},
            "inner": [],
        }
    ]


def test_ascii_nonzero_digits(parser: _Parser) -> None:
    pairs = parser.parse("ascii_nonzero_digits", "5")
    assert pairs.dump() == [
        {
            "rule": "ascii_nonzero_digits",
            "span": {"str": "5", "start": 0, "end": 1},
            "inner": [],
        }
    ]


def test_ascii_bin_digits(parser: _Parser) -> None:
    pairs = parser.parse("ascii_bin_digits", "1")
    assert pairs.dump() == [
        {
            "rule": "ascii_bin_digits",
            "span": {"str": "1", "start": 0, "end": 1},
            "inner": [],
        }
    ]


def test_ascii_oct_digits(parser: _Parser) -> None:
    pairs = parser.parse("ascii_oct_digits", "3")
    assert pairs.dump() == [
        {
            "rule": "ascii_oct_digits",
            "span": {"str": "3", "start": 0, "end": 1},
            "inner": [],
        }
    ]


def test_ascii_hex_digits(parser: _Parser) -> None:
    pairs = parser.parse("ascii_hex_digits", "6bC")
    assert pairs.dump() == [
        {
            "rule": "ascii_hex_digits",
            "span": {"str": "6bC", "start": 0, "end": 3},
            "inner": [],
        }
    ]


def test_ascii_alpha_lowers(parser: _Parser) -> None:
    pairs = parser.parse("ascii_alpha_lowers", "a")
    assert pairs.dump() == [
        {
            "rule": "ascii_alpha_lowers",
            "span": {"str": "a", "start": 0, "end": 1},
            "inner": [],
        }
    ]


def test_ascii_alpha_uppers(parser: _Parser) -> None:
    pairs = parser.parse("ascii_alpha_uppers", "K")
    assert pairs.dump() == [
        {
            "rule": "ascii_alpha_uppers",
            "span": {"str": "K", "start": 0, "end": 1},
            "inner": [],
        }
    ]


def test_ascii_alphas(parser: _Parser) -> None:
    pairs = parser.parse("ascii_alphas", "wF")
    assert pairs.dump() == [
        {
            "rule": "ascii_alphas",
            "span": {"str": "wF", "start": 0, "end": 2},
            "inner": [],
        }
    ]


def test_ascii_alphanumerics(parser: _Parser) -> None:
    pairs = parser.parse("ascii_alphanumerics", "4jU")
    assert pairs.dump() == [
        {
            "rule": "ascii_alphanumerics",
            "span": {"str": "4jU", "start": 0, "end": 3},
            "inner": [],
        }
    ]


def test_asciis(parser: _Parser) -> None:
    pairs = parser.parse("asciis", "x02")
    assert pairs.dump() == [
        {
            "rule": "asciis",
            "span": {"str": "x02", "start": 0, "end": 3},
            "inner": [],
        }
    ]


def test_newline(parser: _Parser) -> None:
    pairs = parser.parse("newline", "\n\r\n\r")
    assert pairs.dump() == [
        {
            "rule": "newline",
            "span": {"str": "\n\r\n\r", "start": 0, "end": 4},
            "inner": [],
        }
    ]


# NOTE: Our start and end indexes are in Unicode code points, not bytes.
def test_unicode(parser: _Parser) -> None:
    pairs = parser.parse("unicode", "نامهای")
    assert pairs.dump() == [
        {
            "rule": "unicode",
            "span": {
                "str": "\u0646\u0627\u0645\u0647\u0627\u06cc",
                "start": 0,
                "end": 6,
            },
            "inner": [],
        }
    ]


def test_shadow_builtin(parser: _Parser) -> None:
    pairs = parser.parse("SYMBOL", "shadows builtin")
    assert pairs.dump() == [
        {
            "rule": "SYMBOL",
            "span": {"str": "shadows builtin", "start": 0, "end": 15},
            "inner": [],
        }
    ]


def test_han(parser: _Parser) -> None:
    pairs = parser.parse("han", "你好")
    assert pairs.dump() == [
        {
            "rule": "han",
            "span": {"str": "\u4f60\u597d", "start": 0, "end": 2},
            "inner": [],
        }
    ]


def test_hangul(parser: _Parser) -> None:
    pairs = parser.parse("hangul", "여보세요")
    assert pairs.dump() == [
        {
            "rule": "hangul",
            "span": {"str": "\uc5ec\ubcf4\uc138\uc694", "start": 0, "end": 4},
            "inner": [],
        }
    ]


def test_hiragana(parser: _Parser) -> None:
    pairs = parser.parse("hiragana", "こんにちは")
    assert pairs.dump() == [
        {
            "rule": "hiragana",
            "span": {"str": "\u3053\u3093\u306b\u3061\u306f", "start": 0, "end": 5},
            "inner": [],
        }
    ]


def test_arabic(parser: _Parser) -> None:
    pairs = parser.parse("arabic", "نامهای")
    assert pairs.dump() == [
        {
            "rule": "arabic",
            "span": {
                "str": "\u0646\u0627\u0645\u0647\u0627\u06cc",
                "start": 0,
                "end": 6,
            },
            "inner": [],
        }
    ]


def test_emoji(parser: _Parser) -> None:
    pairs = parser.parse("emoji", "👶")
    assert pairs.dump() == [
        {
            "rule": "emoji",
            "span": {"str": "👶", "start": 0, "end": 1},
            "inner": [],
        }
    ]
