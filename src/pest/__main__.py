import argparse
import sys

from pest import Optimizer, Parser, PestGrammarError, __version__


class DescriptionHelpFormatter(
    argparse.RawDescriptionHelpFormatter,
    argparse.ArgumentDefaultsHelpFormatter,
):
    """Raw epilog formatter with defaults."""


_EPILOG = """\
Example usage:
  Read a grammar from grammar.pest and output to parser.py.
  $ python -m pest -f grammar.pest -o parser.py
"""


def setup_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog=sys.argv[0],
        formatter_class=DescriptionHelpFormatter,
        description=("Generate Python code for a Pest parser."),
        epilog=_EPILOG,
    )

    parser.add_argument(
        "-v",
        "--version",
        action="version",
        version=f"python-pest, version {__version__}",
        help="show the version and exit.",
    )

    parser.add_argument(
        "-f",
        "--file",
        metavar="GRAMMAR",
        default="-",
        help="File to read Pest grammar from.",
    )

    parser.add_argument(
        "-o",
        "--output",
        default="-",
        help=("File to write generated Python code to."),
    )

    group = parser.add_mutually_exclusive_group()

    group.add_argument(
        "--optimize",
        action="store_true",
        default=True,
        help=("Optimize grammar rules before code generation."),
    )

    group.add_argument(
        "--no-optimize",
        action="store_true",
        default=False,
        help="Disable grammar rule optimization.",
    )

    parser.set_defaults(func=handle_generate)

    return parser


def handle_generate(args: argparse.Namespace) -> None:
    if args.file == "-":
        grammar = sys.stdin.read()
    else:
        with open(args.file, encoding="utf-8") as fd:
            grammar = fd.read()

    optimizer = None if args.no_optimize else Optimizer

    try:
        parser = Parser.from_grammar(grammar, optimizer=optimizer)
    except PestGrammarError as err:
        sys.stderr.write(f"syntax error: {err}\n")
        sys.exit(1)

    if args.output == "-":
        sys.stdout.write(parser.generate())
    else:
        with open(args.output, "w", encoding="utf-8") as of:
            of.write(parser.generate())


def main() -> None:
    parser = setup_parser()
    args = parser.parse_args()
    args.func(args)


if __name__ == "__main__":
    main()
