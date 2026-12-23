"""Shared normalization and parsing helpers for recipe-data validation."""

from __future__ import annotations

from decimal import Decimal, InvalidOperation
from typing import Any

from .models import QualityFinding, Severity


def clean_text(value: Any) -> str:
    return "" if value is None else str(value).strip()


def optional_decimal(value: Any) -> Decimal | str | None:
    if value is None:
        return None
    if isinstance(value, bool):
        return str(value).strip().lower()
    text = str(value).strip()
    if not text:
        return None
    try:
        number = Decimal(text)
    except InvalidOperation:
        return text
    if not number.is_finite():
        return text
    return number


def optional_float(value: Any) -> float | None:
    number = optional_decimal(value)
    return float(number) if isinstance(number, Decimal) else None


def parse_positive_servings(raw: str) -> int | None:
    number = optional_decimal(raw)
    if not isinstance(number, Decimal) or number <= 0:
        return None
    if number != number.to_integral_value():
        return None
    return int(number)


def parse_int(value: Any) -> int | None:
    number = optional_decimal(value)
    if not isinstance(number, Decimal) or number != number.to_integral_value():
        return None
    return int(number)


def normalise_text(value: Any) -> str | None:
    text = clean_text(value)
    return text or None


def evidence_finding(
    code: str,
    message: str,
    examples: list[str],
    *,
    severity: Severity = Severity.WARNING,
) -> QualityFinding | None:
    if not examples:
        return None
    return QualityFinding(
        code=code,
        severity=severity,
        message=message,
        examples=tuple(examples[:25]),
    )
