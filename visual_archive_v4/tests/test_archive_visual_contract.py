"""Source/data safety contracts, runnable without PyQt6 and user profiles."""
from __future__ import annotations
import ast
from datetime import date
from pathlib import Path
import unittest

BASE = Path(__file__).resolve().parents[1]
ROOT = BASE.parents[0]

class ArchiveVisualContract(unittest.TestCase):
    def test_all_archive_modules_compile(self):
        for name in ('__init__.py', 'demo_data.py', 'theme.py', 'window.py', 'launcher.py'):
            path = BASE / name
            compile(path.read_text(encoding='utf-8'), str(path), 'exec')

    def test_demo_records_are_deterministic(self):
        from visual_archive_v4.demo_data import RECORDS, DEMO_TODAY
        self.assertGreaterEqual(len(RECORDS), 10)
        self.assertEqual(DEMO_TODAY, date(2026, 11, 5))
        self.assertEqual(len({r.key for r in RECORDS}), len(RECORDS))
        self.assertTrue(all(r.minutes >= 0 for r in RECORDS))

    def test_filters_are_pure_and_support_search_dates_clients(self):
        from visual_archive_v4.demo_data import filter_records, RECORDS
        self.assertEqual(len(filter_records()), len(RECORDS))
        self.assertLess(len(filter_records(period=7)), len(RECORDS))
        self.assertTrue(all(r.completed >= date(2026,10,30) for r in filter_records(period=7)))
        self.assertTrue(all(r.client == 'ООО «Север»' for r in filter_records(client='ООО «Север»')))
        self.assertTrue(all('обновление' in r.task.casefold() for r in filter_records(query='ОбНовЛеНиЕ')))
        self.assertEqual(filter_records(query='НЕСУЩЕСТВУЮЩАЯ_СТРОКА'), [])

    def test_archive_does_not_import_real_tasks_or_services(self):
        for name in ('demo_data.py', 'window.py', 'launcher.py'):
            source = (BASE / name).read_text(encoding='utf-8')
            astree = ast.parse(source)
            imports = [n.module or '' for n in ast.walk(astree) if isinstance(n, ast.ImportFrom)]
            imports += [a.name for n in ast.walk(astree) if isinstance(n, ast.Import) for a in n.names]
            self.assertFalse(any(i.startswith(('tabs.', 'TaskTimer', 'AI.', 'sqlalchemy')) for i in imports))
            for method in ('DatabaseManager(', 'task_repo.', 'sqlite3.connect(', 'unlink(', 'TaskRepository('):
                self.assertNotIn(method, source)

    def test_no_write_or_side_effect_in_archive_window(self):
        code = (BASE / 'window.py').read_text(encoding='utf-8')
        for banned in ('.write_text(', '.write_bytes(', 'open(', 'os.remove(', 'deleteLater(',
                       '.setStatus(', '.update_task(', 'archive_task(', 'TaskTimer.py'):
            self.assertNotIn(banned, code)
        self.assertIn('VISUAL DEMO', code)
        self.assertIn('ArchiveV4Window(QWidget)', code)

    def test_adaptive_table_and_editor_noneditable(self):
        source = (BASE / 'window.py').read_text(encoding='utf-8')
        self.assertIn('NoEditTriggers', source)
        self.assertIn('ScrollBarAlwaysOff', source)
        self.assertIn('self.detail.setVisible(not compact)', source)
        self.assertIn('compact = self.width() < (1010 if embedded else 960)', source)

    def test_compact_readability_only_in_unified_embedding(self):
        source = (BASE / 'window.py').read_text(encoding='utf-8')
        self.assertIn('self.titlebar.isHidden() and self.rail.isHidden()', source)
        self.assertIn("self.table.setWordWrap(embedded)", source)
        self.assertIn("self.table.resizeRowsToContents()", source)
        self.assertIn('max(56, min(72, self.table.rowHeight(row)))', source)
        self.assertIn("QTimer.singleShot(0, self._reflow)", source)
        self.assertIn('self.table.setRowHeight(row, 45)', source)

    def test_compact_columns_and_full_text_tooltips(self):
        source = (BASE / 'window.py').read_text(encoding='utf-8')
        self.assertIn('96 if embedded else 108', source)
        self.assertIn('138 if embedded else 165', source)
        self.assertIn('100 if embedded else 115', source)
        self.assertIn('self.detail_task.setToolTip(record.task if record else', source)
        self.assertIn('self.client_history.setToolTip(self.client_history.text())', source)

    def test_scope_archive_readability_no_global_style(self):
        style = (BASE / 'theme.py').read_text(encoding='utf-8')
        self.assertIn('QTableWidget#archiveTable[readableEmbedded="true"]', style)
        self.assertIn('QHeaderView#archiveHeader[readableEmbedded="true"]', style)
        self.assertIn('QLabel#archiveMeta[readableEmbedded="true"]', style)
        self.assertIn('color:#F1EFF2', style)

    def test_archive_table_explicit_pixel_scrolling(self):
        source = (BASE / 'window.py').read_text(encoding='utf-8')
        self.assertIn('self.table.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOn)', source)
        self.assertIn('self.table.setVerticalScrollMode(QAbstractItemView.ScrollMode.ScrollPerPixel)', source)
        self.assertIn('self.table.verticalScrollBar().setSingleStep(36)', source)
        self.assertIn('self.table.verticalScrollBar().setValue(previous_scroll)', source)
        self.assertIn("self._archive_row_layout_key = None", source)

    def test_inspector_scroll_and_spent_value_not_clipped(self):
        source = (BASE / 'window.py').read_text(encoding='utf-8')
        self.assertIn('self.detail_scroll = QScrollArea(self.detail)', source)
        self.assertIn('self.detail_scroll.setWidgetResizable(True)', source)
        self.assertIn('self.detail_scroll.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAsNeeded)', source)
        self.assertIn('spent_card.setMinimumHeight(83)', source)
        self.assertIn('self.detail_spent.setMinimumHeight(31)', source)
        self.assertIn('Qt.AlignmentFlag.AlignVCenter', source)
        self.assertIn('detail_col.addWidget(self.detail_scroll, 1)', source)
        self.assertIn('self.detail_scroll.verticalScrollBar().setValue(0)', source)

    def test_full_client_history_is_reachable(self):
        source = (BASE / 'window.py').read_text(encoding='utf-8')
        self.assertIn('other = sorted(other, key=lambda r: r.completed, reverse=True)', source)
        self.assertNotIn('reverse=True)[:3]', source)
        self.assertIn('self.client_history.updateGeometry()', source)
        self.assertIn('self.detail_body.adjustSize()', source)

    def test_scroll_styles_are_scoped_to_archive_inspector(self):
        style = (BASE / 'theme.py').read_text(encoding='utf-8')
        self.assertIn('QScrollArea#archiveDetailScroll', style)
        self.assertIn('QWidget#archiveDetailScrollBody', style)
        self.assertNotIn('QScrollArea {', style)

    def test_launcher_remains_standalone(self):
        launcher = (BASE / 'launcher.py').read_text(encoding='utf-8')
        window = (BASE / 'window.py').read_text(encoding='utf-8')
        self.assertIn("root.name != 'TaskTimer-4-DEV'", launcher)
        self.assertIn("from .window import ArchiveV4Window", launcher)
        self.assertIn('VISUAL DEMO', launcher)
        self.assertNotIn('unified_v4', launcher + window)

    def test_no_regression_to_old_archive(self):
        source = (BASE / 'window.py').read_text(encoding='utf-8')
        self.assertNotIn('ArchiveTab(', source)
        self.assertNotIn('ClassicWorkspace(', source)

if __name__ == '__main__':
    unittest.main()
