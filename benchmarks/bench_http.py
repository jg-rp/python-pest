import timeit

from pest import Interpreter, Parser
from pest._generate import tuple_rules

with open("tests/grammars/http.pest", encoding="utf-8") as fd:
    grammar = fd.read()

with open("benchmarks/requests.http", encoding="ascii") as fd:
    data = fd.read()


PARSER = Parser.from_grammar(grammar, optimizer=None)
OPTIMIZED = Parser.from_grammar(grammar)

INTERPRETER = Interpreter(tuple_rules(PARSER.rules))
OPTIMIZED_INTERPRETER = Interpreter(tuple_rules(OPTIMIZED.rules))


n_runs = 20
n_repeat = 3

t_unoptimized = min(
    timeit.repeat(
        'PARSER.parse("http", data)',
        globals={"PARSER": PARSER, "data": data},
        number=n_runs,
        repeat=n_repeat,
    )
)

t_optimized = min(
    timeit.repeat(
        'OPTIMIZED.parse("http", data)',
        globals={"OPTIMIZED": OPTIMIZED, "data": data},
        number=n_runs,
        repeat=n_repeat,
    )
)

t_interpreted = min(
    timeit.repeat(
        'PARSER.parse("http", data)',
        globals={"PARSER": INTERPRETER, "data": data},
        number=n_runs,
        repeat=n_repeat,
    )
)

t_interpreted_optimized = min(
    timeit.repeat(
        'PARSER.parse("http", data)',
        globals={"PARSER": OPTIMIZED_INTERPRETER, "data": data},
        number=n_runs,
        repeat=n_repeat,
    )
)

print("Unoptimized:               ", t_unoptimized)
print("Optimized:                 ", t_optimized)
print("Interpreted:               ", t_interpreted)
print("Interpreted and optimized: ", t_interpreted_optimized)
