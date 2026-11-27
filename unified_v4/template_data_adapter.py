"""Non-Qt adapter for the existing TEST template tuple contract.

Reads tuples returned by AppController.get_templates() without accessing DB.
"""
from __future__ import annotations

from visual_templates_v4.demo_data import COLORS, DemoTemplate


def convert_template_rows(rows):
    """Map (id, name, task_text, hours, color) to approved UI records.

    Invalid records are ignored to keep the visual layer resilient.
    Original tuple values are not modified or persisted.
    """
    names_by_color = {value.lower(): name for name, value in COLORS}
    output = []
    for row in (rows or ()):
        if not isinstance(row, (list, tuple)) or len(row) < 5:
            continue
        try:
            key = int(row[0])
            hours = float(row[3] or 0)
        except (ValueError, TypeError, OverflowError):
            continue
        color = str(row[4] or '')
        output.append(DemoTemplate(
            key=key,
            name=str(row[1] or '(без названия)'),
            task=str(row[2] or ''),
            hours=hours,
            color_name=names_by_color.get(color.lower(), 'Другой цвет' if color else 'Без цвета'),
            color=color,
        ))
    return output
