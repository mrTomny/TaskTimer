"""Stable QApplication for Qt widget smoke tests.

The TaskTimer GlobalEventBus is a process-wide QObject. Re-creating / destroying
QApplication between GUI tests can invalidate its C++ wrapper, even while the
Python module `tabs.events` still holds a reference to the Python wrapper.

Only the tests use this holder; production GUI startup is unchanged.
"""
from __future__ import annotations

# Keep the Python-owned QApplication wrapper referenced until the Python test
# process exits. A local variable in each unittest method is NOT sufficient.
_APP_KEEPALIVE = None


def ensure_qt_test_application():
    global _APP_KEEPALIVE
    from PyQt6.QtWidgets import QApplication

    current = QApplication.instance()
    if _APP_KEEPALIVE is None:
        _APP_KEEPALIVE = current if current is not None else QApplication([])
    elif current is not _APP_KEEPALIVE:
        # Do not silently replace QApplication: it would create stale QObject
        # references throughout imported application modules.
        raise RuntimeError('QApplication was replaced during GUI tests')
    return _APP_KEEPALIVE
