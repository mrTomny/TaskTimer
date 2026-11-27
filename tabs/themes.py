#themes.py

from __future__ import annotations

import os
from typing import Dict

from PyQt6.QtGui import QPixmap, QPainter, QColor, QPen
from PyQt6.QtCore import Qt

from .theme_presets.dark_fantasy import THEME as DARK_FANTASY
from .theme_presets.c1_gray import THEME as C1_GRAY
from .theme_presets.c1_classic import THEME as C1_CLASSIC
from .theme_presets.c1_dark import THEME as C1_DARK
from .theme_presets.nature_forest import THEME as NATURE_FOREST
from .theme_presets.cyberpunk import THEME as CYBERPUNK
from .theme_presets.sapphire_night import THEME as SAPPHIRE_NIGHT
from .theme_presets.matrix_terminal import THEME as MATRIX_TERMINAL


# Дополнительные токены новой дизайн-системы.
# Старые ключи сохраняются для обратной совместимости с Classic/Modern.
DEFAULTS = {
    # Основные поверхности
    "panel_bg": "#202020",
    "panel_alt": "#262626",
    "input_bg": "#121212",

    # Границы и состояния элементов
    "border": "#444444",
    "border_strong": "#666666",
    "hover_bg": "#303030",
    "pressed_bg": "#3A3A3A",

    # Акценты
    "accent_secondary": "#8B5CF6",
    "warning": "#F59E0B",
    "success": "#22C55E",
    "danger": "#EF4444",
    "completed": "#64748B",

    # Состояние недоступных элементов
    "disabled_bg": "#2A2A2A",
    "disabled_fg": "#777777",
    "disabled_border": "#3A3A3A",

    # Семантические статусы
    "status_waiting": "#8B5CF6",
    "status_working": "#22C55E",
    "status_expired": "#EF4444",
    "status_completed": "#64748B",

    # Текст на акцентном фоне
    "text_on_accent": "#FFFFFF",

    # Таймер
    "timer_track": "#333333",
    "timer_glow": "#3498DB",
}

THEMES: Dict[str, dict] = {
    theme["id"]: theme
    for theme in (
        DARK_FANTASY,
        C1_GRAY,
        C1_CLASSIC,
        C1_DARK,
        NATURE_FOREST,
        CYBERPUNK,
        SAPPHIRE_NIGHT,
        MATRIX_TERMINAL,
    )
}


def get_theme_palette(theme_name: str) -> dict:
    """Возвращает полную палитру темы, сохраняя старый API TaskTimer."""
    base = dict(DEFAULTS)
    theme = THEMES.get(theme_name, THEMES["dark_fantasy"])
    base.update(theme)
    return base


def get_available_themes() -> list[dict]:
    """Возвращает темы в порядке отображения."""
    return [dict(theme) for theme in THEMES.values()]


def get_theme_name(theme_id: str) -> str:
    """Возвращает отображаемое имя темы."""
    return THEMES.get(theme_id, THEMES["dark_fantasy"])["name"]


def create_checkmark_image(app_dir, color_hex):
    path = os.path.join(app_dir, "check_icon.png")
    pixmap = QPixmap(18, 18)
    pixmap.fill(Qt.GlobalColor.transparent)
    painter = QPainter(pixmap)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)

    pen = QPen(QColor(color_hex))
    pen.setWidth(2)
    pen.setCapStyle(Qt.PenCapStyle.RoundCap)
    painter.setPen(pen)

    painter.drawLine(4, 9, 8, 13)
    painter.drawLine(8, 13, 14, 5)
    painter.end()

    pixmap.save(path, "PNG")
    return path.replace("\\", "/")


