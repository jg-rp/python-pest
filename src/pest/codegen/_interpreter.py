from __future__ import annotations

import json
from contextlib import contextmanager
from typing import TYPE_CHECKING, Any

from .._modifiers import (
    ATOMIC,
    COMPOUND,
    NONATOMIC,
    SILENT,
)
from .._stack import Stack
from ..exceptions import PestParsingError
from ..pairs import Pair, Pairs
from . import _ast as ast
from ._ast import NodeKind, TupleRule
from ._serialize import serialize_expression

if TYPE_CHECKING:
    from collections.abc import Callable, Generator, Sequence


class Interpreter:
    __slots__ = ("rules",)

    def __init__(self, rules: dict[str, TupleRule]) -> None:
        self.rules = rules

    def parse(
        self, start_rule: str, text: str, *, start_pos: int = 0
    ) -> Pairs[TupleRule]:
        pairs: list[Pair[TupleRule]] = []
        rule = self.rules[start_rule]
        interpreter = _Interpreter(self.rules, text, start_pos)

        if not interpreter.parse_rule(rule, pairs):
            raise PestParsingError(
                source=interpreter.source,
                furthest_pos=interpreter.furthest_pos,
                furthest_expected=interpreter.furthest_expected,
                furthest_unexpected=interpreter.furthest_unexpected,
                furthest_stack=interpreter.furthest_stack,
            )

        return Pairs(pairs)


