from __future__ import annotations
import ast
from pathlib import Path
import unittest
import struct

ROOT = Path(__file__).resolve().parents[2]
MODULE = ROOT / 'mini_players_v4' / 'crystal_reference.py'
ASSETS = ROOT / 'mini_players_v4' / 'assets'

class CrystalFidelityContract(unittest.TestCase):
    def test_python_syntax(self):
        ast.parse(MODULE.read_text(encoding='utf8'))
        ast.parse((ROOT / 'run_crystal_reference_v4.py').read_text(encoding='utf8'))

    def test_no_network_or_data_layer(self):
        tree = ast.parse(MODULE.read_text(encoding='utf8'))
        imports = {n.names[0].name.split('.')[0] for n in ast.walk(tree) if isinstance(n,ast.Import)}
        imports.update({n.module.split('.')[0] for n in ast.walk(tree) if isinstance(n,ast.ImportFrom) and n.module})
        for banned in ['sqlite3','requests','urllib','subprocess','tabs','unified_v4','TaskTimer']:
            self.assertNotIn(banned,imports)

    def test_asset_png_signatures_dimensions(self):
        for name,size in [('crystal_reference_compact.png',(228,253)),('crystal_reference_expanded.png',(515,231))]:
            p=ASSETS/name
            self.assertTrue(p.exists())
            b=p.read_bytes()
            self.assertTrue(b.startswith(b'\x89PNG\r\n\x1a\n'))
            self.assertEqual(struct.unpack('>II',b[16:24]), size)
            self.assertTrue(len(b)>40000)

    def test_no_other_miniplayer_mutation(self):
        s=MODULE.read_text('utf8')
        self.assertNotIn('VinylPlayerV4',s)
        self.assertNotIn('ChronographPlayerV4',s)
        self.assertNotIn('AthenaMiniV4',s)

try:
    from PyQt6.QtWidgets import QApplication
    HAS_QT=True
except ImportError:
    HAS_QT=False

@unittest.skipUnless(HAS_QT,'PyQt6 runtime unavailable')
class CrystalFidelityQtSmoke(unittest.TestCase):
    def test_windows_and_mode_switch(self):
        from mini_players_v4.crystal_reference import CrystalApprovedReferenceV4, COMPACT_SIZE, EXPANDED_SIZE
        app=QApplication.instance() or QApplication([])
        w=CrystalApprovedReferenceV4()
        self.assertEqual((w.width(),w.height()), COMPACT_SIZE)
        self.assertFalse(w._compact_art.isNull())
        w.toggle_mode()
        self.assertEqual((w.width(),w.height()), EXPANDED_SIZE)
        w.toggle_mode()
        self.assertEqual((w.width(),w.height()), COMPACT_SIZE)
        w.close()
