# pyright: reportOperatorIssue=false
# pyright: reportUnknownArgumentType=false
# pyright: reportArgumentType=false
# pyright: reportUnknownVariableType=false
# pyright: reportAttributeAccessIssue=false
# pyright: reportIndexIssue=false
# pyright: reportUnknownMemberType=false
from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING

from .functions import NODES_TYPE
from .node import JSONPathNodeList
from .nothing import NOTHING
from .serialize import canonical_string

if TYPE_CHECKING:
    from collections.abc import Iterable, Iterator, Sequence

    from pest import EitherRule, Pair

    from .functions import FunctionExtension
    from .node import JSONPathNode
    from .query import JSONPathQuery

type Segment = ChildSegment | DescendantSegment


@dataclass(slots=True)
class ChildSegment:
    token: Pair[EitherRule]
    selectors: list[Selector]

    def resolve(self, nodes: Iterable[JSONPathNode]) -> Iterator[JSONPathNode]:
        """Apply this segment to each `JSONPathNode` in _nodes_."""
        for node in nodes:
            for selector in self.selectors:
                yield from selector.resolve(node)

    def __str__(self) -> str:
        return f"[{', '.join(str(itm) for itm in self.selectors)}]"


@dataclass(slots=True)
class DescendantSegment:
    token: Pair[EitherRule]
    selectors: list[Selector]

    def resolve(self, nodes: Iterable[JSONPathNode]) -> Iterator[JSONPathNode]:
        """Select descendants of each node in _nodes_."""
        for node in nodes:
            for _node in self._visit(node):
                for selector in self.selectors:
                    yield from selector.resolve(_node)

    def _visit(self, node: JSONPathNode, depth: int = 1) -> Iterable[JSONPathNode]:
        """Depth-first, pre-order node traversal."""
        yield node

        if isinstance(node.value, dict):
            for name, val in node.value.items():
                if isinstance(val, (dict, list)):
                    _node = node.new_child(val, name)
                    yield from self._visit(_node, depth + 1)
        elif isinstance(node.value, list):
            for i, element in enumerate(node.value):
                if isinstance(element, (dict, list)):
                    _node = node.new_child(element, i)
                    yield from self._visit(_node, depth + 1)


type Selector = (
    NameSelector | IndexSelector | WildcardSelector | SliceSelector | FilterSelector
)


@dataclass(slots=True)
class NameSelector:
    token: Pair[EitherRule]
    name: str

    def __str__(self) -> str:
        return canonical_string(self.name)

    def resolve(self, node: JSONPathNode) -> Iterator[JSONPathNode]:
        if isinstance(node.value, dict) and self.name in node.value:
            yield node.new_child(node.value[self.name], self.name)


@dataclass(slots=True)
class IndexSelector:
    token: Pair[EitherRule]
    index: int

    def __str__(self) -> str:
        return str(self.index)

    def _normalized_index(self, obj: Sequence[object]) -> int:
        if self.index < 0 and len(obj) >= abs(self.index):
            return len(obj) + self.index
        return self.index

    def resolve(self, node: JSONPathNode) -> Iterator[JSONPathNode]:
        obj = node.value
        index = self.index

        if isinstance(obj, list) and len(obj) >= abs(index) + int(index >= 0):
            if index < 0 and len(obj) >= abs(index):
                index = len(obj) + index

            yield node.new_child(obj[index], index)


@dataclass(slots=True)
class SliceSelector:
    token: Pair[EitherRule]
    slice: slice

    def __str__(self) -> str:
        stop = self.slice.stop if self.slice.stop is not None else ""
        start = self.slice.start if self.slice.start is not None else ""
        step = self.slice.step if self.slice.step is not None else "1"
        return f"{start}:{stop}:{step}"

    def resolve(self, node: JSONPathNode) -> Iterator[JSONPathNode]:
        obj = node.value

        if isinstance(obj, list) and self.slice.step != 0:
            for idx, element in zip(
                range(*self.slice.indices(len(obj))),
                obj[self.slice],
                strict=False,
            ):
                yield node.new_child(element, idx)


@dataclass(slots=True)
class WildcardSelector:
    token: Pair[EitherRule]

    def __str__(self) -> str:
        return "*"

    def resolve(self, node: JSONPathNode) -> Iterator[JSONPathNode]:
        """Apply this selector to `node`."""
        if isinstance(node.value, dict):
            for name, val in node.value.items():
                yield node.new_child(val, name)

        elif isinstance(node.value, list):
            for i, element in enumerate(node.value):
                yield node.new_child(element, i)


