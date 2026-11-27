"""Mini-player close/restore contract; no Qt runtime needed."""
import ast, importlib.util, unittest
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2]
module_path=ROOT/'mini_players_v4'/'mini_close_lifecycle.py'
spec=importlib.util.spec_from_file_location('miniplayer_close_lifecycle',module_path)
lifecycle=importlib.util.module_from_spec(spec)
spec.loader.exec_module(lifecycle)

class Host:
    def __init__(self, visible=False, minimized=False):
        self.visible=visible; self.minimized=minimized; self.force_quit=False; self.calls=[]
    def isVisible(self):return self.visible
    def isMinimized(self):return self.minimized
    def showNormal(self):self.calls.append('normal');self.visible=True
    def show(self):self.calls.append('show');self.visible=True
    def raise_(self):self.calls.append('raise')
    def activateWindow(self):self.calls.append('activate')

class Mini:
    def __init__(self, host):
        self._host=host;self._mini_active_in_background=True;self._mini_switch_in_progress=False

class CloseRestoreTests(unittest.TestCase):
    def test_user_close_restores_background_host_once(self):
        host=Host();mini=Mini(host)
        self.assertTrue(lifecycle.return_main_on_mini_close(mini))
        self.assertEqual(host.calls,['show','raise','activate'])
        self.assertFalse(lifecycle.return_main_on_mini_close(mini))
    def test_do_not_change_visible_main(self):
        host=Host(visible=True);mini=Mini(host)
        self.assertFalse(lifecycle.return_main_on_mini_close(mini));self.assertEqual(host.calls,[])
    def test_shutdown_does_not_reopen(self):
        host=Host();host.force_quit=True;mini=Mini(host)
        self.assertFalse(lifecycle.return_main_on_mini_close(mini));self.assertEqual(host.calls,[])
    def test_internal_skin_switch_does_not_reopen(self):
        host=Host();mini=Mini(host);mini._mini_switch_in_progress=True
        self.assertFalse(lifecycle.return_main_on_mini_close(mini));self.assertFalse(mini._mini_active_in_background)
        self.assertEqual(host.calls,[])
    def test_minimized_host_uses_show_normal(self):
        host=Host(minimized=True);mini=Mini(host)
        self.assertTrue(lifecycle.return_main_on_mini_close(mini))
        self.assertEqual(host.calls[:1],['normal'])
    def test_visuals_and_services_unchanged(self):
        paths=['mini_players_v4/athena_live_status.py',
               'mini_players_v4/crystal_live.py', 'unified_v4/workspace.py']
        for item in paths:ast.parse((ROOT/item).read_text('utf-8'))
        a=(ROOT/paths[0]).read_text('utf-8');c=(ROOT/paths[1]).read_text('utf-8');w=(ROOT/paths[2]).read_text('utf-8')
        self.assertIn('self._mini_close_button.clicked.connect(self.close)',a)
        self.assertIn('self._mini_close_button.clicked.connect(self.close)',c)
        self.assertIn('self._mini_switch_in_progress = True',w.replace('other._mini_switch_in_progress','self._mini_switch_in_progress'))
        self.assertIn('seamless_text_cover((114, 46, 270, 31)',a)
        self.assertIn('from mini_players_v4.mini_close_lifecycle import return_main_on_mini_close',a)
        self.assertIn('from mini_players_v4.mini_close_lifecycle import return_main_on_mini_close',c)

if __name__=='__main__':unittest.main()
