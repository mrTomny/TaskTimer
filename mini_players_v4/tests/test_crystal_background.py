"""Local pure model and source contracts for Crystal floating background mode."""
import sys
import json
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
from mini_players_v4.crystal_background_state import (
    DEFAULT_STATE, read_crystal_state, write_crystal_state,
    normalize_state, valid_task_id,
)

class CrystalBackgroundContract(unittest.TestCase):
    def test_default_and_round_trip_only_test_profile(self):
        with tempfile.TemporaryDirectory() as temp:
            target=Path(temp)/'TaskTimer_TestSandbox'/'mini_players_v4'/'crystal_window.json'
            self.assertEqual(read_crystal_state(target), DEFAULT_STATE)
            sample={'compact':False,'scale':.85,'opacity':.95,'pinned':True,
                    'task_id':'task-id','position':[270,300]}
            write_crystal_state(target,sample)
            self.assertEqual(read_crystal_state(target),sample)
            self.assertEqual(len(list(target.parent.glob('*.tmp'))),0)

    def test_reject_other_profile(self):
        with tempfile.TemporaryDirectory() as temp:
            wrong=Path(temp)/'TaskTimer'/'mini_players_v4'/'crystal_window.json'
            with self.assertRaises(ValueError):
                write_crystal_state(wrong, {})
            self.assertFalse(wrong.exists())

    def test_bad_values_fallback(self):
        value=normalize_state({'scale':8,'opacity':0.1,'position':[12,'3'],
                               'task_id':[], 'compact':'no', 'pinned':1})
        self.assertEqual(value, DEFAULT_STATE)
        self.assertIsNone(valid_task_id('../../invalid'*50))

    def test_corrupted_state_read_only(self):
        with tempfile.TemporaryDirectory() as temp:
            target=Path(temp)/'TaskTimer_TestSandbox'/'mini_players_v4'/'crystal_window.json'
            target.parent.mkdir(parents=True)
            target.write_text('{not-json',encoding='utf-8')
            self.assertEqual(read_crystal_state(target), DEFAULT_STATE)
            self.assertEqual(target.read_text(encoding='utf-8'),'{not-json')

    def test_reject_symlink_state(self):
        with tempfile.TemporaryDirectory() as temp:
            target=Path(temp)/'TaskTimer_TestSandbox'/'mini_players_v4'/'crystal_window.json'
            target.parent.mkdir(parents=True)
            outside=Path(temp)/'other.json'; outside.write_text('secret')
            try: target.symlink_to(outside)
            except (NotImplementedError, OSError): self.skipTest('symlinks not permitted')
            with self.assertRaises(ValueError): write_crystal_state(target,{})
            self.assertEqual(outside.read_text(),'secret')

    def test_window_is_parentless_and_pins_its_own_task(self):
        source=(ROOT/'mini_players_v4/crystal_live.py').read_text(encoding='utf-8')
        self.assertNotIn('self.setParent(parent',source)
        self.assertIn('super().__init__(compact=True)',source)
        self.assertIn('self._selected_task_id',source)
        self.assertIn('self._task_repo.get_all()',source)
        self.assertIn('events.action_start_work.emit(fresh)',source)
        self.assertIn('events.action_mark_success.emit(fresh)',source)
        self.assertNotIn('self._home._timer_action(',source)
        self.assertNotIn('QTimer(',source)
        self.assertNotIn('sqlite3',source)

    def test_workspace_keeps_strong_host_ref_and_tray_action(self):
        ws=(ROOT/'unified_v4/workspace.py').read_text(encoding='utf-8')
        tray=(ROOT/'unified_v4/crystal_tray_integration.py').read_text(encoding='utf-8')
        launcher=(ROOT/'unified_v4/launcher.py').read_text(encoding='utf-8')
        self.assertIn('self.main_win._crystal_v4_live = widget',ws)
        self.assertIn('def crystal_to_background(self)',ws)
        self.assertIn('CrystalLiveV4(self.screens[\'home\'], self.main_win)',ws)
        self.assertIn('Мини-плеер V4 — открыть',tray)
        self.assertIn('install_crystal_tray(win)',launcher)

    def test_painter_reuses_original_art(self):
        source=(ROOT/'mini_players_v4/crystal_live.py').read_text(encoding='utf-8')
        self.assertIn('CrystalApprovedReferenceV4',source)
        self.assertIn('super().paintEvent(event)',source)
        self.assertNotIn('QPixmap.save',source)

if __name__ == '__main__': unittest.main()
