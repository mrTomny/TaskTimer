"""Regression contract: approved V4 icon does not alter Classic 3.1.1.

Run: python -m unittest discover -s unified_v4/tests -p 'test_v4_app_icon_contract.py'
"""
from __future__ import annotations
import ast, hashlib, json, struct, unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
LAUNCHER = ROOT / 'unified_v4' / 'launcher.py'
APP_ICON = ROOT / 'unified_v4' / 'assets' / 'TaskTimer4.ico'
APPROVED = ROOT / 'visual_prototype_v4' / 'assets' / 'approved_mark.png'
BRAND = ROOT / 'unified_v4/assets/TaskTimer4-brand.json'


class ApprovedIconContract(unittest.TestCase):
    def test_launcher_parses(self):
        ast.parse(LAUNCHER.read_text(encoding='utf-8'))

    def test_icon_is_windows_multiresolution_ico(self):
        binary = APP_ICON.read_bytes()
        reserved, kind, count = struct.unpack_from('<HHH', binary)
        self.assertEqual((reserved, kind, count), (0,1,9))
        widths = sorted(256 if binary[6 + i*16] == 0 else binary[6+i*16] for i in range(count))
        self.assertEqual(widths, [16,20,24,32,40,48,64,128,256])
        for i in range(count):
            entry=struct.unpack_from('<BBBBHHII',binary,6+i*16)
            size=entry[0] or 256;length,offset=entry[-2:];frame=binary[offset:offset+length]
            self.assertEqual(frame[:8],b'\x89PNG\r\n\x1a\n')
            self.assertEqual(struct.unpack_from('>II',frame,16),(size,size))

    def test_brand_is_consistent_in_all_dev_surfaces(self):
        brand=json.loads(BRAND.read_text('utf-8'))
        self.assertGreaterEqual(min(brand['native_size']),1024)
        for rel in brand['ui_marks']:
            self.assertEqual(hashlib.sha256((ROOT/rel).read_bytes()).hexdigest(),brand['ui_logo_sha256'],rel)
        for rel in brand['icons']:
            self.assertEqual(hashlib.sha256((ROOT/rel).read_bytes()).hexdigest(),brand['ico_sha256'],rel)
        master=ROOT/'unified_v4/assets/TaskTimer4-brand-master.png'
        self.assertEqual(hashlib.sha256(master.read_bytes()).hexdigest(),brand['master_sha256'])

    def test_v4_window_application_and_tray_icon(self):
        source = LAUNCHER.read_text('utf-8')
        for clause in ('app.setWindowIcon(approved_icon)',
                       'win.setWindowIcon(approved_icon)',
                       'tray_icon.setIcon(approved_icon)',
                       "'TOMNYLABS.TaskTimer.V4.DEV'"):
            self.assertIn(clause, source)

    def test_no_production_icon_replacement(self):
        source = LAUNCHER.read_text('utf-8')
        self.assertNotIn("app.setWindowIcon(QIcon(get_resource_path('TaskTimer.ico')))", source)
        self.assertIn("if not dev_root_allowed(root)", source)
        self.assertIn("with launch_session():", source)


if __name__ == '__main__':
    unittest.main()
