"""Форматирование чисел в русской нотации: 1 234 567,89.

AI-EDIT: DeepSeek V4.1 Flash Free | 2026-12-01 | Фильтры num / litres
"""
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP

from django import template

register = template.Library()


def _format(value, digits: int) -> str:
    try:
        number = Decimal(str(value))
    except (InvalidOperation, TypeError, ValueError):
        return value
    quant = Decimal(1).scaleb(-digits)
    number = number.quantize(quant, rounding=ROUND_HALF_UP)
    text = f"{number:,.{digits}f}"
    # 1,234,567.89 → 1 234 567,89
    return text.replace(",", "\u00a0").replace(".", ",")


@register.filter
def num(value, digits=2):
    """Денежный/дробный формат с группировкой разрядов."""
    return _format(value, int(digits))


@register.filter
def litres(value):
    """Литры целыми числами с группировкой разрядов."""
    return _format(value, 0)


@register.filter
def plain(value):
    """Число с точкой в качестве разделителя — для атрибутов HTML/JS."""
    try:
        return str(Decimal(str(value)))
    except (InvalidOperation, TypeError, ValueError):
        return value