class _Interpreter:
    __slots__ = (
        "_suppress_failures",
        "_trivia",
        "atomic_depth",
        "furthest_expected",
        "furthest_pos",
        "furthest_stack",
        "furthest_unexpected",
        "jump",
        "neg_pred_depth",
        "pos_history",
        "pos",
        "rule_stack",
        "rules",
        "source",
        "stack",
        "tags",
    )

    def __init__(self, rules: dict[str, TupleRule], text: str, start_pos: int) -> None:
        self.rules = rules
        self.source = text

        self.pos = start_pos
        self.pos_history: list[int] = []

        self.rule_stack: list[TupleRule] = []
        self.stack: Stack[str] | None = None
        self.atomic_depth: int = 0
        self.tags: list[str] = []

        self._trivia = "WHITESPACE" in rules or "COMMENT" in rules
        self._suppress_failures = False
        self.neg_pred_depth = 0

        # Failure tracking
        self.furthest_pos = -1
        self.furthest_expected: dict[str, list[str]] = {}
        self.furthest_unexpected: dict[str, list[str]] = {}
        self.furthest_stack: list[TupleRule] = []

        self.jump: dict[NodeKind, Callable[[Any, list[Pair[TupleRule]]], bool]] = {
            ast.ANY: self.parse_any,
            ast.CHOICE: self.parse_choice,
            ast.CI_STRING: self.parse_ci_string,
            ast.DROP: self.parse_drop,
            ast.EOI: self.parse_eoi,
            ast.GROUP: self.parse_group,
            ast.IDENT: self.parse_ident,
            ast.NEGATIVE_PREDICATE: self.parse_negative_predicate,
            ast.OPTIONAL: self.parse_optional,
            ast.PEEK_ALL: self.parse_peek_all,
            ast.PEEK_SLICE: self.parse_peek_slice,
            ast.PEEK: self.parse_peek,
            ast.POP_ALL: self.parse_pop_all,
            ast.POP: self.parse_pop,
            ast.POSITIVE_PREDICATE: self.parse_positive_predicate,
            ast.PUSH_LITERAL: self.parse_push_literal,
            ast.PUSH: self.parse_push,
            ast.RANGE: self.parse_range,
            ast.REGEX: self.parse_regex,
            ast.REPEAT_EXACT: self.parse_repeat_exact,
            ast.REPEAT_MAX: self.parse_repeat_max,
            ast.REPEAT_MIN_MAX: self.parse_repeat_min_max,
            ast.REPEAT_MIN: self.parse_repeat_min,
            ast.REPEAT_ONCE: self.parse_repeat_once,
            ast.REPEAT: self.parse_repeat,
            ast.SEQUENCE: self.parse_sequence,
            ast.SKIP_UNTIL: self.parse_skip_until,
            ast.SOI: self.parse_soi,
            ast.STRING: self.parse_string,
            ast.TUPLE_RULE: self.parse_rule,
        }

    def checkpoint(self) -> None:
        self.pos_history.append(self.pos)
        if self.stack is not None:
            self.stack.checkpoint()

    def ok(self) -> None:
        self.pos_history.pop()
        if self.stack is not None:
            self.stack.ok()

    def restore(self) -> None:
        self.pos = self.pos_history.pop()
        if self.stack is not None:
            self.stack.restore()

    def push(self, value: str) -> None:
        if self.stack is None:
            self.stack = Stack()
        self.stack.append(value)

    def drop(self) -> None:
        if self.stack is not None:
            self.stack.pop()

    def peek(self) -> str | None:
        return self.stack[-1] if self.stack else None

    def peek_slice(
        self, start: int | None = None, end: int | None = None
    ) -> Sequence[str]:
        if self.stack is None:
            return []
        if start is None and end is None:
            return self.stack[:]
        return self.stack[slice(start, end)]

    def fail(
        self,
        label: str,
        *,
        pos: int | None = None,
        rule_name: str | None = None,
        force: bool = False,
    ) -> None:
        """Record a failure, inferring expected vs. unexpected context."""
        if (self.neg_pred_depth > 0 and not force) or self._suppress_failures:
            return

        is_neg_context = self.neg_pred_depth % 2 == 1
        rule_name = rule_name or self.rule_stack[-1][1]
        pos = pos or self.pos

        if pos > self.furthest_pos:
            self.furthest_pos = pos
            self.furthest_stack = list(self.rule_stack)
            if is_neg_context:
                self.furthest_unexpected = {rule_name: [label]}
                self.furthest_expected = {}
            else:
                self.furthest_expected = {rule_name: [label]}
                self.furthest_unexpected = {}

        elif pos == self.furthest_pos:
            target = (
                self.furthest_unexpected if is_neg_context else self.furthest_expected
            )

            if rule_name in target:
                target[rule_name].append(label)
            else:
                target[rule_name] = [label]

    @contextmanager
    def tag(self, tag_: str) -> Generator[_Interpreter, None, None]:
        self.tags.append(tag_)
        yield self
        if self.tags:
            self.tags.pop()

    def parse_trivia(self, pairs: list[Pair[TupleRule]]) -> bool:
        if not self._trivia or self.atomic_depth > 0:
            return False

        whitespace_rule = self.rules.get("WHITESPACE")
        comment_rule = self.rules.get("COMMENT")

        children: list[Pair[TupleRule]] = []
        matched = False

        self._suppress_failures = True

        while True:
            found = False

            if whitespace_rule:
                if self.parse_rule(whitespace_rule, children):
                    matched = found = True
                    pairs.extend(children)

                children.clear()

            if comment_rule:
                self.checkpoint()

                if self.parse_rule(comment_rule, children):
                    matched = found = True
                    pairs.extend(children)
                    self.ok()
                else:
                    self.restore()

                children.clear()

            if not found:
                break

        self._suppress_failures = False
        return matched

    def parse_ident(
        self,
        expression: ast.Ident,
        pairs: list[Pair[TupleRule]],
    ) -> bool:
        _, tag, name = expression
        rule = self.rules[name]

        if tag:
            with self.tag(tag):
                return self.parse_rule(rule, pairs)

        return self.parse_rule(rule, pairs)

    def parse_rule(
        self,
        expression: ast.TupleRule,
        pairs: list[Pair[TupleRule]],
    ) -> bool:
        _, name, expr, modifier = expression
        start = self.pos
        children: list[Pair[TupleRule]] = []
        self.rule_stack.append(expression)

        if modifier & (ATOMIC | COMPOUND) or name in (
            "COMMENT",
            "WHITESPACE",
        ):
            depth = self.atomic_depth
            self.atomic_depth += 1
            matched = self.jump[expr[0]](expr, children)
            self.atomic_depth = depth

        elif modifier & NONATOMIC:
            depth = self.atomic_depth
            self.atomic_depth = 0
            matched = self.jump[expr[0]](expr, children)
            self.atomic_depth = depth

        else:
            matched = self.jump[expr[0]](expr, children)
            self.rule_stack.pop()

        if not matched:
            return False

        if modifier & SILENT:
            # Children without an enclosing Pair.
            pairs.extend(children)
            return True

        if modifier & ATOMIC:
            effective_rule: TupleRule | None = None

            match expr:
                case (ast.TUPLE_RULE, _, _, _):
                    effective_rule = expr
                case (ast.IDENT, _, name):
                    effective_rule = self.rules.get(name)
                case _:
                    pass

            if not effective_rule or not effective_rule[3] & (NONATOMIC | COMPOUND):
                # Atomic rule silences children
                children = []

        pairs.append(
            Pair[TupleRule](
                input_=self.source,
                rule=expression,
                rule_name=expression[1],
                start=start,
                end=self.pos,
                children=children,
                tag=self.tags.pop() if self.tags else None,
            )
        )

        return True

    def parse_choice(
        self,
        expression: ast.Choice,
        pairs: list[Pair[TupleRule]],
    ) -> bool:
        for expr in expression[1]:
            self.checkpoint()
            children: list[Pair[TupleRule]] = []
            if self.jump[expr[0]](expr, children):
                self.ok()
                pairs.extend(children)
                return True

            self.restore()

        return False

    def parse_sequence(
        self,
        expression: ast.Sequence,
        pairs: list[Pair[TupleRule]],
    ) -> bool:
        expressions = expression[1]
        children: list[Pair[TupleRule]] = []

        # TODO: avoid enumerate in hot path
        for i, expr in enumerate(expressions):
            if not self.jump[expr[0]](expr, children):
                return False

            if i < len(expressions) - 1:
                self.parse_trivia(children)

        pairs.extend(children)
        return True

    def parse_any(
        self,
        expression: ast.Any,
        pairs: list[Pair[TupleRule]],
    ) -> bool:
        if self.pos < len(self.source):
            self.pos += 1
            return True
        return False

    def parse_regex(
        self,
        expression: ast.Regex,
        pairs: list[Pair[TupleRule]],
    ) -> bool:
        if match := expression[1].match(self.source, pos=self.pos):  # pyright: ignore[reportUnknownMemberType]
            self.pos = match.end()
            return True
        return False

    def parse_group(
        self,
        expression: ast.Group,
        pairs: list[Pair[TupleRule]],
    ) -> bool:
        _, tag, expr = expression
        if tag:
            with self.tag(tag):
                return self.jump[expr[0]](expr, pairs)
        return self.jump[expr[0]](expr, pairs)

    def parse_positive_predicate(
        self,
        expression: ast.PositivePredicate,
        pairs: list[Pair[TupleRule]],
    ) -> bool:
        expr = expression[2]
        self.checkpoint()
        matched = self.jump[expr[0]](expr, [])
        self.restore()
        return matched

    def parse_negative_predicate(
        self,
        expression: ast.PositivePredicate,
        pairs: list[Pair[TupleRule]],
    ) -> bool:
        expr = expression[2]
        self.checkpoint()
        self.neg_pred_depth += 1
        matched = self.jump[expr[0]](expr, [])
        self.restore()

        if matched:
            # If expr is a rule, by now it has been popped off the stack.
            # XXX: this could be slow!
            match expr:
                case (ast.TUPLE_RULE, rule_name, ex, _):
                    self.fail(
                        serialize_expression(ex),
                        rule_name=rule_name,
                        force=True,
                    )
                case (ast.IDENT, _, rule_name):
                    self.fail(
                        serialize_expression(self.rules[rule_name][2]),
                        rule_name=rule_name,
                        force=True,
                    )
                case _:
                    self.fail(serialize_expression(expr), force=True)

        self.neg_pred_depth -= 1
        return not matched

    def parse_optional(
        self,
        expression: ast.Optional,
        pairs: list[Pair[TupleRule]],
    ) -> bool:
        expr = expression[1]
        self.checkpoint()
        children: list[Pair[TupleRule]] = []

        if self.jump[expr[0]](expr, children):
            self.ok()
            pairs.extend(children)
            return True

        self.restore()
        return True

    def parse_repeat(
        self,
        expression: ast.Repeat,
        pairs: list[Pair[TupleRule]],
    ) -> bool:
        expr = expression[1]
        while True:
            self.checkpoint()
            children: list[Pair[TupleRule]] = []

            if not self.jump[expr[0]](expr, children):
                self.restore()
                break

            self.ok()
            self.parse_trivia(children)
            pairs.extend(children)

        return True

    def parse_repeat_once(
        self,
        expression: ast.RepeatOnce,
        pairs: list[Pair[TupleRule]],
    ) -> bool:
        expr = expression[1]
        children: list[Pair[TupleRule]] = []

        self.checkpoint()

        if not self.jump[expr[0]](expr, children):
            self.restore()
            return False

        self.ok()
        self.parse_trivia(children)
        pairs.extend(children)

        while True:
            self.checkpoint()
            children = []

            if not self.jump[expr[0]](expr, children):
                self.restore()
                break

            self.ok()
            self.parse_trivia(children)
            pairs.extend(children)

        return True

    def parse_repeat_exact(
        self,
        expression: ast.RepeatExact,
        pairs: list[Pair[TupleRule]],
    ) -> bool:
        _, expr, n = expression
        if n <= 0:
            return True

        accumulator: list[Pair[TupleRule]] = []
        match_count = 0

        self.checkpoint()

        while True:
            children: list[Pair[TupleRule]] = []

            if not self.jump[expr[0]](expr, children):
                break

            self.parse_trivia(children)
            accumulator.extend(children)
            match_count += 1

            if match_count >= n:
                break

        if match_count == n:
            pairs.extend(accumulator)
            self.ok()
            return True

        self.restore()
        return False

    def parse_repeat_min(
        self,
        expression: ast.RepeatMin,
        pairs: list[Pair[TupleRule]],
    ) -> bool:
        _, expr, n = expression
        accumulator: list[Pair[TupleRule]] = []
        match_count = 0

        self.checkpoint()

        while True:
            self.checkpoint()
            children: list[Pair[TupleRule]] = []

            if not self.jump[expr[0]](expr, children):
                self.restore()
                break

            self.ok()
            self.parse_trivia(children)
            accumulator.extend(children)
            match_count += 1

        if match_count >= n:
            pairs.extend(accumulator)
            self.ok()
            return True

        self.restore()
        return False

    def parse_repeat_max(
        self,
        expression: ast.RepeatMax,
        pairs: list[Pair[TupleRule]],
    ) -> bool:
        _, expr, n = expression
        if n <= 0:
            return True

        accumulator: list[Pair[TupleRule]] = []
        match_count = 0

        self.checkpoint()

        while True:
            children: list[Pair[TupleRule]] = []

            if not self.jump[expr[0]](expr, children):
                break

            accumulator.extend(children)
            match_count += 1

            if match_count >= n:
                break

            children = []
            self.parse_trivia(children)
            accumulator.extend(children)

        if match_count <= n:
            pairs.extend(accumulator)
            self.ok()
            return True

        self.restore()
        return False

    def parse_repeat_min_max(
        self,
        expression: ast.RepeatMinMax,
        pairs: list[Pair[TupleRule]],
    ) -> bool:
        _, expr, min_, max_ = expression
        accumulator: list[Pair[TupleRule]] = []
        match_count = 0

        self.checkpoint()

        while True:
            self.checkpoint()
            children: list[Pair[TupleRule]] = []

            if not self.jump[expr[0]](expr, children):
                self.restore()
                break

            self.ok()
            self.parse_trivia(children)
            accumulator.extend(children)
            match_count += 1

            if match_count >= max_:
                break

        if min_ <= match_count <= max_:
            pairs.extend(accumulator)
            self.ok()
            return True

        self.restore()
        return False

    def parse_push_literal(
        self,
        expression: ast.PushLiteral,
        pairs: list[Pair[TupleRule]],
    ) -> bool:
        self.push(expression[2])
        return True

    def parse_push(
        self,
        expression: ast.Push,
        pairs: list[Pair[TupleRule]],
    ) -> bool:
        expr = expression[2]
        start = self.pos
        children: list[Pair[TupleRule]] = []

        if not self.jump[expr[0]](expr, children):
            return False

        self.push(self.source[start : self.pos])
        pairs.extend(children)
        return True

    def parse_peek_slice(
        self,
        expression: ast.PeekSlice,
        pairs: list[Pair[TupleRule]],
    ) -> bool:
        pos = self.pos

        for literal in self.peek_slice(expression[2], expression[3]):
            if self.source.startswith(literal, pos):
                pos += len(literal)
                # TODO: parse_trivia?
            else:
                self.fail(literal)
                return False

        self.pos = pos
        return True

    def parse_peek(
        self,
        expression: ast.Peek,
        pairs: list[Pair[TupleRule]],
    ) -> bool:
        peeked = self.peek()

        if peeked is not None and self.source.startswith(peeked, self.pos):
            self.pos += len(peeked)
            return True

        if peeked:
            self.fail(peeked)

        return False

    def parse_peek_all(
        self,
        expression: ast.PeekAll,
        pairs: list[Pair[TupleRule]],
    ) -> bool:
        if self.stack is None:
            return True

        pos = self.pos
        length = len(self.stack)
        children: list[Pair[TupleRule]] = []

        for i, literal in enumerate(reversed(self.stack)):
            if not self.source.startswith(literal, pos):
                self.fail(literal)
                return False

            pos += len(literal)

            if i < length - 1:
                self.parse_trivia(children)

        self.pos = pos
        pairs.extend(children)
        return True

    def parse_pop(
        self,
        expression: ast.Pop,
        pairs: list[Pair[TupleRule]],
    ) -> bool:
        if self.stack is None:
            return False

        peeked = self.peek()

        if peeked is not None and self.source.startswith(peeked, self.pos):
            self.stack.pop()
            self.pos += len(peeked)
            return True

        if peeked:
            self.fail(peeked)

        return False

    def parse_pop_all(
        self,
        expression: ast.PopAll,
        pairs: list[Pair[TupleRule]],
    ) -> bool:
        if self.stack is None:
            return True

        pos = self.pos
        children: list[Pair[TupleRule]] = []
        length = len(self.stack)

        for i, literal in enumerate(reversed(self.stack)):
            if not self.source.startswith(literal, pos):
                self.fail(literal)
                return False

            pos += len(literal)

            if i < length - 1:
                self.parse_trivia(children)

        self.stack.clear()
        self.pos = pos
        pairs.extend(children)
        return True

    def parse_drop(
        self,
        expression: ast.Drop,
        pairs: list[Pair[TupleRule]],
    ) -> bool:
        if self.stack:
            self.stack.pop()
            return True

        self.fail("drop from empty stack")
        return False

    def parse_string(
        self,
        expression: ast.String,
        pairs: list[Pair[TupleRule]],
    ) -> bool:
        value = expression[1]
        if self.source.startswith(value, self.pos):
            self.pos += len(value)
            return True

        self.fail(json.dumps(value))
        return False

    def parse_ci_string(
        self,
        expression: ast.CiString,
        pairs: list[Pair[TupleRule]],
    ) -> bool:
        value = expression[1]
        if self.source[self.pos : self.pos + len(value)].lower() == value.lower():
            self.pos += len(value)
            return True

        self.fail(json.dumps(value))
        return False

    def parse_range(
        self,
        expression: ast.Range,
        pairs: list[Pair[TupleRule]],
    ) -> bool:
        if self.pos >= len(self.source):
            return False

        _, _, start, stop = expression
        ch = ord(self.source[self.pos])

        if ch >= ord(start) and ch <= ord(stop):
            self.pos += 1
            return True

        self.fail(f"{start!r}..{stop!r}")
        return False

    def parse_soi(
        self,
        expression: ast.Soi,
        pairs: list[Pair[TupleRule]],
    ) -> bool:
        return self.pos == 0

    def parse_eoi(
        self,
        expression: ast.Eoi,
        pairs: list[Pair[TupleRule]],
    ) -> bool:
        return self.pos >= len(self.source)

    def parse_skip_until(
        self,
        expression: ast.SkipUntil,
        pairs: list[Pair[TupleRule]],
    ) -> bool:
        s = self.source
        best_index = len(s)

        for sub in expression[1]:
            pos = s.find(sub, self.pos)
            if pos != -1 and pos < best_index:
                best_index = pos

        self.pos = best_index
        return True
