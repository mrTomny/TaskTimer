"""Crystal-only design contract; runnable in Python without Qt for static checks."""
import ast
import io
import os
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[2]
CRYSTAL = ROOT / 'mini_players_v4' / 'crystal_solo.py'
ASSETS = ROOT / 'mini_players_v4' / 'assets'
ENTRY = ROOT / 'run_crystal_v4.py'

class CrystalSoloContract(unittest.TestCase):
    def test_files_and_images_exist(self):
        for name in ('crystal_solo_compact.png', 'crystal_solo_expanded.png'):
            path = ASSETS / name
            self.assertTrue(path.is_file(), name)
            self.assertGreater(path.stat().st_size, 1000)
            self.assertEqual(path.read_bytes()[:8], b'\x89PNG\r\n\x1a\n')

    def test_source_compiles(self):
        for path in (CRYSTAL, ENTRY):
            compile(path.read_bytes(), str(path), 'exec')

    def test_only_crystal_class_is_defined(self):
        tree = ast.parse(CRYSTAL.read_text(encoding='utf-8'))
        classes = [n.name for n in tree.body if isinstance(n, ast.ClassDef)]
        self.assertEqual(classes, ['CrystalSoloV4'])

    def test_no_tasktimer_imports_or_io(self):
        source = CRYSTAL.read_text(encoding='utf-8')
        tree = ast.parse(source)
        imported = []
        for n in ast.walk(tree):
            if isinstance(n, ast.Import): imported += [a.name for a in n.names]
            if isinstance(n, ast.ImportFrom): imported.append(n.module or '')
        self.assertTrue(all(name.startswith(('PyQt6', 'pathlib', '__future__', 'sys')) for name in imported), imported)
        forbidden = ['sqlite3', 'requests', 'webdav', 'supabase', 'TaskTimer.py', 'TaskTimerLocalProvider']
        for value in forbidden: self.assertNotIn(value, source)

    def test_sizes_compact_on_2k(self):
        source = CRYSTAL.read_text(encoding='utf-8')
        self.assertIn('COMPACT_SIZE = (184, 216)', source)
        self.assertIn('EXPANDED_SIZE = (480, 174)', source)

    def test_dynamic_qt_labels_not_baked_into_images(self):
        source = CRYSTAL.read_text(encoding='utf-8')
        self.assertIn("self._text(p, DEMO_REMAINING", source)
        self.assertIn("self._text(p, DEMO_TITLE", source)
        self.assertIn("self._paint_compact(p)", source)
        self.assertIn("self._paint_expanded(p)", source)

    def test_no_other_mini_players_modified_by_entrypoint(self):
        src = ENTRY.read_text(encoding='utf-8')
        self.assertIn('mini_players_v4.crystal_solo', src)
        for name in ('Vinyl', 'Chronograph', 'AthenaMini', 'create_all_windows'):
            self.assertNotIn(name, src)

class CrystalSoloQtSmoke(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        try:
            from PyQt6.QtWidgets import QApplication
            cls.qt = QApplication.instance() or QApplication([])
            cls.Window = __import__('mini_players_v4.crystal_solo', fromlist=['CrystalSoloV4']).CrystalSoloV4
        except ImportError as ex:
            raise unittest.SkipTest(f'Qt отсутствует: {ex}')

    def test_open_resize_and_demo_controls(self):
        w=self.Window(compact=True)
        self.assertEqual((w.width(), w.height()), (184,216))
        w._toggle_running()
        self.assertTrue(w._running)
        w.toggle_mode()
        self.assertEqual((w.width(), w.height()), (480,174))
        self.assertFalse(w._buttons['open'].isEnabled())
        w._pause()
        self.assertFalse(w._running)
        w.close()

    def test_assets_are_drawable(self):
        w=self.Window(compact=False)
        self.assertFalse(w._expanded_art.isNull())
        self.assertFalse(w._compact_art.isNull())
        w.close()

if __name__ == '__main__': unittest.main()
