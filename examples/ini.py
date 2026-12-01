"""A translation of the INI example found in the pest book.

https://pest.rs/book/examples/ini.html

See LICENSE_PEST.txt.
"""

import json
from collections import defaultdict
from enum import StrEnum, auto

from pest import Pair, Parser

GRAMMAR = r"""\
file = {
    SOI ~
    ((section | property)? ~ NEWLINE)* ~
    EOI
}

char = { ASCII_ALPHANUMERIC | "." | "_" | "/" }
name = @{ char+ }
value = @{ char* }
section = { "[" ~ name ~ "]" }
property = { name ~ "=" ~ value }

WHITESPACE = _{ " " }
"""

EXAMPLE_INI = """\
username = noha
password = plain_text
salt = NaCl

[server_1]
interface=eth0
ip=127.0.0.1
document_root=/var/www/example.org

[empty_section]

[second_server]
document_root=/var/www/example.com
ip=
interface=eth1
"""

PARSER = Parser.from_grammar(GRAMMAR)


# Optionally enumerate your grammar rules manually for better type checking and
# autocomplete. We might add a codegen step to generate this automatically in
# the future.
class Rule(StrEnum):
    FILE = auto()
    SECTION = auto()
    PROPERTY = auto()
    EOI = "EOI"


# Raises a `PestParsingError` if `text` fails to parse.
file = PARSER.parse(start_rule=Rule.FILE, text=EXAMPLE_INI).first()

properties: defaultdict[str, dict[str, str]] = defaultdict(dict)
current_section_name = ""

for pair in file:
    match pair:
        case Pair(Rule.SECTION, [name]):  # { name }
            current_section_name = name.text
        case Pair(Rule.PROPERTY, [name, value]):  # { name ~ "=" ~ value }
            properties[current_section_name][name.text] = value.text
        case Pair(Rule.EOI):
            break
        case _:
            raise Exception(f"unexpected rule {pair.name!r}")


print(json.dumps(dict(properties), indent=2))
