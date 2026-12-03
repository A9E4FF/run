"""Opening-book start positions for the Hub match runner.

A *book file* is a plain text list of start positions, one FEN per line, as
written by ``scan/tools/bookdump`` from Scan's Frisian opening book (thousands
of balanced openings).  Unlike a short hand-made list, a book is meant to be
*sampled*: the match uses ``--samples N`` random positions from it, chosen with
``--seed`` (or a fresh random seed with ``--seed random``).  The seed that was
used is printed and kept in the report so the same openings can be replayed.

SPDX-License-Identifier: GPL-3.0-only
"""
from __future__ import annotations

from pathlib import Path
import secrets

from tools.testbench import start_positions as starts


def load_book(path) -> list[dict]:
    """Read a book file (one FEN per line) into start-position records."""
    text = Path(path).read_text(encoding="utf-8-sig")
    items = starts.parse_text(text)
    book_name = Path(path).stem
    for number, item in enumerate(items, 1):
        item["name"] = f"{book_name} #{number}"
        item["source"] = f"book: {Path(path).name}"
    return items


def parse_seed(value) -> int:
    """``"7"`` -> 7; ``"random"`` (or empty) -> a fresh seed in 0..2**31-1."""
    text = str(value).strip().lower()
    if text in ("", "random", "r"):
        return secrets.randbelow(2 ** 31)
    return int(text)


def require_samples(positions: list[dict], samples: int, *, from_book: bool) -> None:
    """A book has thousands of lines; playing all of them is almost never meant."""
    if from_book and samples == 0 and len(positions) > 200:
        raise ValueError(
            f"the book has {len(positions)} positions; set Samples (--samples) "
            "to the number of openings to play")
