import timeit

from pest import Parser

with open("tests/grammars/toml.pest", encoding="utf-8") as fd:
    grammar = fd.read()

with open("tests/examples/example.toml", encoding="utf-8") as fd:
    data = fd.read()

unoptimized_toml_parser = Parser.from_grammar(grammar, optimize=False)
optimized_toml_parser = Parser.from_grammar(grammar, optimize=True)


def run_optimized() -> None:
    optimized_toml_parser.parse("toml", data)


def run_unoptimized() -> None:
    unoptimized_toml_parser.parse("toml", data)


n_runs = 100
n_repeat = 3

t_optimized = min(timeit.repeat(run_optimized, number=n_runs, repeat=n_repeat))
print("\nOptimized:             ", t_optimized)

t_unoptimized = min(timeit.repeat(run_unoptimized, number=n_runs, repeat=n_repeat))
print("Unoptimized:           ", t_unoptimized)
