from __future__ import annotations

import json
from dataclasses import dataclass, field
from typing import TYPE_CHECKING

from .._modifiers import (
    ATOMIC,
    COMPOUND,
    NONATOMIC,
    SILENT,
    modifier_to_str,
)
from ..pairs import Pair

if TYPE_CHECKING:
    import regex

    from .._state import State

type Expression = (
    Any
    | Choice
    | CIString
    | Drop
    | EndOfInput
    | Group
    | Ident
    | NegativePredicate
    | Optional
    | Peek
    | PeekAll
    | PeekSlice
    | Pop
    | PopAll
    | PositivePredicate
    | Push
    | PushLiteral
    | Range
    | Regex
    | Repeat
    | RepeatExact
    | RepeatMax
    | RepeatMin
    | RepeatMinMax
    | RepeatOnce
    | Rule
    | Sequence_
    | SkipUntil
    | StartOfInput
    | String
)


@dataclass(slots=True, match_args=True, kw_only=True)
class Any:
    tag: str | None

    def __str__(self) -> str:
        return "ANY"

    def parse(self, state: State, pairs: list[Pair[Rule]]) -> bool:
        if state.pos < len(state.source):
            state.pos += 1
            return True
        return False


@dataclass(slots=True, match_args=True, kw_only=True)
class Choice:
    expressions: list[Expression]

    def __str__(self) -> str:
        return " | ".join(str(e) for e in self.expressions)

    def parse(self, state: State, pairs: list[Pair[Rule]]) -> bool:
        for expr in self.expressions:
            state.checkpoint()
            children: list[Pair[Rule]] = []
            if expr.parse(state, children):
                state.ok()
                pairs.extend(children)
                return True

            state.restore()

        return False


@dataclass(slots=True, match_args=True, kw_only=True)
class CIString:
    value: str  # Case insensitive string

    def __str__(self) -> str:
        return f"^{json.dumps(self.value)}"

    def parse(self, state: State, pairs: list[Pair[Rule]]) -> bool:
        if (
            state.source[state.pos : state.pos + len(self.value)].lower()
            == self.value.lower()
        ):
            state.pos += len(self.value)
            return True

        state.fail(json.dumps(self.value))
        return False


@dataclass(slots=True, match_args=True, kw_only=True)
class Drop:
    tag: str | None

    def __str__(self) -> str:
        return "DROP"

    def parse(self, state: State, pairs: list[Pair[Rule]]) -> bool:
        if state.stack:
            state.stack.pop()
            return True

        state.fail("drop from empty stack")
        return False


@dataclass(slots=True, match_args=True, kw_only=True)
class EndOfInput:
    tag: str | None

    def __str__(self) -> str:
        return "EOI"

    def parse(self, state: State, pairs: list[Pair[Rule]]) -> bool:
        return state.pos >= len(state.source)


@dataclass(slots=True, match_args=True, kw_only=True)
class Group:
    tag: str | None
    expr: Expression

    def __str__(self) -> str:
        tag_ = f"#{self.tag}=" if self.tag else ""
        return f"{tag_}({self.expr})"

    def parse(self, state: State, pairs: list[Pair[Rule]]) -> bool:
        if self.tag:
            with state.tag(self.tag):
                return self.expr.parse(state, pairs)
        return self.expr.parse(state, pairs)


@dataclass(slots=True, match_args=True, kw_only=True)
class Ident:
    tag: str | None
    name: str  # Name of a rule

    def __str__(self) -> str:
        tag_ = f"#{self.tag}=" if self.tag else ""
        return f"{tag_}{self.name}"

    def parse(self, state: State, pairs: list[Pair[Rule]]) -> bool:
        rule = state.rules[self.name]

        if self.tag:
            with state.tag(self.tag):
                return rule.parse(state, pairs)

        return rule.parse(state, pairs)


@dataclass(slots=True, match_args=True, kw_only=True)
class NegativePredicate:
    tag: str | None
    expr: Expression

    def __str__(self) -> str:
        tag_ = f"#{self.tag}=" if self.tag else ""
        return f"{tag_}!{self.expr}"

    def parse(self, state: State, pairs: list[Pair[Rule]]) -> bool:
        state.checkpoint()
        state.neg_pred_depth += 1
        matched = self.expr.parse(state, [])
        state.restore()

        if matched:
            # If expr is a rule, by now it has been popped off the stack.
            match self.expr:
                case Rule():
                    state.fail(
                        str(self.expr),
                        rule_name=self.expr.name,
                        force=True,
                    )
                case Ident():
                    state.fail(
                        str(state.rules[self.expr.name].expr),
                        rule_name=self.expr.name,
                        force=True,
                    )
                case _:
                    state.fail(str(self.expr), force=True)

        state.neg_pred_depth -= 1
        return not matched


