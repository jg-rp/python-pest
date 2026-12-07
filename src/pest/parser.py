from __future__ import annotations

from typing import TYPE_CHECKING, Protocol

from ._generate import generate_module
from ._state import State
from .exceptions import PestParsingError
from .grammar._builtin import BUILTIN_RULES
from .grammar._debug import tree_view
from .grammar._parser import Grammar
from .grammar.optimizer import Optimizer
from .pairs import Pair, Pairs

if TYPE_CHECKING:
    from .grammar._nodes import Rule


class _Optimizer(Protocol):
    def optimize(self, rules: dict[str, Rule]) -> dict[str, Rule]: ...


class Parser:
    __slots__ = ("doc", "rules")

    def __init__(self, rules: dict[str, Rule], doc: list[str]):
        self.rules = rules
        self.doc = doc

    @classmethod
    def from_grammar(
        cls, grammar: str, *, optimizer: _Optimizer | None = Optimizer
    ) -> Parser:
        """Parse a grammar definition and return a new `Parser` for it.

        Parameters
        ----------
        grammar
            Pest grammar.
        optimizer
            Pest rule optimizer.

        Returns
        -------
        parser
            A new parser instance for the given grammar.

        Raises
        ------
        PestGrammarSyntaxError
            If `grammar` is invalid.
        """
        rules, doc = Grammar.parse(grammar)
        rules = {**BUILTIN_RULES, **rules}

        if optimizer:
            rules = optimizer.optimize(rules)

        return cls(rules, doc)

    def parse(self, start_rule: str, text: str, *, start_pos: int = 0) -> Pairs[Rule]:
        """Parse `text` starting from `start_rule`.

        Parameters
        ----------
        start_rule
            The name of the rule to start parsing from.
        text
            The input text to parse.
        start_pos
            The position in the input text to start parsing from (default: 0).

        Returns
        -------
        pairs
            The parse tree.

        Raises
        ------
        KeyError
            If `start_rule` is not a valid rule name.
        PestParsingError
            If `text` cannot be parsed according to the grammar.
        """
        pairs: list[Pair[Rule]] = []
        state = State(self.rules, text, start_pos)

        if not self.rules[start_rule].parse(state, pairs):
            raise PestParsingError(
                source=text,
                furthest_pos=state.furthest_pos,
                furthest_expected=state.furthest_expected,
                furthest_unexpected=state.furthest_unexpected,
                furthest_stack=state.furthest_stack,
            )

        return Pairs(pairs)

    def __str__(self) -> str:
        doc = "".join(f"//!{line}\n" for line in self.doc) + "\n" if self.doc else ""
        return doc + "\n\n".join(str(rule) for rule in self.rules.values())

    def generate(self) -> str:
        """Return a generated parser as Python module source code.

        Returns
        -------
        module
            Generated Python source code for the parser.
        """
        return generate_module(self.rules)

    def tree_view(self) -> str:
        """Return a tree view for each rule in this grammar.

        Returns
        -------
        tree
            A string representation of the grammar's rule tree.
        """
        trees = [
            tree_view(rule)
            for rule in self.rules.values()
            if rule.name not in BUILTIN_RULES
        ]
        return "\n\n".join(trees)
