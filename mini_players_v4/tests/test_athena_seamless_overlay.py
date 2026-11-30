"""Contract: preserve approved art, avoid boxed subtitles and redundant focus header."""
import ast
import importlib.util
import unittest
from pathlib import Path
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parents[2]
SOURCE = ROOT / 'mini_players_v4' / 'athena_live_status.py'
LAYOUT = ROOT / 'mini_players_v4' / 'athena_compact_layout.py'
spec = importlib.util.spec_from_file_location('athena_overlay', LAYOUT)
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)


class SeamlessOverlayContract(unittest.TestCase):
    def test_visual_contract(self):
        source = SOURCE.read_text(encoding='utf-8')
        ast.parse(source)
        self.assertIn('QLinearGradient', source)
        self.assertIn('seamless_text_cover(CAPSULE_PLATE)', source)
        self.assertIn('seamless_text_cover((114, 46, 270, 31)', source)
        self.assertNotIn("plate((133, 49, 202, 24)", source)
        self.assertIn("elif self._mode == 'dialog'", source)
        self.assertIn('super().paintEvent(event)', source)

    def test_capsule_preserves_waveform_and_buttons(self):
        x, y, w, h = module.CAPSULE_PLATE
        self.assertLessEqual(x+w, 285)
        self.assertTrue(module.layouts_fit_art())
        for box in (module.CAPSULE_TITLE,module.CAPSULE_VALUE):
            self.assertGreaterEqual(box[0],x)
            self.assertLessEqual(box[0]+box[2], x+w)

    def test_overview_subtitle_uses_context_not_duplicate_state_badge(self):
        for status, expected in [('В работе','Активная задача'),
                                 ('Ожидание','Ближайшая задача'),
                                 ('Время вышло','Просроченная задача'),
                                 ('Нет задачи','Нет задач')]:
            view=SimpleNamespace(name='ЭДО', status=status,caption='до начала',text='1д 23:10:31')
            heading,cards=module.overview_content(view,.75)
            self.assertEqual(heading,expected)
            self.assertNotIn('Фокус',heading)
            self.assertEqual(len(cards),3)

    def test_approved_cold_athena_assets_match(self):
        from hashlib import sha256
        expected={'athena_orb.png':'E6CDA7BF2D4867D2D10A9AD14CE2B56E856FAE4C16AE8CD2B52493ECFB43A8F7',
                  'athena_capsule.png':'DDA88BD6AAEAFB2D984997D58B47A6298541D6A09F571C6D3EE1B783674F825F',
                  'athena_overview.png':'90287BBDAB684397720A3BB54163E597B05E0BAD9131363623F74DD4D4E655E8',
                  'athena_dialog.png':'7D7436AFF7F778DACBAEC347A25FED750ADD5AC602E9E888E5579010CAE9AED5'}
        for key, digest in expected.items():
            data=(ROOT/'mini_players_v4'/'assets'/key).read_bytes()
            self.assertEqual(sha256(data).hexdigest().upper(),digest)

if __name__ == '__main__':
    unittest.main()
