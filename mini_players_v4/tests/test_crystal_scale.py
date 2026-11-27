from __future__ import annotations
import ast
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[2]
MODULE = ROOT / 'mini_players_v4' / 'crystal_reference.py'

class CrystalScaleContract(unittest.TestCase):
    def test_original_png_files_remain_outside_this_patch(self):
        # The size patch must only affect the Qt view, not the approved artwork.
        source = MODULE.read_text(encoding='utf-8')
        self.assertIn('COMPACT_ART_SIZE = (228, 253)', source)
        self.assertIn('EXPANDED_ART_SIZE = (515, 231)', source)
        self.assertIn('DEFAULT_SCALE = 0.90', source)
        self.assertIn('SmoothPixmapTransform', source)
        self.assertIn('p.drawPixmap(self.rect()', source)
        self.assertNotIn('QPainterPath', source)

    def test_pure_scale_function_matches_expected_dimensions(self):
        tree=ast.parse(MODULE.read_text(encoding='utf-8'))
        fn=next(n for n in tree.body if isinstance(n,ast.FunctionDef) and n.name=='scaled_size')
        ns={}
        exec(compile(ast.Module(body=[fn],type_ignores=[]),str(MODULE),'exec'),ns)
        self.assertEqual(ns['scaled_size']((228,253),0.90),(205,228))
        self.assertEqual(ns['scaled_size']((515,231),0.90),(464,208))
        self.assertEqual(ns['scaled_size']((228,253),1.00),(228,253))

try:
    from PyQt6.QtWidgets import QApplication
    HAS_QT = True
except ImportError:
    HAS_QT = False

@unittest.skipUnless(HAS_QT, 'PyQt6 runtime unavailable')
class CrystalScaleQtSmoke(unittest.TestCase):
    def test_scale_switch_both_modes(self):
        from mini_players_v4.crystal_reference import CrystalApprovedReferenceV4
        app=QApplication.instance() or QApplication([])
        w=CrystalApprovedReferenceV4()
        self.assertEqual((w.width(),w.height()),(205,228))
        w.toggle_mode()
        self.assertEqual((w.width(),w.height()),(464,208))
        w.set_scale(0.85)
        self.assertEqual((w.width(),w.height()),(438,196))
        w.set_scale(1.0)
        self.assertEqual((w.width(),w.height()),(515,231))
        w.toggle_mode()
        self.assertEqual((w.width(),w.height()),(228,253))
        w.close()