def get_stylesheet(pal, check_icon_path):
    """Глобальные стили TaskTimer, использующие палитру темы."""
    return f"""
    QMainWindow, QDialog {{
        background-color: {pal['menu_bg']};
        color: {pal['menu_fg']};
    }}

    QLabel, QCheckBox, QDockWidget {{
        color: {pal['menu_fg']};
        background: transparent;
    }}

    QComboBox, QDateEdit, QTimeEdit {{
        background-color: {pal['cal_comp_bg']};
        border: 1px solid {pal['border']};
        border-radius: 6px;
        padding: 6px 10px;
        color: {pal['menu_fg']};
    }}

    QComboBox:focus, QDateEdit:focus, QTimeEdit:focus {{
        border: 2px solid {pal['in_progress']};
    }}

    QComboBox QAbstractItemView {{
        background-color: {pal['menu_bg']};
        color: {pal['menu_fg']};
        selection-background-color: {pal['menu_sel']};
        selection-color: {pal['menu_fg']};
        border: 1px solid {pal['border']};
        outline: none;
    }}

    QLineEdit, QTextEdit, QTextBrowser {{
        background-color: {pal['input_bg']};
        border: 1px solid {pal['border']};
        color: {pal['history_fg']};
        border-radius: 6px;
        padding: 8px;
    }}

    QLineEdit:focus, QTextEdit:focus {{
        border: 2px solid {pal['in_progress']};
    }}

    QTabWidget::pane {{
        border: 1px solid {pal['border']};
        background-color: {pal['menu_bg']};
        border-radius: 6px;
    }}

    QTabBar::tab {{
        background-color: {pal['cal_comp_bg']};
        color: {pal['menu_fg']};
        padding: 8px 20px;
        border: 1px solid {pal['border']};
        border-bottom: none;
        margin-right: 2px;
        border-top-left-radius: 6px;
        border-top-right-radius: 6px;
    }}

    QTabBar::tab:selected {{
        background-color: {pal['menu_bg']};
        color: {pal['in_progress']};
        border: 2px solid {pal['in_progress']};
        border-bottom: none;
    }}

    QListWidget {{
        background-color: {pal['cal_comp_bg']};
        border: 1px solid {pal['border']};
        border-radius: 6px;
        padding: 5px;
        outline: none;
        color: {pal['menu_fg']};
    }}

    QListWidget::item {{
        padding: 10px;
        border: 1px solid transparent;
        border-bottom: 1px solid {pal['menu_bg']};
        border-radius: 4px;
        margin-bottom: 2px;
    }}

    QListWidget::item:selected {{
        background-color: {pal['menu_sel']};
        border: 1px solid {pal['in_progress']};
    }}

    QPushButton {{
        background-color: {pal['cal_comp_bg']};
        border: 1px solid {pal['border']};
        color: {pal['menu_fg']};
        border-radius: 6px;
        padding: 8px;
        font-weight: bold;
    }}

    QPushButton:hover {{
        background-color: {pal['hover_bg']};
        border-color: {pal['in_progress']};
    }}

    QPushButton:disabled {{
        background-color: {pal['menu_bg']};
        color: {pal['version']};
        border-color: {pal['cal_comp_bg']};
    }}

    QPushButton#primaryBtn {{
        background-color: {pal['in_progress']};
        color: {pal['menu_fg']};
        border: none;
        font-size: 14px;
    }}

    QPushButton#primaryBtn:hover {{
        background-color: {pal['pressed_bg']};
        border: 1px solid {pal['border_strong']};
    }}

    QPushButton#primaryBtn:disabled {{
        background-color: {pal['menu_bg']};
        color: {pal['version']};
        border: 1px solid {pal['cal_comp_bg']};
    }}

    QListView::indicator, QCheckBox::indicator {{
        width: 18px;
        height: 18px;
        border: 2px solid {pal['border']};
        border-radius: 4px;
        background-color: transparent;
    }}

    QListView::indicator:hover, QCheckBox::indicator:hover {{
        border: 2px solid {pal['menu_fg']};
    }}

    QListView::indicator:checked, QCheckBox::indicator:checked {{
        background-color: transparent;
        border: 2px solid {pal['menu_fg']};
        image: url("{check_icon_path}");
    }}

    QFrame#modernDetailsPanel {{
        background-color: {pal['cal_comp_bg']};
        border-radius: 12px;
        border: 1px solid {pal['border']};
    }}

    QPushButton[modernMenuBtn="true"] {{
        text-align: left;
        padding-left: 15px;
        border: none;
        border-radius: 8px;
        background: transparent;
        color: {pal['menu_fg']};
    }}

    QPushButton[modernMenuBtn="true"]:hover {{
        background-color: {pal['menu_sel']};
        color: {pal['in_progress']};
    }}
    """


def get_tag_colors():
    """Возвращает централизованный словарь цветов для тегов задач."""
    return {
        "Без цвета": "",
        "🔴 Красный": "#e74c3c",
        "🟠 Оранжевый": "#e67e22",
        "🟡 Желтый": "#f1c40f",
        "🟢 Зеленый": "#2ecc71",
        "🔵 Синий": "#3498db",
        "🟣 Фиолетовый": "#9b59b6",
        "⚫ Черный": "#34495e",
    }
