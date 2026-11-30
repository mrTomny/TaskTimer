"""Pure stdlib tests; can run without PyQt6 on build hosts."""
from datetime import date
import ast
from pathlib import Path
import unittest
from visual_calendar_v4.demo_data import EVENTS,DEMO_TODAY,shift_month,month_title,long_day,select_events

ROOT=Path(__file__).resolve().parents[1]
class CalendarContractTest(unittest.TestCase):
    def test_demo_date(self): self.assertEqual(DEMO_TODAY,date(2026,11,3))
    def test_demo_is_not_empty(self): self.assertGreaterEqual(len(EVENTS),10)
    def test_distinct_ids(self): self.assertEqual(len({e.id for e in EVENTS}),len(EVENTS))
    def test_valid_statuses(self): self.assertTrue(all(e.state in {'active','due','complete','planned'} for e in EVENTS))
    def test_sorted_filter(self):
        items=select_events(EVENTS)
        self.assertEqual(items,sorted(items,key=lambda e:(e.day,e.time,e.id)))
    def test_search(self): self.assertGreater(len(select_events(EVENTS,search='1С')),0)
    def test_filter(self): self.assertTrue(all(e.state=='complete' for e in select_events(EVENTS,state='complete')))
    def test_selected_day(self): self.assertEqual(len(select_events(EVENTS,day=DEMO_TODAY)),2)
    def test_navigation_year(self): self.assertEqual(shift_month(date(2026,12,10),1),date(2027,1,10))
    def test_navigation_leap(self): self.assertEqual(shift_month(date(2024,1,31),1),date(2024,2,29))
    def test_negative_month(self): self.assertEqual(shift_month(date(2026,1,3),-1),date(2025,12,3))
    def test_labels_russian(self): self.assertEqual(month_title(DEMO_TODAY),'Ноябрь 2026')
    def test_weekday_russian(self): self.assertIn('вторник',long_day(DEMO_TODAY))
    def test_ast_parse(self):
        for path in ROOT.rglob('*.py'):
            ast.parse(path.read_text(encoding='utf-8-sig'),filename=str(path))
    def test_no_app_imports(self):
        for path in ROOT.glob('*.py'):
            tree=ast.parse(path.read_text(encoding='utf-8'))
            for node in ast.walk(tree):
                if isinstance(node,ast.Import):
                    for imported in node.names:
                        self.assertNotIn(imported.name.split('.')[0],{'TaskTimer','tabs','db','sqlite3'},str(path))
                if isinstance(node,ast.ImportFrom) and node.module:
                    self.assertNotIn(node.module.split('.')[0],{'TaskTimer','tabs','db','sqlite3'},str(path))
    def test_no_legacy_inheritance(self):
        for path in ROOT.glob('*.py'):
            self.assertNotIn('ClassicWorkspace',path.read_text(encoding='utf-8'),str(path))
    def test_logo_present(self): self.assertGreater((ROOT/'assets'/'approved_mark.png').stat().st_size,100)

if __name__=='__main__': unittest.main()
