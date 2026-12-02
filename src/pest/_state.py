from __future__ import annotations

from contextlib import contextmanager
from typing import TYPE_CHECKING, Generator

from ._stack import Stack

if TYPE_CHECKING:
    from collections.abc import Sequence

    from .grammar._nodes import Rule
    from .pairs import Pair


class State:
    __slots__ = (
        "_suppress_failures",
        "_trivia",
        "atomic_depth",
        "furthest_expected",
        "furthest_pos",
        "furthest_stack",
        "furthest_unexpected",
        "neg_pred_depth",
        "pos_history",
        "pos",
        "rule_stack",
        "rules",
        "source",
        "stack",
        "tags",
    )

    def __init__(self, rules: dict[str, Rule], text: str, start_pos: int) -> None:
        self.rules = rules
        self.source = text

        self.pos = start_pos
        self.pos_history: list[int] = []

        self.rule_stack: list[Rule] = []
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
        self.furthest_stack: list[Rule] = []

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
        rule_name = rule_name or self.rule_stack[-1].name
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
    def tag(self, tag_: str) -> Generator[State, None, None]:
        self.tags.append(tag_)
        yield self
        if self.tags:
            self.tags.pop()

    def parse_trivia(self, pairs: list[Pair[Rule]]) -> bool:
        if not self._trivia or self.atomic_depth > 0:
            return False

        whitespace_rule = self.rules.get("WHITESPACE")
        comment_rule = self.rules.get("COMMENT")

        children: list[Pair[Rule]] = []
        matched = False

        self._suppress_failures = True

        while True:
            found = False

            if whitespace_rule:
                if whitespace_rule.parse(self, children):
                    matched = found = True
                    pairs.extend(children)

                children.clear()

            if comment_rule:
                self.checkpoint()

                if comment_rule.parse(self, children):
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
