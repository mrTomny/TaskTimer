"""Pure non-Qt checks: capsule/overview must fit at every approved scale."""
import ast
import importlib.util
import unittest
from pathlib import Path
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parents[2]
MODULE = ROOT / 'mini_players_v4' / 'athena_compact_layout.py'
SOURCE = ROOT / 'mini_players_v4' / 'athena_live_status.py'
spec = importlib.util.spec_from_file_location('athena_compact_layout_tested', MODULE)
layout = importlib.util.module_from_spec(spec)
spec.loader.exec_module(layout)


class AthenaCompactLayout(unittest.TestCase):
    def test_draw_regions_fit_inside_approved_art_at_each_scale(self):
        self.assertTrue(layout.layouts_fit_art())
        for scale in (.65, .75, .85, 1.0):
            a, b, c = layout.OVERVIEW_CARDS
            self.assertLess(a[0] + a[2], b[0])
            self.assertLess(b[0] + b[2], c[0])
            self.assertLessEqual(c[0] + c[2], layout.ART_SIZES['overview'][0])
            for rect in (a,b,c):
                x,y,w,h=layout.scaled_rect(rect,scale)
                self.assertLessEqual(x+w, round(layout.ART_SIZES['overview'][0]*scale)+1)

    def test_multiday_clock_is_complete_at_small_scales(self):
        self.assertEqual(layout.shorten_clock('1д 23:10:31', .65), '1д 23ч 10м')
        self.assertEqual(layout.shorten_clock('1д 23:10:31', .75), '1д 23ч 10м')
        self.assertEqual(layout.shorten_clock('1д 23:10:31', 1.0), '1д 23:10:31')
        self.assertEqual(layout.shorten_clock('02:35:42', .65), '02:35:42')

    def test_capsule_displays_true_status_without_broken_countdown(self):
        task=SimpleNamespace(name='ЭДО',status='Ожидание',caption='до начала',text='1д 23:10:31')
        for scale in (.65, .75, .85, 1.0):
            headline, clock = layout.capsule_lines(task, scale)
            self.assertIn('ЭДО',headline)
            self.assertTrue(clock.endswith('м') or clock.endswith(':31') or clock.endswith(':10'))
            self.assertNotIn('…',clock)
        task.status='В работе';task.text='02:37:42';task.caption='в работе'
        self.assertEqual(layout.capsule_lines(task,.65)[1],'02:37:42')

    def test_overview_all_cards_keep_true_data_in_short_form(self):
        task=SimpleNamespace(name='Проверка длинного названия задачи из 1С',
                             status='Ожидание',caption='до начала',text='1д 23:10:31')
        title, cards=layout.overview_content(task, .65)
        self.assertEqual(title,'Ближайшая задача')
        self.assertEqual(cards[0][1],task.name)
        self.assertEqual(cards[1][1],'1д 23ч')
        self.assertEqual(cards[2][1],'Ожидает')

    def test_history_and_accepted_dialog_unchanged(self):
        code=SOURCE.read_text(encoding='utf-8')
        ast.parse(code)
        self.assertIn("menu.addAction('История переписки', self.open_history)",code)
        self.assertIn('self._dialog_messages.setHtml',code)
        self.assertIn('self._chat_font_px = 14',code)
        self.assertIn("if self._mode == 'capsule'",code)
        self.assertIn("elif self._mode == 'overview'",code)
        self.assertIn("p.setBrush(QColor(22, 18, 39, 245))",code)
        self.assertIn('super().paintEvent(event)',code)


if __name__ == '__main__':
    unittest.main()
