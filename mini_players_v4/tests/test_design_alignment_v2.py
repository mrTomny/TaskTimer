"""Design and safety contract; should run even where PyQt6 is absent."""
from __future__ import annotations
import ast
import importlib.util
from pathlib import Path
import unittest

ROOT=Path(__file__).resolve().parents[1]


class DesignAlignmentV2(unittest.TestCase):
    def test_independent_silhouettes_and_sizes(self):
        tree=ast.parse((ROOT/'window.py').read_text(encoding='utf-8'))
        values={}
        for node in tree.body:
            if isinstance(node,ast.ClassDef) and node.name.endswith('MiniPlayerWindow'):
                record={}
                for n in node.body:
                    if isinstance(n,ast.Assign) and len(n.targets)==1 and isinstance(n.targets[0],ast.Name):
                        if n.targets[0].id in ('compact_size','expanded_size','design'):
                            record[n.targets[0].id]=ast.literal_eval(n.value)
                values[node.name]=record
        self.assertEqual(len(values),3)
        self.assertEqual(len({r['design'] for r in values.values()}),3)
        self.assertTrue(all(r['compact_size'][0]<=175 and r['compact_size'][1]<=200 for r in values.values()))
        self.assertTrue(all(r['expanded_size'][0]<480 and r['expanded_size'][1]<195 for r in values.values()))

    def test_athena_is_smaller_and_separate(self):
        text=(ROOT/'window.py').read_text(encoding='utf-8')
        self.assertIn('compact_size=(282,78)',text)
        self.assertIn('expanded_size=(452,265)',text)
        self.assertIn('QLineEdit',text)

    def test_approved_art_assets_present(self):
        for n in ('crystal_approved.png','vinyl_approved.png','chronograph_approved.png','athena_avatar.png'):
            self.assertGreater((ROOT/'assets'/n).stat().st_size,10000)

    def test_no_persistence_network_or_business_logic(self):
        bundle='\n'.join(x.read_text(encoding='utf-8') for x in ROOT.glob('*.py'))
        for bad in ('sqlite3','requests.','WebDAV','Yandex','supabase','QSettings','TaskTimer.py'):
            self.assertNotIn(bad,bundle)

    def test_only_local_demo_interaction(self):
        text=(ROOT/'window.py').read_text(encoding='utf-8')
        self.assertIn('set_demo_state',text)
        self.assertIn('self._demo_answer',text)
        self.assertIn('contextMenuEvent',text)
        self.assertIn('toggle_pin',text)
        self.assertIn('toggle_mode',text)

    def test_launcher_default_compact_and_capture(self):
        text=(ROOT/'launcher.py').read_text(encoding='utf-8')
        self.assertIn('compact=not args.expanded',text)
        self.assertIn('grab().save',text)


@unittest.skipUnless(importlib.util.find_spec('PyQt6'),'PyQt6 runtime unavailable')
class RuntimeGeometrySmoke(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from PyQt6.QtWidgets import QApplication
        cls.app=QApplication.instance() or QApplication(['design-v2-test'])

    def test_four_windows_and_dimensions(self):
        from mini_players_v4.window import create_all_windows
        wins=create_all_windows(compact=True)
        try:
            self.assertEqual(len(wins),4)
            for win in wins:
                self.assertTrue(win._compact)
                self.assertEqual(win.size().width(),win.compact_size[0])
                win.toggle_mode()
                self.assertEqual(win.size().width(),win.expanded_size[0])
                win.toggle_mode()
                self.assertEqual(win.size().width(),win.compact_size[0])
        finally:
            for win in wins:win.close()

    def test_all_approved_images_load(self):
        from mini_players_v4.art_v2 import hero_image
        for name in ('crystal','vinyl','chronograph','athena'):
            self.assertFalse(hero_image(name).isNull())


if __name__=='__main__':unittest.main()
