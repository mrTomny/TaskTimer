"""Regressions: no clipped nearest-task label, no duplicate dialog header.

Pure Python checks work without Qt; GUI smoke is provided by existing tests.
"""
from __future__ import annotations
import ast
import importlib.util
import unittest
from pathlib import Path
from types import SimpleNamespace
from hashlib import sha256

ROOT = Path(__file__).resolve().parents[2]
LAYOUT = ROOT / 'mini_players_v4' / 'athena_compact_layout.py'
STATUS = ROOT / 'mini_players_v4' / 'athena_live_status.py'
spec = importlib.util.spec_from_file_location('athena_polish_layout', LAYOUT)
layout = importlib.util.module_from_spec(spec)
spec.loader.exec_module(layout)


class AthenaMiniFinalPolish(unittest.TestCase):
    def test_nearest_label_is_complete_at_small_scales(self):
        view = SimpleNamespace(name='ЭДО', status='Ожидание',
                               caption='до начала', text='1д 22:40:01')
        title, cards = layout.overview_content(view, .75)
        self.assertEqual(title, 'Ближайшая задача')
        self.assertEqual(cards[0][1], 'ЭДО')
        for scale in (.65, .75, .85):
            self.assertEqual(layout.overview_heading_for_scale(title, scale),
                             'Ближайшая')
        self.assertEqual(layout.overview_heading_for_scale(title, 1.0), title)

    def test_all_context_headers_remain_meaningful(self):
        examples = {
            'Активная задача': 'Активная',
            'Ближайшая задача': 'Ближайшая',
            'Просроченная задача': 'Просрочена',
            'Нет задач': 'Нет задач',
        }
        for full, short in examples.items():
            for scale in (.65, .75, .85):
                self.assertEqual(layout.overview_heading_for_scale(full, scale), short)
            self.assertEqual(layout.overview_heading_for_scale(full, 1.0), full)

    def test_header_no_extra_overlay(self):
        source = STATUS.read_text(encoding='utf-8')
        ast.parse(source)
        section = source.split("elif self._mode == 'dialog':", 1)[1].split('p.end()',1)[0]
        self.assertNotIn('(227, 34, 281, 29)', section)
        self.assertNotIn("'Локальная Афина · TEST'", section)
        self.assertIn('((239, 125, 407, 187), (164, 321, 477, 43))', section)
        self.assertIn('p.setBrush(QColor(22, 18, 39, 245))', section)
        self.assertIn('overview_heading_for_scale(heading, s)', source)

    def test_capsule_and_live_dialog_still_present(self):
        source = STATUS.read_text(encoding='utf-8')
        self.assertIn('seamless_text_cover(CAPSULE_PLATE)', source)
        self.assertIn('self._dialog_messages.setHtml', source)
        self.assertIn('self._chat_font_px = 14', source)
        self.assertIn('TestChatLog', source)
        self.assertTrue(layout.layouts_fit_art())

    def test_four_approved_cold_athena_images(self):
        hashes = {
            'athena_orb.png':'E6CDA7BF2D4867D2D10A9AD14CE2B56E856FAE4C16AE8CD2B52493ECFB43A8F7',
            'athena_capsule.png':'DDA88BD6AAEAFB2D984997D58B47A6298541D6A09F571C6D3EE1B783674F825F',
            'athena_overview.png':'90287BBDAB684397720A3BB54163E597B05E0BAD9131363623F74DD4D4E655E8',
            'athena_dialog.png':'7D7436AFF7F778DACBAEC347A25FED750ADD5AC602E9E888E5579010CAE9AED5',
        }
        for filename, expected in hashes.items():
            data = (ROOT/'mini_players_v4'/'assets'/filename).read_bytes()
            self.assertEqual(sha256(data).hexdigest().upper(), expected)

if __name__ == '__main__':
    unittest.main()
