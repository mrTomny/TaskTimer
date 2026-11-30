"""DEV-only visual calculator integration for the Unified V4 host.

Reuses the accepted CalculatorVisualPreview without changing calculations,
the previous UI or any production calculator. Keyboard shortcut Ctrl+K
is already wired by V4Host.setup_hotkeys() to self.open_calculator.
"""
from __future__ import annotations

from unified_v4.runtime import dev_root_allowed
from pathlib import Path


def _assert_visual_test_host(host):
    root = Path(__file__).resolve().parents[1]
    if not dev_root_allowed(root):
        raise RuntimeError('V4 calculator requires the isolated TaskTimer-4-DEV root.')
    from .profile_mode import working,check_host
    if working():check_host(host);return
    if not getattr(host, 'is_test_mode', False):
        raise RuntimeError('V4 calculator is unavailable outside TaskTimer TEST mode.')
    from tabs.utils import get_app_dir
    if Path(get_app_dir()).resolve().name != 'TaskTimer_TestSandbox':
        raise RuntimeError('V4 calculator blocked: test profile is not active.')


def _prepare_live_calculator(dialog):
    """Discard preview samples once; reopening keeps the user's calculations."""
    from PyQt6.QtWidgets import QLabel, QPushButton
    from .profile_mode import ui_text
    dialog._history.clear()
    dialog._update_history()
    dialog.press_key('C')
    dialog.setWindowTitle('TaskTimer 4.0 — Калькулятор')
    captions={
        'VISUAL DEMO':ui_text('TEST MODE'),
        'РЕЗУЛЬТАТ · ДЕМО':'РЕЗУЛЬТАТ',
        'ЛОКАЛЬНО · ДЕМО':'ЛОКАЛЬНО',
        '● ДЕМО · Расчёты не сохраняются':'● История расчётов хранится до закрытия приложения',
    }
    for widget in dialog.findChildren(QLabel):
        if widget.text() in captions:widget.setText(captions[widget.text()])
    for button in dialog.findChildren(QPushButton):
        if 'ДЕМО' in button.toolTip():button.setToolTip('Закрыть калькулятор')
    dialog.keys['='].setToolTip('Вычислить локально')


def open_visual_calculator(host):
    """Open the approved non-modal RAM-only calculator for Unified TEST."""
    _assert_visual_test_host(host)
    from visual_calculator_v4.window import CalculatorVisualPreview
    dialog = getattr(host, 'calc_window', None)
    if not isinstance(dialog, CalculatorVisualPreview):
        dialog = CalculatorVisualPreview()
        _prepare_live_calculator(dialog)
        host.calc_window = dialog
    if dialog.isVisible():
        dialog.raise_()
        dialog.activateWindow()
        return
    # Non-modal floating tool, matching the original CalculatorWindow.
    # It remains RAM-only: no TaskTimer database, file or history writes.
    dialog.show()
    dialog.raise_()
    dialog.activateWindow()