@dataclass(slots=True)
class FilterSelector:
    token: Pair[EitherRule]
    expression: Expression

    def __str__(self) -> str:
        return f"?{self.expression}"

    def resolve(self, node: JSONPathNode) -> Iterator[JSONPathNode]:
        if isinstance(node.value, dict):
            for name, val in node.value.items():
                if truthy(self.expression.evaluate(name, val, node.root)):
                    yield node.new_child(val, name)

        elif isinstance(node.value, list):
            for i, element in enumerate(node.value):
                if truthy(self.expression.evaluate(i, element, node.root)):
                    yield node.new_child(element, i)


type Expression = (
    AbsoluteQuery
    | AndExpr
    | BoolExpr
    | EqExpr
    | FloatExpr
    | FunctionExpr
    | GeExpr
    | GtExpr
    | IntExpr
    | LeExpr
    | LtExpr
    | NeExpr
    | NotExpr
    | NullExpr
    | OrExpr
    | RelativeQuery
    | StringExpr
    | GroupExpr
)


@dataclass(slots=True)
class AbsoluteQuery:
    token: Pair[EitherRule]
    query: JSONPathQuery

    def evaluate(
        self, current_key: int | str, current_value: object, root_value: object
    ) -> object:
        return JSONPathNodeList(self.query.find(root_value))


@dataclass(slots=True)
class AndExpr:
    token: Pair[EitherRule]
    left: Expression
    right: Expression

    def evaluate(
        self, current_key: int | str, current_value: object, root_value: object
    ) -> object:
        return truthy(
            self.left.evaluate(current_key, current_value, root_value)
        ) and truthy(self.right.evaluate(current_key, current_value, root_value))


@dataclass(slots=True)
class BoolExpr:
    token: Pair[EitherRule]
    value: bool

    def evaluate(
        self, current_key: int | str, current_value: object, root_value: object
    ) -> object:
        return self.value


@dataclass(slots=True)
class EqExpr:
    token: Pair[EitherRule]
    left: Expression
    right: Expression

    def evaluate(
        self, current_key: int | str, current_value: object, root_value: object
    ) -> object:
        left_ = self.left.evaluate(current_key, current_value, root_value)
        right_ = self.right.evaluate(current_key, current_value, root_value)
        return eq(left_, right_)


@dataclass(slots=True)
class FloatExpr:
    token: Pair[EitherRule]
    value: float

    def evaluate(
        self, current_key: int | str, current_value: object, root_value: object
    ) -> object:
        return self.value


@dataclass(slots=True)
class FunctionExpr:
    token: Pair[EitherRule]
    name: str
    args: list[Expression]
    func: FunctionExtension

    def evaluate(
        self, current_key: int | str, current_value: object, root_value: object
    ) -> object:
        args_ = [
            arg.evaluate(
                current_key,
                current_value,
                root_value,
            )
            for arg in self.args
        ]

        for i, arg in enumerate(args_):
            if (
                isinstance(arg, JSONPathNodeList)
                and self.func.arg_types[i] != NODES_TYPE
            ):
                if len(arg) == 0:
                    # If the query results in an empty nodelist, the
                    # argument is the special result Nothing.
                    args_[i] = NOTHING
                elif len(arg) == 1:
                    # If the query results in a nodelist consisting of a
                    # single node, the argument is the value of the node.
                    args_[i] = arg[0].value

        return self.func(*args_)


@dataclass(slots=True)
class GeExpr:
    token: Pair[EitherRule]
    left: Expression
    right: Expression

    def evaluate(
        self, current_key: int | str, current_value: object, root_value: object
    ) -> object:
        left_ = self.left.evaluate(current_key, current_value, root_value)
        right_ = self.right.evaluate(current_key, current_value, root_value)
        return lt(right_, left_) or eq(left_, right_)


@dataclass(slots=True)
class GtExpr:
    token: Pair[EitherRule]
    left: Expression
    right: Expression

    def evaluate(
        self, current_key: int | str, current_value: object, root_value: object
    ) -> object:
        left_ = self.left.evaluate(current_key, current_value, root_value)
        right_ = self.right.evaluate(current_key, current_value, root_value)
        return lt(right_, left_)


