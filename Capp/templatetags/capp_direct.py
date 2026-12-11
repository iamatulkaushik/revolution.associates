"""Template filters for the DIRECT dashboard."""
from decimal import Decimal, InvalidOperation

from django import template

register = template.Library()


def _group_indian(digits):
    """'6241800' -> '62,41,800' (last three digits, then pairs)."""
    if len(digits) <= 3:
        return digits
    head, tail = digits[:-3], digits[-3:]
    pairs = []
    while len(head) > 2:
        pairs.insert(0, head[-2:])
        head = head[:-2]
    pairs.insert(0, head)
    return ','.join(pairs) + ',' + tail


@register.filter
def inr(value):
    """Rupee amount with Indian grouping, whole rupees: 6241800.4 -> ₹62,41,800.

    Empty for None so a card can show its own placeholder with {% if %}.
    """
    if value in (None, ''):
        return ''
    try:
        amount = Decimal(value).quantize(Decimal('1'))
    except (InvalidOperation, TypeError, ValueError):
        return ''
    sign = '-' if amount < 0 else ''
    return f'{sign}₹{_group_indian(str(abs(amount)))}'


@register.filter
def step_class(status):
    """CSS modifier for a tracker step status."""
    return {'DONE': 'done', 'IN_PROGRESS': 'current', 'BLOCKED': 'blocked'}.get(status, 'todo')
