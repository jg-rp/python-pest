from ._nodes import (
    Choice,
    Expression,
    Group,
    NegativePredicate,
    Optional,
    PositivePredicate,
    Push,
    Repeat,
    RepeatExact,
    RepeatMax,
    RepeatMin,
    RepeatMinMax,
    RepeatOnce,
    Rule,
    Sequence_,
)


def tree_view(expression: Expression) -> str:
    """Return an ASCII tree view of `expression` and its children."""
    # (prefix, connector, class_name, repr_value)
    nodes: list[tuple[str, str, str, str]] = []

    def collect(
        node: Expression,
        prefix: str = "",
        *,
        is_last: bool = True,
    ) -> None:
        connector = "" if prefix == "" else ("└── " if is_last else "├── ")

        nodes.append(
            (
                prefix,
                connector,
                node.__class__.__name__,
                repr(str(node)),
            )
        )

        child_prefix = prefix + ("    " if is_last else "│   ")

        match node:
            case Sequence_() | Choice():
                children = node.expressions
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
                children = [node.expr]
            case _:
                children = []

        for i, child in enumerate(children):
            last = i == len(children) - 1
            collect(child, child_prefix, is_last=last)

    collect(expression)

    # Find maximum width of the left-hand side
    widths = [len(prefix + connector + cls) for prefix, connector, cls, _ in nodes]
    max_width = max(widths) if widths else 0

    # Build aligned lines
    lines: list[str] = []
    for (prefix, connector, cls, val), width in zip(nodes, widths, strict=True):
        left = prefix + connector + cls
        padding = " " * (max_width - width + 4)  # +4 for spacing column
        lines.append(left + padding + val)

    return "\n".join(lines)
