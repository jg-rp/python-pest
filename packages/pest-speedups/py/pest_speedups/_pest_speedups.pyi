from pest import Pair, TupleRule

def interpret(
    rules: dict[str, TupleRule],
    start_rule: str,
    text: str,
    start_pos: int,
    pair: type[Pair[TupleRule]],
) -> list[Pair[TupleRule]]: ...
