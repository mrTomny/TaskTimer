"""Crystal V4 approved art: regression for dynamically-rendered, text-free layers.

The image-content checks do NOT claim Windows GUI success. Real inspection of
window scale, alpha and elapsed time must still run with PyQt6 on Windows.
"""
from __future__ import annotations
import ast
import hashlib
import struct
import unittest
import zlib
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
ASSETS = ROOT / 'mini_players_v4' / 'assets'


def rgba_png(path):
    data = path.read_bytes()
    if data[:8] != b'\x89PNG\r\n\x1a\n':
        raise ValueError('not PNG')
    w, h, depth, ctype, _, _, _ = struct.unpack('>IIBBBBB', data[16:29])
    if (depth, ctype) != (8, 6):
        raise ValueError('expected RGBA PNG8')
    offset = 8; raw = bytearray()
    while offset + 12 <= len(data):
        length = struct.unpack('>I', data[offset:offset+4])[0]
        kind = data[offset+4:offset+8]
        payload = data[offset+8:offset+8+length]
        if kind == b'IDAT': raw.extend(payload)
        offset += 12 + length
        if kind == b'IEND': break
    decoded = zlib.decompress(raw)
    stride = w*4; rows=[]; pos=0
    previous = bytearray(stride)
    for _ in range(h):
        f = decoded[pos]; pos += 1
        row = bytearray(decoded[pos:pos+stride]); pos+=stride
        if len(row)!=stride: raise ValueError('truncated row')
        for j in range(stride):
            left = row[j-4] if j>=4 else 0
            up = previous[j]
            upper_left = previous[j-4] if j>=4 else 0
            if f==1: row[j]=(row[j]+left)&255
            elif f==2: row[j]=(row[j]+up)&255
            elif f==3: row[j]=(row[j]+((left+up)//2))&255
            elif f==4:
                p=left+up-upper_left
                a,b,c=abs(p-left),abs(p-up),abs(p-upper_left)
                predictor=left if a<=b and a<=c else up if b<=c else upper_left
                row[j]=(row[j]+predictor)&255
            elif f!=0: raise ValueError('bad PNG filter')
        rows.append(bytes(row)); previous=row
    return w,h,rows


class ApprovedCrystalArtContracts(unittest.TestCase):
    def test_base_reference_art_has_not_been_replaced(self):
        baseline={
          'crystal_reference_compact.png':'7BD1CC534A07B68A97FB3FDFD92111BCA7B375FE2BAEF1431399CB8B8F36EA23',
          'crystal_reference_expanded.png':'2175378DC92645405203C262A17183F42D13635CDEC6AD7C11D1C12DB3427FA4',
        }
        for name,wanted in baseline.items():
            with self.subTest(name=name):
                actual=hashlib.sha256((ASSETS/name).read_bytes()).hexdigest().upper()
                self.assertEqual(actual,wanted)

    def test_clean_layers_have_matching_geometry_and_transparent_corners(self):
        for name, size in (('crystal_live_compact_backdrop.png',(228,253)),
                          ('crystal_live_expanded_backdrop.png',(515,231))):
            with self.subTest(name=name):
                w,h,rows=rgba_png(ASSETS/name)
                self.assertEqual((w,h),size)
                self.assertEqual(rows[0][3],0)
                self.assertEqual(rows[-1][-1],0)
                self.assertEqual(rows[h//2][(w//2)*4+3],255)
                self.assertGreater((ASSETS/name).stat().st_size, 20_000)

    def test_live_drawer_uses_only_approved_geometry_and_existing_timer(self):
        text=(ROOT/'mini_players_v4'/'crystal_live.py').read_text(encoding='utf-8')
        ast.parse(text)
        self.assertIn('crystal_live_compact_backdrop.png',text)
        self.assertIn('crystal_live_expanded_backdrop.png',text)
        self.assertIn('CompositionMode_Source',text)
        self.assertIn('events.timer_tick.connect(self.refresh_live)',text)
        self.assertIn('return_main_on_mini_close(self)',text)
        self.assertNotIn('QTimer(',text)
        self.assertNotIn('feathered_glass(',text)

    def test_baked_digits_are_absent_from_compact_clock_field(self):
        w,h,rows=rgba_png(ASSETS/'crystal_live_compact_backdrop.png')
        # Text zone in approved reference has printed white digits. Derived
        # backdrop must be dark glass for independent live glyphs from Qt.
        light=0; total=0
        for y in range(169,188):
            row=rows[y]
            for x in range(60,173):
                o=x*4;r,g,b,a=row[o:o+4]
                if r>190 and g>188 and b>190:light+=1
                total+=1
        self.assertLess(light/total,.005,'baked white digits remain in clock field')

if __name__=='__main__':unittest.main()
