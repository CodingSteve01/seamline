"""Command line: parse arguments, call adapters and domain, print. No rules live here."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from starter.adapters.files import read_text
from starter.domain.words import top_words


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="starter", description="Print the most frequent words of a file.")
    parser.add_argument("file", type=Path)
    parser.add_argument("--top", type=int, default=10)
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        text = read_text(args.file)
    except OSError as error:
        print(f"starter: {error}", file=sys.stderr)
        return 2
    for entry in top_words(text, args.top):
        print(f"{entry.count:6}  {entry.word}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
