import re

from pest import EitherRule, Pair

from .exceptions import JSONPathSyntaxError

_RE_ESCAPE_U = re.compile(r"(\\u[0-9a-fA-F]{4}|\\.)")


def unescape_string(value: str, token: Pair[EitherRule], quote: str) -> str:
    if quote == "'":
        value = value.replace('"', '\\"').replace("\\'", "'")

    return unescape(value, token)


def unescape(escaped: str, token: Pair[EitherRule]) -> str:
    unescaped: list[str] = []
    parts = [p for p in _RE_ESCAPE_U.split(escaped) if p]
    length = len(parts)
    pos = 0

    while pos < length:
        part = parts[pos]
        pos += 1

        if not part.startswith("\\"):
            unescaped.append(part)
        elif part == '\\"':
            unescaped.append('"')
        elif part == "\\\\":
            unescaped.append("\\")
        elif part == "\\/":
            unescaped.append("/")
        elif part == "\\b":
            unescaped.append("\b")
        elif part == "\\f":
            unescaped.append("\f")
        elif part == "\\n":
            unescaped.append("\n")
        elif part == "\\r":
            unescaped.append("\r")
        elif part == "\\t":
            unescaped.append("\t")
        elif part == "\\u":
            # Subsequent \u is guaranteed to be followed by four hex digits.
            raise JSONPathSyntaxError("invalid escape sequence", token)
        elif part.startswith("\\u"):
            code_point = int(part[2:], 16)  # noqa: FURB166

            if is_low_surrogate(code_point):
                raise JSONPathSyntaxError(
                    "invalid escape sequence",
                    token,
                )

            if is_high_surrogate(code_point):
                if pos >= length:
                    raise JSONPathSyntaxError("invalid escape sequence", token)

                next_part = parts[pos]
                pos += 1

                if not (len(next_part) == 6 and next_part.startswith("\\u")):
                    raise JSONPathSyntaxError(
                        "invalid escape sequence",
                        token,
                    )

                low_surrogate = int(next_part[2:], 16)  # noqa: FURB166

                if not is_low_surrogate(low_surrogate):
                    raise JSONPathSyntaxError("invalid escape sequence", token)

                code_point = 0x10000 + (
                    ((code_point & 0x03FF) << 10) | (low_surrogate & 0x03FF)
                )

            unescaped.append(chr(code_point))
        else:
            raise JSONPathSyntaxError("invalid escape sequence", token)

    return "".join(unescaped)


def is_high_surrogate(code_point: int) -> bool:
    return 0xD800 <= code_point <= 0xDBFF


def is_low_surrogate(code_point: int) -> bool:
    return 0xDC00 <= code_point <= 0xDFFF
