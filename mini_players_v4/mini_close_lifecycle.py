"""Shared close-to-main lifecycle for the two approved V4 mini players.

Only a genuine user close of a mini-player launched as a background session
may restore the existing TaskTimer TEST host. Never close/quit the host or
create another controller, clock, profile, application or window.
"""
from __future__ import annotations


def return_main_on_mini_close(player):
    active = bool(getattr(player, '_mini_active_in_background', False))
    # Invalidate before showing the main window; repeated close events are safe.
    player._mini_active_in_background = False
    if not active or getattr(player, '_mini_switch_in_progress', False):
        return False
    host = getattr(player, '_host', None)
    if host is None or getattr(host, 'force_quit', False) or getattr(host, '_v4_exiting', False):
        return False
    try:
        if host.isVisible():
            return False
        if host.isMinimized():
            host.showNormal()
        else:
            host.show()
        host.raise_()
        host.activateWindow()
        return True
    except RuntimeError:
        # The real host may already have been destroyed during full shutdown.
        return False
