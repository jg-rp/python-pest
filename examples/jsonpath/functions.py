from __future__ import annotations

from typing import TYPE_CHECKING, Any, Literal, Protocol

import regex as re

from ._iregexp import check_iregexp, map_iregexp
from .nothing import NOTHING, Nothing

if TYPE_CHECKING:
    from collections.abc import Sequence, Sized

    from .node import JSONPathNodeList

LOGICAL_TYPE: Literal[1] = 1
NODES_TYPE: Literal[2] = 2
VALUE_TYPE: Literal[3] = 3

type ExpressionType = Literal[1, 2, 3]
"""An integer indicating a function extension argument type or return type."""


class FunctionExtension(Protocol):
    """Base class for typed function extensions."""

    @property
    def arg_types(self) -> Sequence[ExpressionType]:
        """Argument types expected by the filter function."""
        ...

    @property
    def return_type(self) -> ExpressionType:
        """The type of the value returned by the filter function."""
        ...

    def __call__(self, *args: Any, **kwds: Any) -> Any:
        """Called the filter function."""
        ...


class Count:
    arg_types: Sequence[ExpressionType] = [NODES_TYPE]
    return_type: ExpressionType = VALUE_TYPE

    def __call__(self, node_list: JSONPathNodeList) -> int:
        """Return the number of nodes in the node list."""
        return len(node_list)


class Length:
    arg_types: Sequence[ExpressionType] = [VALUE_TYPE]
    return_type: ExpressionType = VALUE_TYPE

    def __call__(self, obj: Sized) -> int | Nothing:
        """Return an object's length.

        If the object does not have a length, the special _Nothing_ value is
        returned.
        """
        try:
            return len(obj)
        except TypeError:
            return NOTHING


class Match:
    arg_types: Sequence[ExpressionType] = [VALUE_TYPE, VALUE_TYPE]
    return_type: ExpressionType = LOGICAL_TYPE

    def __call__(self, string: str, pattern: object) -> bool:
        """Return `True` if _string_ matches _pattern_, or `False` otherwise."""
        if not isinstance(pattern, str):
            return False

        if not check_iregexp(pattern):
            # Silently return False for invalid patterns.
            return False

        try:
            # re.fullmatch caches compiled patterns internally
            return bool(
                re.fullmatch(  # pyright: ignore[reportUnknownMemberType]
                    map_iregexp(
                        pattern,
                        escape_anchors=False,
                        wrap=False,
                    ),
                    string,
                )
            )
        except (TypeError, re.error):
            return False


class Search:
    arg_types: Sequence[ExpressionType] = [VALUE_TYPE, VALUE_TYPE]
    return_type: ExpressionType = LOGICAL_TYPE

    def __call__(self, string: str, pattern: object) -> bool:
        """Return `True` if _string_ contains _pattern_, or `False` otherwise."""
        if not isinstance(pattern, str):
            return False

        if not check_iregexp(pattern):
            # Silently return False for invalid patterns.
            return False

        try:
            # re.search caches compiled patterns internally
            return bool(
                re.search(  # pyright: ignore[reportUnknownMemberType]
                    map_iregexp(
                        pattern,
                        escape_anchors=False,
                        wrap=False,
                    ),
                    string,
                )
            )
        except (TypeError, re.error):
            return False


class Value:
    arg_types: Sequence[ExpressionType] = [NODES_TYPE]
    return_type: ExpressionType = VALUE_TYPE

    def __call__(self, nodes: JSONPathNodeList) -> object:
        """Return the first node in a node list if it has only one item."""
        if len(nodes) == 1:
            return nodes[0].value
        return NOTHING
