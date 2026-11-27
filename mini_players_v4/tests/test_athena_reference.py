from __future__ import annotations
import ast
import os
from pathlib import Path
import struct
import unittest

ROOT = Path(__file__).resolve().parents[2]
CODE = ROOT / 'mini_players_v4' / 'athena_reference.py'
ASSETS = ROOT / 'mini_players_v4' / 'assets'

class AthenaReferenceContract(unittest.TestCase):
    def test_syntax(self):
        ast.parse(CODE.read_text(encoding='utf8'))
        ast.parse((ROOT/'run_athena_reference_v4.py').read_text(encoding='utf8'))

    def test_no_task_data_or_network_access(self):
        tree=ast.parse(CODE.read_text('utf8'))
        libs=set()
        for n in ast.walk(tree):
            if isinstance(n,ast.Import): libs.update(a.name.split('.')[0] for a in n.names)
            if isinstance(n,ast.ImportFrom) and n.module: libs.add(n.module.split('.')[0])
        for banned in ('sqlite3','requests','urllib','http','subprocess','TaskTimer','unified_v4','tabs','socket','supabase'):
            self.assertNotIn(banned,libs)
        self.assertNotIn('QSettings',CODE.read_text('utf8'))

    def test_four_approved_png_assets(self):
        expected={'athena_orb.png':(174,168),'athena_capsule.png':(452,93),
                  'athena_overview.png':(455,240),'athena_dialog.png':(662,379)}
        for name, size in expected.items():
            path=ASSETS/name
            self.assertTrue(path.is_file(),name)
            b=path.read_bytes()
            self.assertTrue(b.startswith(b'\x89PNG\r\n\x1a\n'))
            self.assertEqual(struct.unpack('>II',b[16:24]),size)
            self.assertGreater(len(b),5000)

    def test_independent_of_crystal_and_legacy_players(self):
        s=CODE.read_text('utf8')
        for forbidden in ('CrystalApprovedReferenceV4','VinylPlayerV4','ChronographPlayerV4','CircularMiniPlayer'):
            self.assertNotIn(forbidden,s)

    def test_expected_ui_modes(self):
        s=CODE.read_text('utf8')
        for mode in ('orb','capsule','overview','dialog'):
            self.assertIn("'"+mode+"'",s)

try:
    os.environ.setdefault('QT_QPA_PLATFORM','offscreen')
    from PyQt6.QtWidgets import QApplication
    HAS_QT=True
except ImportError:
    HAS_QT=False

@unittest.skipUnless(HAS_QT,'PyQt6 runtime unavailable')
class AthenaReferenceQtSmoke(unittest.TestCase):
    def test_all_modes_scaling(self):
        from mini_players_v4.athena_reference import AthenaApprovedReferenceV4,ART_SIZES,scaled_size
        app=QApplication.instance() or QApplication([])
        w=AthenaApprovedReferenceV4()
        for mode, source in ART_SIZES.items():
            w.set_mode(mode)
            self.assertEqual((w.width(),w.height()),scaled_size(source,0.75))
            self.assertFalse(w._art[mode].isNull())
        w.set_scale(0.85)
        self.assertEqual((w.width(),w.height()),scaled_size(ART_SIZES['dialog'],0.85))
        w.close()
