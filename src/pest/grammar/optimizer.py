from __future__ import annotations

from dataclasses import replace
from itertools import repeat
from typing import Callable, cast

import regex

from .._modifiers import SILENT
from ._builtin import BUILTIN_RULES
from ._nodes import (
    Any,
    Choice,
    CIString,
    Expression,
    Group,
    Ident,
    NegativePredicate,
    Optional,
    PositivePredicate,
    Push,
    Range,
    Regex,
    Repeat,
    RepeatExact,
    RepeatMax,
    RepeatMin,
    RepeatMinMax,
    RepeatOnce,
    Rule,
    Sequence_,
    SkipUntil,
    String,
)


class Optimizer:
    def __init__(self, rules: dict[str, Rule], *, debug: bool = False) -> None:
        self.rules = rules

    @classmethod
    def optimize(
        cls, rules: dict[str, Rule], *, debug: bool = False
    ) -> dict[str, Rule]:
        return cls(rules, debug=debug).optimize_()

    def optimize_(self) -> dict[str, Rule]:
        for name, rule in self.rules.items():
            self.rules[name] = replace(
                rule, expr=self.map_bottom_up(rule.expr, self._unroll)
            )

        for name, rule in self.rules.items():
            self.rules[name] = replace(
                rule, expr=self.map_bottom_up(rule.expr, self._inline_silent)
            )

        for name, rule in self.rules.items():
            self.rules[name] = replace(
                rule, expr=self.map_top_down(rule.expr, self._inline_builtin)
            )

        for name, rule in self.rules.items():
            self.rules[name] = replace(
                rule, expr=self.map_top_down(rule.expr, self._skip_until)
            )

        for name, rule in self.rules.items():
            self.rules[name] = replace(
                rule, expr=self.map_bottom_up(rule.expr, self._squash_choice)
            )

        # for name, rule in self.rules.items():
        #     self.rules[name] = replace(
        #         rule, expr=self.map_bottom_up(rule.expr, self._range_regex)
        #     )

        for name, rule in self.rules.items():
            self.rules[name] = replace(
                rule, expr=self.map_bottom_up(rule.expr, self._rep_neg_regex_any)
            )

        for name, rule in self.rules.items():
            self.rules[name] = replace(
                rule, expr=self.map_bottom_up(rule.expr, self._redundant_group)
            )

        for name, rule in self.rules.items():
            self.rules[name] = replace(
                rule, expr=self.map_bottom_up(rule.expr, self._neg_regex_any)
            )

        for name, rule in self.rules.items():
            self.rules[name] = replace(
                rule, expr=self.map_bottom_up(rule.expr, self._squash_regex_sequence)
            )

        whitespace = self.rules.get("WHITESPACE")
        if (
            whitespace
            and isinstance(whitespace.expr, Regex)
            and not whitespace.expr.pattern.pattern.endswith("+")
        ):
            whitespace.expr.pattern = regex.compile(
                f"{whitespace.expr.pattern.pattern}+"
            )

        # TODO: More squashing of repeat and sequence if no WHITESPACE and COMMENT

        return self.rules

    def _unroll(self, expression: Expression) -> Expression:
        """Transform Rep{Once,Exact,Min,Max,MinMax} to Seq.

        Example input:

        ```
        RepeatExact      'a{3}'
            └── Ident    'a'
        ```

        After an "unroll" pass we get a sequence.

        ```
        Sequence         'a ~ a ~ a'
            ├── Ident    'a'
            ├── Ident    'a'
            └── Ident    'a'
        ```
        """
        match expression:
            case RepeatOnce(expr=inner):
                if isinstance(inner, Group):
                    return Sequence_(expressions=[inner.expr, Repeat(expr=inner)])
                return Sequence_(expressions=[inner, Repeat(expr=inner)])

            case RepeatExact(expr=inner, n=n):
                return Sequence_(expressions=[inner] * n)

            case RepeatMin(expr=inner, n=n):
                return Sequence_(expressions=[*repeat(inner, n), Repeat(expr=inner)])

            case RepeatMax(expr=inner, n=n):
                return Sequence_(expressions=[Optional(expr=inner)] * n)

            case RepeatMinMax(expr=inner, m=m, n=n):
                return Sequence_(expressions=[inner] * m + [Optional(expr=inner)] * n)

            case _:
                return expression

    def _skip_until(self, expression: Expression) -> Expression:
        """Transform Rep-NegPred-Any into a SkipUntil expression.

        Example Input:

        ```
        Repeat                                '(!("a" | "b") ~ ANY)*'
            └── Group                         '(!("a" | "b") ~ ANY)'
                └── Sequence                  '!("a" | "b") ~ ANY'
                    ├── NegativePredicate     '!("a" | "b")'
                    │   └── Group             '("a" | "b")'
                    │       └── Choice        '"a" | "b"'
                    │           ├── String    '"a"'
                    │           └── String    '"b"'
                    └── Any                   'ANY'
                        └── _Any              'ANY'
        ```

        After a "skip" pass we get a single, optimized `SkipUntil` expression.

        ```
        SkipUntil                             '(!("a" | "b") ~ ANY)*'
        ```
        """
        match expression:
            case Repeat(
                expr=Group(
                    expr=Sequence_(
                        expressions=[
                            NegativePredicate(expr=inner),
                            Any() | Ident(name="ANY"),
                        ]
                    )
                )
            ):
                if new_expr := self._skip(inner, []):
                    return new_expr

            case _:
                pass

        return expression

    def _inline_builtin(self, expression: Expression) -> Expression:
        """Inline built-in rules."""
        match expression:
            case Rule(name=name, modifier=modifier, expr=expr):
                if name in BUILTIN_RULES and modifier & SILENT:
                    return expr

            case _:
                pass

        return expression

    def _inline_silent(self, expression: Expression) -> Expression:
        """Inline silent rules."""
        match expression:
            case Ident(name=name):
                rule = self.rules[name]
                if rule.modifier & SILENT:
                    return rule.expr

            case _:
                pass

        return expression

    def _squash_choice(self, expression: Expression) -> Expression:
        if type(expression) is not Choice:
            return expression

        choices = self._squash(expression.expressions, [])

        if not choices:
            return expression

        parts: list[str] = []

        for expr in choices:
            match expr:
                case String(value=value):
                    parts.append(regex.escape(value))
                case CIString(value=value):
                    parts.append(f"(?i:{regex.escape(value)})")
                case Range(start=start, stop=stop):
                    parts.append(f"[{regex.escape(start)}-{regex.escape(stop)}]")
                case regex.Pattern():
                    parts.append(expr.pattern)

        return Regex(pattern=regex.compile("(?:" + "|".join(parts) + ")"))

    def _range_regex(self, expression: Expression) -> Expression:
        match expression:
            case Range(start=start, stop=stop):
                return Regex(
                    pattern=regex.compile(
                        f"[{regex.escape(start)}-{regex.escape(stop)}]"
                    )
                )

            case _:
                pass

        return expression

    def _rep_neg_regex_any(self, expression: Expression) -> Expression:
        match expression:
            case Repeat(
                expr=Group(
                    expr=Sequence_(
                        expressions=[
                            NegativePredicate(expr=Regex(pattern=pattern))
                            | NegativePredicate(
                                expr=Group(expr=Regex(pattern=pattern))
                            ),
                            Any() | Ident(name="ANY"),
                        ]
                    )
                )
            ):
                return Regex(pattern=regex.compile(rf"(?:(?!{pattern.pattern}).)*"))

            case _:
                pass

        return expression

    def _neg_regex_any(self, expression: Expression) -> Expression:
        match expression:
            case Sequence_(
                expressions=[
                    NegativePredicate(expr=Regex(pattern=pattern)),
                    Any() | Ident(name="ANY"),
                ]
            ):
                return Regex(pattern=regex.compile(rf"(?:(?!{pattern.pattern}).)"))

            case _:
                pass

        return expression

    def _redundant_group(self, expression: Expression) -> Expression:
        match expression:
            case Group(expr=expr, tag=tag):
                if not tag:
                    return expr

            case _:
                pass

        return expression

    def _squash_regex_sequence(self, expression: Expression) -> Expression:
        match expression:
            case Sequence_(expressions=expressions) if all(
                isinstance(e, Regex) for e in expressions
            ):
                expressions_ = cast("list[Regex]", expressions)
                patterns: list[str] = []

                for expr in expressions_:
                    pattern = expr.pattern.pattern
                    if pattern.startswith("(?:"):
                        patterns.append(pattern)
                    else:
                        patterns.append(f"(?:{pattern})")

                return Regex(pattern=regex.compile("(?:" + "".join(patterns) + ")"))

            case _:
                pass

        return expression

    def _skip(self, expression: Expression, subs: list[str]) -> SkipUntil | None:
        """Recursive helper for the "skip until" optimization."""
        match expression:
            case Group(expr=expr):
                return self._skip(expr, subs)

            case Choice(expressions=expressions):
                for expr in expressions:
                    if self._skip(expr, subs):
                        continue
                    return None
                return SkipUntil(subs=subs)

            case SkipUntil():
                subs.extend(expression.subs)
                return SkipUntil(subs=subs)

            case String(value=value):
                subs.append(value)
                return SkipUntil(subs=subs)

            case Ident(name=name):
                if rule := self.rules.get(name):
                    return self._skip(rule.expr, subs)

            case Rule(expr=expr):
                return self._skip(expr, subs)

            case _:
                pass

        return None

    def _squash(
        self,
        expressions: list[Expression],
        choices: list[String | CIString | Range | regex.Pattern[str]],
    ) -> list[String | CIString | Range | regex.Pattern[str]] | None:
        for expr in expressions:
            match expr:
                case String() | CIString() | Range():
                    choices.append(expr)

                case Regex(pattern=pattern):
                    choices.append(pattern)

                case Choice(expressions=exprs):
                    self._squash(exprs, choices)

                case _:
                    return None

        return choices

    def map_bottom_up(
        self, expression: Expression, func: Callable[[Expression], Expression]
    ) -> Expression:
        """Apply `func` in a post order tree traversal of `expression`."""
        match expression:
            case Sequence_() | Choice():
                expr: Expression = replace(
                    expression,
                    expressions=[
                        self.map_bottom_up(c, func) for c in expression.expressions
                    ],
                )
            case (
                Group()
                | NegativePredicate()
                | PositivePredicate()
                | Optional()
                | Push()
                | Repeat()
                | RepeatExact()
                | RepeatMax()
                | RepeatMin()
                | RepeatMinMax()
                | RepeatOnce()
                | Rule()
            ):
                expr = replace(
                    expression, expr=self.map_bottom_up(expression.expr, func)
                )
            case _:
                expr = expression

        return func(expr)

    def map_top_down(
        self, expression: Expression, func: Callable[[Expression], Expression]
    ) -> Expression:
        """Apply `func` in a pre order tree traversal of `expression`."""
        expr = func(expression)

        match expr:
            case Sequence_() | Choice():
                return replace(
                    expr,
                    expressions=[self.map_top_down(c, func) for c in expr.expressions],
                )
            case (
                Group()
                | NegativePredicate()
                | PositivePredicate()
                | Optional()
                | Push()
                | Repeat()
                | RepeatMax()
                | RepeatMin()
                | RepeatMinMax()
                | RepeatOnce()
            ):
                return replace(expr, expr=self.map_top_down(expr.expr, func))
            case _:
                return expr
