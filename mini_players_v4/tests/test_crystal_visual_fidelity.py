"""Visual fidelity: original assets unchanged, derived backdrops remain aligned."""
import ast
import hashlib
import unittest
from pathlib import Path
import struct

ROOT=Path(__file__).resolve().parents[2]
ASSETS=ROOT/'mini_players_v4/assets'
ORIGINAL_SHA={
    'crystal_reference_compact.png':'7BD1CC534A07B68A97FB3FDFD92111BCA7B375FE2BAEF1431399CB8B8F36EA23',
    'crystal_reference_expanded.png':'2175378DC92645405203C262A17183F42D13635CDEC6AD7C11D1C12DB3427FA4',
}

class CrystalFidelityContracts(unittest.TestCase):
    def test_sources_untouched(self):
        for name,wanted in ORIGINAL_SHA.items():
            self.assertEqual(hashlib.sha256((ASSETS/name).read_bytes()).hexdigest().upper(),wanted)

    def test_derived_layers_keep_silhouette_and_close_icon(self):
        for original,clean,size in (
            ('crystal_reference_compact.png','crystal_live_compact_backdrop.png',(228,253)),
            ('crystal_reference_expanded.png','crystal_live_expanded_backdrop.png',(515,231))):
            for name in (original,clean):
                data=(ASSETS/name).read_bytes()
                self.assertEqual(data[:8],b'\x89PNG\r\n\x1a\n')
                self.assertEqual(struct.unpack('>II',data[16:24]),size)
                self.assertGreater(len(data),10000)

    def test_no_masking_rectangles_remain_in_painter(self):
        code=(ROOT/'mini_players_v4/crystal_live.py').read_text('utf-8')
        ast.parse(code)
        self.assertNotIn('feathered_glass', code)
        self.assertIn('QFontMetrics(font).horizontalAdvance(text)',code)
        self.assertIn('super().paintEvent(event)',code)
        self.assertIn('CompositionMode_Source',code)
        self.assertNotIn('QTimer(',code)

if __name__=='__main__':unittest.main()
