"""Athena Mini readability contract: no art edits, readable live text."""
import ast
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SOURCE = ROOT / 'mini_players_v4' / 'athena_live_status.py'


class AthenaReadabilityContract(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.code = SOURCE.read_text(encoding='utf-8')
        cls.tree = ast.parse(cls.code)

    def test_live_text_independent_of_artwork_scale(self):
        self.assertIn('self._chat_font_px = 14', self.code)
        self.assertIn('font-size:{self._chat_font_px}px', self.code)
        self.assertNotIn('round(11*s)', self.code)
        self.assertNotIn('round(12*s)', self.code)
        self.assertIn('font.setPixelSize(self._chat_font_px)', self.code)

    def test_history_directly_accessible_from_menu(self):
        self.assertIn("menu.addAction('История переписки', self.open_history)", self.code)
        self.assertIn('def open_history(self):', self.code)
        self.assertIn("self.set_mode('dialog')", self.code)

    def test_sizes_and_original_art_unchanged(self):
        self.assertIn('value not in (12, 14, 16)', self.code)
        self.assertIn('super().paintEvent(event)', self.code)
        self.assertIn('from mini_players_v4.athena_reference import AthenaApprovedReferenceV4', self.code)
        self.assertIn('TestChatLog', self.code)
        self.assertIn('LocalAthenaDialogue', self.code)


if __name__ == '__main__':
    unittest.main()
