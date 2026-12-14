"""Small CSV helpers shared by the contract checker and the scorers. Standard library only.

Hospital extracts are usually UTF-8 with a BOM, sometimes CP949; agent outputs may be either. Free-text cells can be
long and contain line breaks, so files are always read with the csv module, never line by line.
"""

from __future__ import annotations

import csv
import re
import sys
from pathlib import Path

ENCODINGS = ("utf-8-sig", "cp949")
csv.field_size_limit(sys.maxsize)


def _open_text(path: Path):
    """Return (text, encoding) using the first encoding that decodes the whole file."""
    raw = Path(path).read_bytes()
    for enc in ENCODINGS:
        try:
            return raw.decode(enc), enc
        except UnicodeDecodeError:
            continue
    raise ValueError(f"{path}: not decodable as {' or '.join(ENCODINGS)}")


def read_csv(path: Path) -> tuple[list[str], list[list[str]], str]:
    """Return (header, rows, encoding). Header cells are stripped of surrounding whitespace."""
    text, enc = _open_text(path)
    records = list(csv.reader(text.splitlines(keepends=True)))
    if not records:
        return [], [], enc
    header = [h.strip() for h in records[0]]
    return header, records[1:], enc


def read_header(path: Path) -> list[str]:
    """Only the first CSV record (the header) of a file, decoded with the first encoding that works on it."""
    with open(path, "rb") as f:
        head = f.read(1 << 20)
    for enc in ENCODINGS:
        try:
            text = head.decode(enc)
            break
        except UnicodeDecodeError:
            continue
    else:
        text = head.decode("utf-8", errors="replace")
    first = next(csv.reader(text.splitlines(keepends=True)), [])
    return [h.strip() for h in first]


_INT_FLOAT = re.compile(r"^[+-]?\d+\.0+$")


def norm_value(value: str | None) -> str:
    """Canonical form for IDs and codes: trimmed, and '12.0' -> '12' (spreadsheets turn integer IDs into floats)."""
    v = (value or "").strip().lstrip("﻿")
    if _INT_FLOAT.match(v):
        v = v.split(".", 1)[0]
    return v
