"""A translation of the JSON example found in the pest book.

https://pest.rs/book/examples/json.html

See LICENSE_PEST.txt.
"""

from dataclasses import dataclass
from enum import (
    StrEnum,  # Requires Python 3.11+
    auto,
)

from pest import Pair, Parser, Rule

GRAMMAR = r"""
WHITESPACE = _{ " " | "\t" | "\r" | "\n" }

object = {
    "{" ~ "}" |
    "{" ~ pair ~ ("," ~ pair)* ~ "}"
}
pair = { string ~ ":" ~ value }

array = {
    "[" ~ "]" |
    "[" ~ value ~ ("," ~ value)* ~ "]"
}

value = _{ object | array | string | number | boolean | null }

boolean = { "true" | "false" }

null = { "null" }

string = ${ "\"" ~ inner ~ "\"" }
inner = @{ char* }
char = {
    !("\"" | "\\") ~ ANY
    | "\\" ~ ("\"" | "\\" | "/" | "b" | "f" | "n" | "r" | "t")
    | "\\" ~ ("u" ~ ASCII_HEX_DIGIT{4})
}

number = @{
    "-"?
    ~ ("0" | ASCII_NONZERO_DIGIT ~ ASCII_DIGIT*)
    ~ ("." ~ ASCII_DIGIT*)?
    ~ (^"e" ~ ("+" | "-")? ~ ASCII_DIGIT+)?
}

json = _{ SOI ~ (object | array) ~ EOI }
"""

EXAMPLE_JSON = r"""
{
  "nesting": { "inner object": {} },
  "an array": [1.5, true, null, 1e-6],
  "string with escaped double quotes": "\"quick brown foxes\""
}
"""

PARSER = Parser.from_grammar(GRAMMAR)


class Rules(StrEnum):
    JSON = auto()
    OBJECT = auto()
    ARRAY = auto()
    STRING = auto()
    NUMBER = auto()
    BOOLEAN = auto()
    NULL = auto()


type JSONValue = JSONObject | JSONArray | JSONString | JSONNumber | JSONBool | JSONNull


@dataclass(slots=True)
class JSONObject:
    items: list[tuple[str, JSONValue]]

    def dumps(self) -> str:
        contents = ",".join(f'"{name}":{value.dumps()}' for name, value in self.items)
        return f"{{{contents}}}"


@dataclass(slots=True)
class JSONArray:
    items: list[JSONValue]

    def dumps(self) -> str:
        contents = ",".join(value.dumps() for value in self.items)
        return f"[{contents}]"


@dataclass(slots=True)
class JSONString:
    value: str

    def dumps(self) -> str:
        return f'"{self.value}"'


@dataclass(slots=True)
class JSONNumber:
    value: int | float

    def dumps(self) -> str:
        return f"{self.value:f}"


@dataclass(slots=True)
class JSONBool:
    value: bool

    def dumps(self) -> str:
        return str(self.value).lower()


@dataclass(slots=True)
class JSONNull:
    def dumps(self) -> str:
        return "null"


def parse_json_file(data: str) -> JSONValue:
    """Parse JSON data using a pest grammar."""
    json_ = PARSER.parse(Rules.JSON, data).first()
    return parse_json_value(json_)


def parse_json_value(pair: Pair[Rule]) -> JSONValue:
    match pair:
        case Pair(Rules.OBJECT, pairs):
            return JSONObject(
                [
                    (
                        k.inner().first().text,
                        parse_json_value(v),
                    )
                    for k, v in pairs
                ]
            )
        case Pair(Rules.ARRAY, inner):
            return JSONArray([parse_json_value(v) for v in inner])
        case Pair(Rules.STRING, [inner]):
            return JSONString(inner.text)
        case Pair(Rules.NUMBER):
            return JSONNumber(float(pair.text))
        case Pair(Rules.BOOLEAN):
            return JSONBool(pair.text == "true")
        case Pair(Rules.NULL):
            return JSONNull()
        case _:
            raise Exception(f"unexpected rule {pair.name!r}")


if __name__ == "__main__":
    json_ = parse_json_file(EXAMPLE_JSON)
    print(json_.dumps())