@dataclass(slots=True, match_args=True, kw_only=True)
class Optional:
    expr: Expression

    def __str__(self) -> str:
        return f"{self.expr}?"

    def parse(self, state: State, pairs: list[Pair[Rule]]) -> bool:
        state.checkpoint()
        children: list[Pair[Rule]] = []

        if self.expr.parse(state, children):
            state.ok()
            pairs.extend(children)
            return True

        state.restore()
        return True


@dataclass(slots=True, match_args=True, kw_only=True)
class Peek:
    tag: str | None

    def __str__(self) -> str:
        tag_ = f"#{self.tag}=" if self.tag else ""
        return f"{tag_}PEEK"

    def parse(self, state: State, pairs: list[Pair[Rule]]) -> bool:
        peeked = state.peek()

        if peeked is not None and state.source.startswith(peeked, state.pos):
            state.pos += len(peeked)
            return True

        if peeked:
            state.fail(peeked)

        return False


@dataclass(slots=True, match_args=True, kw_only=True)
class PeekAll:
    tag: str | None

    def __str__(self) -> str:
        tag_ = f"#{self.tag}=" if self.tag else ""
        return f"{tag_}PEEK_ALL"

    def parse(self, state: State, pairs: list[Pair[Rule]]) -> bool:
        if state.stack is None:
            return True

        pos = state.pos
        length = len(state.stack)
        children: list[Pair[Rule]] = []

        for i, literal in enumerate(reversed(state.stack)):
            if not state.source.startswith(literal, pos):
                state.fail(literal)
                return False

            pos += len(literal)

            if i < length - 1:
                state.parse_trivia(children)

        state.pos = pos
        pairs.extend(children)
        return True


@dataclass(slots=True, match_args=True, kw_only=True)
class PeekSlice:
    tag: str | None
    start: int | None
    stop: int | None

    def __str__(self) -> str:
        tag_ = f"#{self.tag}=" if self.tag else ""
        return f"{tag_}PEEK[{self.start or ''}..{self.stop or ''}]"

    def parse(self, state: State, pairs: list[Pair[Rule]]) -> bool:
        pos = state.pos

        for literal in state.peek_slice(self.start, self.stop):
            if state.source.startswith(literal, pos):
                pos += len(literal)
                # TODO: parse_trivia?
            else:
                state.fail(literal)
                return False

        state.pos = pos
        return True


@dataclass(slots=True, match_args=True, kw_only=True)
class Pop:
    tag: str | None

    def __str__(self) -> str:
        tag_ = f"#{self.tag}=" if self.tag else ""
        return f"{tag_}POP"

    def parse(self, state: State, pairs: list[Pair[Rule]]) -> bool:
        if state.stack is None:
            return False

        peeked = state.peek()

        if peeked is not None and state.source.startswith(peeked, state.pos):
            state.stack.pop()
            state.pos += len(peeked)
            return True

        if peeked:
            state.fail(peeked)

        return False


@dataclass(slots=True, match_args=True, kw_only=True)
class PopAll:
    tag: str | None

    def __str__(self) -> str:
        tag_ = f"#{self.tag}=" if self.tag else ""
        return f"{tag_}PEEK_ALL"

    def parse(self, state: State, pairs: list[Pair[Rule]]) -> bool:
        if state.stack is None:
            return True

        pos = state.pos
        children: list[Pair[Rule]] = []
        length = len(state.stack)

        for i, literal in enumerate(reversed(state.stack)):
            if not state.source.startswith(literal, pos):
                state.fail(literal)
                return False

            pos += len(literal)

            if i < length - 1:
                state.parse_trivia(children)

        state.stack.clear()
        state.pos = pos
        pairs.extend(children)
        return True


@dataclass(slots=True, match_args=True, kw_only=True)
class PositivePredicate:
    tag: str | None
    expr: Expression

    def __str__(self) -> str:
        tag_ = f"#{self.tag}=" if self.tag else ""
        return f"{tag_}&{self.expr}"

    def parse(self, state: State, pairs: list[Pair[Rule]]) -> bool:
        state.checkpoint()
        matched = self.expr.parse(state, [])
        state.restore()
        return matched


@dataclass(slots=True, match_args=True, kw_only=True)
class Push:
    tag: str | None
    expr: Expression

    def __str__(self) -> str:
        tag_ = f"#{self.tag}=" if self.tag else ""
        return f"{tag_}PUSH( {self.expr} )"

    def parse(self, state: State, pairs: list[Pair[Rule]]) -> bool:
        start = state.pos
        children: list[Pair[Rule]] = []

        if not self.expr.parse(state, children):
            return False

        state.push(state.source[start : state.pos])
        pairs.extend(children)
        return True


