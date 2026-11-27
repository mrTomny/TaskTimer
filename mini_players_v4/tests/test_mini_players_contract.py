"""Source-only checks for Mini Players V4; no Qt runtime required."""
from __future__ import annotations
import ast
import importlib.util
from pathlib import Path
import sys
import unittest

ROOT=Path(__file__).resolve().parents[1]
MODEL=ROOT/'demo_model.py'
spec=importlib.util.spec_from_file_location('_mini_players_demo_model',MODEL)
module=importlib.util.module_from_spec(spec)
sys.modules[spec.name]=module
spec.loader.exec_module(module)


class MiniPlayersV4Contract(unittest.TestCase):
    def test_demo_timer_values(self):
        snap=module.timer_demo()
        self.assertEqual(snap.title,'Обновление базы 1С')
        self.assertEqual(snap.remaining,'01:42:18')
        self.assertEqual(snap.progress,58)

    def test_demo_athena_values(self):
        data=module.athena_demo()
        self.assertEqual(data.prompt,'Покажи задачи на сегодня')
        self.assertEqual(data.total_tasks,8)
        self.assertEqual(data.urgent,2)

    def test_demo_model_pure(self):
        tree=ast.parse(MODEL.read_text(encoding='utf-8'))
        imports=[x.module for x in ast.walk(tree) if isinstance(x,ast.ImportFrom)]
        self.assertEqual(imports,['__future__','dataclasses'])
        self.assertFalse(any(isinstance(x,ast.Import) for x in ast.walk(tree)))

    def test_window_classes(self):
        source=(ROOT/'window.py').read_text(encoding='utf-8')
        for class_name in ('CrystalMiniPlayerWindow','VinylMiniPlayerWindow',
                           'ChronographMiniPlayerWindow','AthenaMiniWindow'):
            self.assertIn(f'class {class_name}',source)

    def test_four_floating_windows(self):
        source=(ROOT/'window.py').read_text(encoding='utf-8')
        self.assertIn('Qt.WindowType.Tool | Qt.WindowType.FramelessWindowHint',source)
        self.assertIn('WA_TranslucentBackground',source)
        self.assertIn('toggle_pin',source)
        self.assertIn('toggle_mode',source)

    def test_launcher_options(self):
        source=(ROOT/'launcher.py').read_text(encoding='utf-8')
        for key in ('crystal','vinyl','chronograph','athena','all'):
            self.assertIn(key,source)
        self.assertIn('grab().save',source)

    def test_no_data_storage_or_network(self):
        blob='\n'.join(p.read_text(encoding='utf-8') for p in ROOT.glob('*.py'))
        banned=('sqlite3','requests.','supabase','yandex','webdav', 'AppData',
                'QSettings','TaskTimerCloud','CloudManager','AthenaCoreProvider')
        self.assertFalse(any(x in blob for x in banned))

    def test_visual_only_modules_have_no_legacy_workspace(self):
        pure_files=('demo_model.py','theme.py','widgets.py','window.py',
                    'launcher.py','crystal_reference.py')
        banned=('ClassicWorkspace','Classic4Preview','TaskTimer.py','tabs.',
                'tasktimer_v4.workspace')
        for filename in pure_files:
            content=(ROOT/filename).read_text(encoding='utf-8')
            self.assertFalse(any(term in content for term in banned),filename)

    def test_avatar_asset_is_present(self):
        resource=ROOT/'assets'/'athena_avatar.png'
        self.assertTrue(resource.is_file())
        self.assertGreater(resource.stat().st_size,10_000)

    def test_entrypoint(self):
        text=(ROOT.parent/'run_mini_players_v4.py').read_text(encoding='utf-8')
        self.assertIn('from mini_players_v4.launcher import main',text)


if __name__=='__main__':unittest.main()
