"""Crystal micro polish: caption geometry and narrow derived-art retouch."""
import ast
import hashlib
import struct
import unittest
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2]

class CrystalMicroPolish(unittest.TestCase):
    def test_caption_leaves_progress_clearance(self):
        text=(ROOT/'mini_players_v4/crystal_live.py').read_text(encoding='utf-8')
        ast.parse(text)
        self.assertIn('text_in_slot(143, 101, 174, 26, view.caption,', text)
        self.assertLessEqual(101+26,131-4)
        self.assertIn('text_in_slot(26, 161, 176, 46, view.text,',text)
        self.assertNotIn('text_in_slot(143, 98, 166, 22, view.caption,',text)

    def test_artwork_and_close_stay_identical(self):
        assets=ROOT/'mini_players_v4/assets'
        original={
         'crystal_reference_compact.png':'7BD1CC534A07B68A97FB3FDFD92111BCA7B375FE2BAEF1431399CB8B8F36EA23',
         'crystal_reference_expanded.png':'2175378DC92645405203C262A17183F42D13635CDEC6AD7C11D1C12DB3427FA4',
        }
        for name,sha in original.items():
            self.assertEqual(hashlib.sha256((assets/name).read_bytes()).hexdigest().upper(),sha)
        for name,size in [('crystal_live_compact_backdrop.png',(228,253)),('crystal_live_expanded_backdrop.png',(515,231))]:
            data=(assets/name).read_bytes()
            self.assertEqual(data[:8],b'\x89PNG\r\n\x1a\n')
            self.assertEqual(struct.unpack('>II',data[16:24]),size)

    def test_safe_lifecycle_unchanged(self):
        text=(ROOT/'mini_players_v4/crystal_live.py').read_text(encoding='utf8')
        self.assertIn('return_main_on_mini_close(self)',text)
        self.assertIn('events.timer_tick.connect(self.refresh_live)',text)
        self.assertNotIn('QTimer(',text)

if __name__=='__main__':unittest.main()