@dataclass(slots=True, match_args=True, kw_only=True)
class PushLiteral:
    tag: str | None
    value: str

    def __str__(self) -> str:
        tag_ = f"#{self.tag}=" if self.tag else ""
        return f"{tag_}PUSH({json.dumps(self.value)})"

    def parse(self, state: State, pairs: list[Pair[Rule]]) -> bool:
        state.push(self.value)
        return True


@dataclass(slots=True, match_args=True, kw_only=True)
class Range:
    tag: str | None
    start: str
    stop: str

    def __str__(self) -> str:
        tag_ = f"#{self.tag}=" if self.tag else ""
        return f"{tag_}{self.start!r}..{self.stop!r}"

    def parse(self, state: State, pairs: list[Pair[Rule]]) -> bool:
        if state.pos >= len(state.source):
            return False

        ch = ord(state.source[state.pos])

        if ch >= ord(self.start) and ch <= ord(self.stop):
            state.pos += 1
            return True

        state.fail(f"{self.start!r}..{self.stop!r}")
        return False


@dataclass(slots=True, match_args=True, kw_only=True)
class Regex:
    pattern: regex.Pattern[str]

    def __str__(self) -> str:
        return f"`{self.pattern.pattern}`"

    def parse(self, state: State, pairs: list[Pair[Rule]]) -> bool:
        if match := self.pattern.match(state.source, pos=state.pos):  # pyright: ignore[reportUnknownMemberType]
            state.pos = match.end()
            return True
        return False


@dataclass(slots=True, match_args=True, kw_only=True)
class Repeat:
    expr: Expression

    def __str__(self) -> str:
        return f"{self.expr}*"

    def parse(self, state: State, pairs: list[Pair[Rule]]) -> bool:
        while True:
            state.checkpoint()
            children: list[Pair[Rule]] = []

            if not self.expr.parse(state, children):
                state.restore()
                break

            state.ok()
            state.parse_trivia(children)
            pairs.extend(children)

        return True


@dataclass(slots=True, match_args=True, kw_only=True)
class RepeatExact:
    expr: Expression
    n: int

    def __str__(self) -> str:
        return f"{self.expr}{{{self.n}}}"

    def parse(self, state: State, pairs: list[Pair[Rule]]) -> bool:
        if self.n <= 0:
            return True

        accumulator: list[Pair[Rule]] = []
        match_count = 0

        state.checkpoint()

        while True:
            children: list[Pair[Rule]] = []

            if not self.expr.parse(state, children):
                break

            state.parse_trivia(children)
            accumulator.extend(children)
            match_count += 1

            if match_count >= self.n:
                break

        if match_count == self.n:
            pairs.extend(accumulator)
            state.ok()
            return True

        state.restore()
        return False


@dataclass(slots=True, match_args=True, kw_only=True)
class RepeatMax:
    expr: Expression
    n: int

    def __str__(self) -> str:
        return f"{self.expr}{{,{self.n}}}"

    def parse(self, state: State, pairs: list[Pair[Rule]]) -> bool:
        if self.n <= 0:
            return True

        accumulator: list[Pair[Rule]] = []
        match_count = 0

        state.checkpoint()

        while True:
            children: list[Pair[Rule]] = []

            if not self.expr.parse(state, children):
                break

            accumulator.extend(children)
            match_count += 1

            if match_count >= self.n:
                break

            children = []
            state.parse_trivia(children)
            accumulator.extend(children)

        if match_count <= self.n:
            pairs.extend(accumulator)
            state.ok()
            return True

        state.restore()
        return False


@dataclass(slots=True, match_args=True, kw_only=True)
class RepeatMin:
    expr: Expression
    n: int

    def __str__(self) -> str:
        return f"{self.expr}{{{self.n},}}"

    def parse(self, state: State, pairs: list[Pair[Rule]]) -> bool:
        accumulator: list[Pair[Rule]] = []
        match_count = 0

        state.checkpoint()

        while True:
            state.checkpoint()
            children: list[Pair[Rule]] = []

            if not self.expr.parse(state, children):
                state.restore()
                break

            state.ok()
            state.parse_trivia(children)
            accumulator.extend(children)
            match_count += 1

        if match_count >= self.n:
            pairs.extend(accumulator)
            state.ok()
            return True

        state.restore()
        return False


@dataclass(slots=True, match_args=True, kw_only=True)
class RepeatMinMax:
    expr: Expression
    m: int
    n: int

    def __str__(self) -> str:
        return f"{self.expr}{{{self.m},{self.n}}}"

    def parse(self, state: State, pairs: list[Pair[Rule]]) -> bool:
        accumulator: list[Pair[Rule]] = []
        match_count = 0

        state.checkpoint()

        while True:
            state.checkpoint()
            children: list[Pair[Rule]] = []

            if not self.expr.parse(state, children):
                state.restore()
                break

            state.ok()
            state.parse_trivia(children)
            accumulator.extend(children)
            match_count += 1

            if match_count >= self.n:
                break

        if self.m <= match_count <= self.n:
            pairs.extend(accumulator)
            state.ok()
            return True

        state.restore()
        return False


