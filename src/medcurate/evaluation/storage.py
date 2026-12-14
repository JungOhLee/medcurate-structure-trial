"""Private, atomic artifacts. Compare hashes before replaying an alignment."""

from __future__ import annotations

import hashlib
import json
import os
import tempfile
from contextlib import contextmanager
from pathlib import Path


def strict_json(text: str):
    def unique(pairs):
        result = dict(pairs)
        if len(pairs) != len(result):
            raise ValueError("duplicate JSON key")
        return result

    def reject(_):
        raise ValueError("invalid JSON number")

    return json.loads(text, object_pairs_hook=unique, parse_constant=reject)


def load(path: Path):
    return strict_json(path.read_text(encoding="utf-8-sig"))


def compact(value) -> str:
    return json.dumps(value, ensure_ascii=False, allow_nan=False, separators=(",", ":"), sort_keys=True)


def digest(value) -> str:
    return hashlib.sha256(compact(value).encode()).hexdigest()


@contextmanager
def atomic(path: Path):
    path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as f:
        try:
            yield f
            f.close()
            os.replace(f.name, path)
        finally:
            Path(f.name).unlink(missing_ok=True)


def save(path: Path, value):
    with atomic(path) as output:
        output.write((json.dumps(value, ensure_ascii=False, allow_nan=False, indent=2) + "\n").encode())