@dataclass(slots=True)
class IntExpr:
    token: Pair[EitherRule]
    value: int

    def evaluate(
        self, current_key: int | str, current_value: object, root_value: object
    ) -> object:
        return self.value


@dataclass(slots=True)
class LeExpr:
    token: Pair[EitherRule]
    left: Expression
    right: Expression

    def evaluate(
        self, current_key: int | str, current_value: object, root_value: object
    ) -> object:
        left_ = self.left.evaluate(current_key, current_value, root_value)
        right_ = self.right.evaluate(current_key, current_value, root_value)
        return lt(left_, right_) or eq(left_, right_)


@dataclass(slots=True)
class LtExpr:
    token: Pair[EitherRule]
    left: Expression
    right: Expression

    def evaluate(
        self, current_key: int | str, current_value: object, root_value: object
    ) -> object:
        left_ = self.left.evaluate(current_key, current_value, root_value)
        right_ = self.right.evaluate(current_key, current_value, root_value)
        return lt(left_, right_)


@dataclass(slots=True)
class NeExpr:
    token: Pair[EitherRule]
    left: Expression
    right: Expression

    def evaluate(
        self, current_key: int | str, current_value: object, root_value: object
    ) -> object:
        left_ = self.left.evaluate(current_key, current_value, root_value)
        right_ = self.right.evaluate(current_key, current_value, root_value)
        return not eq(left_, right_)


@dataclass(slots=True)
class NotExpr:
    token: Pair[EitherRule]
    right: Expression

    def evaluate(
        self, current_key: int | str, current_value: object, root_value: object
    ) -> object:
        return not truthy(self.right.evaluate(current_key, current_value, root_value))


@dataclass(slots=True)
class NullExpr:
    token: Pair[EitherRule]

    def evaluate(
        self, current_key: int | str, current_value: object, root_value: object
    ) -> object:
        return None


@dataclass(slots=True)
class OrExpr:
    token: Pair[EitherRule]
    left: Expression
    right: Expression

    def evaluate(
        self, current_key: int | str, current_value: object, root_value: object
    ) -> object:
        return truthy(
            self.left.evaluate(current_key, current_value, root_value)
        ) or truthy(self.right.evaluate(current_key, current_value, root_value))


@dataclass(slots=True)
class RelativeQuery:
    token: Pair[EitherRule]
    query: JSONPathQuery

    def evaluate(
        self, current_key: int | str, current_value: object, root_value: object
    ) -> object:
        return self.query.find(current_value)


@dataclass(slots=True)
class StringExpr:
    token: Pair[EitherRule]
    value: str

    def evaluate(
        self, current_key: int | str, current_value: object, root_value: object
    ) -> object:
        return self.value


@dataclass(slots=True)
class GroupExpr:
    token: Pair[EitherRule]
    expr: Expression

    def evaluate(
        self, current_key: int | str, current_value: object, root_value: object
    ) -> object:
        return self.expr.evaluate(current_key, current_value, root_value)


def truthy(obj: object) -> bool:
    if isinstance(obj, JSONPathNodeList):
        return len(obj) > 0
    if obj is NOTHING:
        return False
    if obj is None:
        return True
    return bool(obj)


def eq(left: object, right: object) -> bool:
    if type(left) is JSONPathNodeList:
        if len(left) == 0:
            left = NOTHING
        elif len(left) == 1:
            left = left[0].value
        else:
            return False

    if type(right) is JSONPathNodeList:
        if len(right) == 0:
            right = NOTHING
        elif len(right) == 1:
            right = right[0].value
        else:
            return False

    if left is NOTHING and right is NOTHING:
        return True

    # Remember 1 == True and 0 == False in Python
    if isinstance(left, bool):
        return isinstance(right, bool) and left == right

    if isinstance(right, bool):
        return False

    return left == right


def lt(left: object, right: object) -> bool:
    if type(left) is JSONPathNodeList:
        if len(left) == 1:
            left = left[0].value
        else:
            return False

    if type(right) is JSONPathNodeList:
        if len(right) == 1:
            right = right[0].value
        else:
            return False

    if isinstance(left, bool) or isinstance(right, bool):
        return False

    if isinstance(left, str) and isinstance(right, str):
        return left < right

    if isinstance(left, (int, float)) and isinstance(right, (int, float)):
        return left < right

    return False
