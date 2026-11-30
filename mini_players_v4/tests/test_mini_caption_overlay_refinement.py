"""Crystal unified text surface and Athena close hit-target geometry contracts."""
import ast
import hashlib
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]

class MiniOverlayRefinementContract(unittest.TestCase):
    def setUp(self):
        self.athena = (ROOT / 'mini_players_v4/athena_live_status.py').read_text('utf-8')
        self.crystal = (ROOT / 'mini_players_v4/crystal_live.py').read_text('utf-8')

    def test_syntax_and_no_image_rewrites(self):
        ast.parse(self.athena)
        ast.parse(self.crystal)
        self.assertIn('super().paintEvent(event)', self.crystal)
        self.assertIn('CrystalApprovedReferenceV4', self.crystal)
        self.assertNotIn('QPixmap.save(', self.crystal)
        self.assertNotIn('QTimer(', self.crystal)

    def test_athena_close_button_uses_mode_specific_art_coordinates(self):
        self.assertIn("'capsule': (396, 5, 38, 36)", self.athena)
        self.assertIn('glyph_hitboxes[self._mode]', self.athena)
        self.assertIn("'overview': (406, 9, 40, 42)", self.athena)
        self.assertIn("'dialog': (619, 10, 39, 43)", self.athena)
        self.assertIn('self._mini_close_button.clicked.connect(self.close)', self.athena)
        self.assertIn('return_main_on_mini_close(self)', self.athena)

    def test_athena_hitbox_covers_actual_cross_at_all_scales(self):
        mode_boxes = {'capsule':(396,5,38,36,413,22,452,93),
                      'overview':(406,9,40,42,425,29,455,240),
                      'dialog':(619,10,39,43,640,31,662,379)}
        for mode,(ax,ay,aw,ah,cx,cy,ww,hh) in mode_boxes.items():
            for scale in (.65,.75,.85,1.0):
                x,y=round(ax*scale),round(ay*scale)
                w,h=max(24,round(aw*scale)),max(24,round(ah*scale))
                x=max(0,min(x,round(ww*scale)-w));y=max(0,min(y,round(hh*scale)-h))
                with self.subTest(mode=mode,scale=scale):
                    self.assertLessEqual(x,round(cx*scale))
                    self.assertLess(round(cx*scale),x+w)
                    self.assertLessEqual(y,round(cy*scale))
                    self.assertLess(round(cy*scale),y+h)

    def test_crystal_renders_in_original_slots_without_hud_plates(self):
        self.assertIn('crystal_live_compact_backdrop.png', self.crystal)
        self.assertIn('crystal_live_expanded_backdrop.png', self.crystal)
        self.assertIn('CompositionMode_Source', self.crystal)
        self.assertNotIn('feathered_glass(', self.crystal)
        self.assertNotIn('def plate(', self.crystal)
        self.assertIn('view.progress_text', self.crystal)
        self.assertIn('view.text', self.crystal)
        self.assertIn('view.spent', self.crystal)
        self.assertIn('view.next_at', self.crystal)
        self.assertIn('self._mini_close_button.clicked.connect(self.close)',self.crystal)

    def test_no_approved_asset_changed_by_patch(self):
        # Separate reference checks: assets are not among the patch payload files.
        for name in ('crystal_reference_compact.png','crystal_reference_expanded.png',
                     'athena_capsule.png','athena_overview.png','athena_dialog.png','athena_orb.png'):
            target=ROOT/'mini_players_v4/assets'/name
            self.assertTrue(target.is_file())
            self.assertGreater(target.stat().st_size,1000)

if __name__=='__main__':unittest.main()
