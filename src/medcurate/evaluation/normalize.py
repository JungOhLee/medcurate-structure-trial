"""Strict, type-free comparison of displayed values. No tolerance, imputation or inference."""

from __future__ import annotations

import re
from datetime import date
from decimal import Decimal, localcontext

_NUMBER = re.compile(r"[+-]?(?:[0-9]+(?:\.[0-9]*)?|\.[0-9]+)(?:[eE][+-]?[0-9]{1,4})?")
_DAY = re.compile(r"([0-9]{4})([-./])([0-9]{1,2})\2([0-9]{1,2})(?:[ Tt]00:00:00(?:\.0+)?)?")
_BINARY = {k: Decimal(v) for v, tokens in enumerate((("n", "no", "false", "음성"),
                                                    ("y", "yes", "true", "양성"))) for k in tokens}


def number(text: str) -> Decimal | None:
    if _NUMBER.fullmatch(text):
        return Decimal(text)
    return None


def common(raw: str) -> str | Decimal:
    text = raw.strip().casefold()
    if text in _BINARY:
        return _BINARY[text]
    value = number(text)
    if value is not None:
        return value
    match = _DAY.fullmatch(text)
    if match:
        try:
            return date(int(match[1]), int(match[3]), int(match[4])).isoformat()
        except ValueError:
            pass
    return text


def normalize(raw: str, transform: dict | None = None) -> str | Decimal:
    if not transform:
        return common(raw)
    # Category lookup is literal, before trim, case-fold, numeric and binary folding.
    value = common(transform.get("map", {}).get(raw, raw))
    if "scale" in transform and isinstance(value, Decimal):
        scale = Decimal(str(transform["scale"]))
        # Decimal's default 28-digit context would round a long multiplication.
        with localcontext() as context:
            context.prec = len(value.as_tuple().digits) + len(scale.as_tuple().digits)
            return value * scale
    return value
