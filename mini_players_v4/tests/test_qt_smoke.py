"""Real PyQt6 smoke checks (run on Windows when PyQt6 is installed)."""
import importlib.util
import unittest


@unittest.skipUnless(importlib.util.find_spec('PyQt6'), 'PyQt6 runtime unavailable')
class MiniPlayersQtSmoke(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from PyQt6.QtWidgets import QApplication
        cls.app=QApplication.instance() or QApplication(['mini-players-v4-tests'])

    def test_four_windows_and_mode_switch(self):
        from mini_players_v4.window import create_all_windows
        wins=create_all_windows()
        try:
            self.assertEqual(len(wins),4)
            for w in wins:
                self.assertFalse(w._compact)
                self.assertIsNotNone(w.header)
                w.toggle_mode()
                self.assertTrue(w._compact)
                w.toggle_mode()
                self.assertFalse(w._compact)
        finally:
            for w in wins:w.close()

    def test_athena_avatar_resource(self):
        from mini_players_v4.widgets import AthenaPortraitWidget
        w=AthenaPortraitWidget(64)
        self.assertFalse(w.avatar.isNull())
        w.close()