@dataclass(slots=True, match_args=True, kw_only=True)
class RepeatOnce:
    expr: Expression

    def __str__(self) -> str:
        return f"{self.expr}+"

    def parse(self, state: State, pairs: list[Pair[Rule]]) -> bool:
        children: list[Pair[Rule]] = []

        state.checkpoint()

        if not self.expr.parse(state, children):
            state.restore()
            return False

        state.ok()
        state.parse_trivia(children)
        pairs.extend(children)

        while True:
            state.checkpoint()
            children = []

            if not self.expr.parse(state, children):
                state.restore()
                break

            state.ok()
            state.parse_trivia(children)
            pairs.extend(children)

        return True


@dataclass(slots=True, match_args=True, kw_only=True)
class Rule:
    name: str
    expr: Expression = field(repr=False)
    modifier: int = field(repr=True)

    def __str__(self) -> str:
        modifier_ = modifier_to_str(self.modifier)
        return f"{self.name} = {modifier_}{{ {self.expr} }}"

    def parse(self, state: State, pairs: list[Pair[Rule]]) -> bool:
        start = state.pos
        children: list[Pair[Rule]] = []
        state.rule_stack.append(self)
        modifier = self.modifier

        if modifier & (ATOMIC | COMPOUND) or self.name in (
            "COMMENT",
            "WHITESPACE",
        ):
            depth = state.atomic_depth
            state.atomic_depth += 1
            matched = self.expr.parse(state, children)
            state.atomic_depth = depth

        elif modifier & NONATOMIC:
            depth = state.atomic_depth
            state.atomic_depth = 0
            matched = self.expr.parse(state, children)
            state.atomic_depth = depth

        else:
            matched = self.expr.parse(state, children)
            state.rule_stack.pop()

        if not matched:
            return False

        if modifier & SILENT:
            # Children without an enclosing Pair.
            pairs.extend(children)
            return True

        if modifier & ATOMIC:
            effective_rule: Rule | None = None

            if type(self.expr) is Rule:
                effective_rule = self.expr
            elif type(self.expr) is Ident:
                effective_rule = state.rules.get(self.expr.name)

            if not effective_rule or not effective_rule.modifier & (
                NONATOMIC | COMPOUND
            ):
                # Atomic rule silences children
                children = []

        pairs.append(
            Pair(
                input_=state.source,
                rule=self,
                rule_name=self.name,
                start=start,
                end=state.pos,
                children=children,
                tag=state.tags.pop() if state.tags else None,
            )
        )

        return True


@dataclass(slots=True, match_args=True, kw_only=True)
class BuiltinRule(Rule):
    pass


@dataclass(slots=True, match_args=True, kw_only=True)
class Sequence_:  # noqa: N801
    expressions: list[Expression]

    def __str__(self) -> str:
        return " ~ ".join(str(e) for e in self.expressions)

    def parse(self, state: State, pairs: list[Pair[Rule]]) -> bool:
        children: list[Pair[Rule]] = []

        # TODO: avoid enumerate in hot path
        for i, expr in enumerate(self.expressions):
            if not expr.parse(state, children):
                return False

            if i < len(self.expressions) - 1:
                state.parse_trivia(children)

        pairs.extend(children)
        return True


@dataclass(slots=True, match_args=True, kw_only=True)
class StartOfInput:
    tag: str | None

    def __str__(self) -> str:
        return "SOI"

    def parse(self, state: State, pairs: list[Pair[Rule]]) -> bool:
        return state.pos == 0


@dataclass(slots=True, match_args=True, kw_only=True)
class String:
    value: str

    def __str__(self) -> str:
        return json.dumps(self.value)

    def parse(self, state: State, pairs: list[Pair[Rule]]) -> bool:
        if state.source.startswith(self.value, state.pos):
            state.pos += len(self.value)
            return True

        state.fail(json.dumps(self.value))
        return False


@dataclass(slots=True, match_args=True, kw_only=True)
class SkipUntil:
    subs: list[str]

    def __str__(self) -> str:
        _subs = [repr(s)[1:-1] for s in self.subs]
        strings = " | ".join(f'"{s}"' for s in _subs)
        return f"(!({strings}) ~ ANY)*"

    def parse(self, state: State, pairs: list[Pair[Rule]]) -> bool:
        s = state.source
        best_index = len(s)

        for sub in self.subs:
            pos = s.find(sub, state.pos)
            if pos != -1 and pos < best_index:
                best_index = pos

        state.pos = best_index
        return True
