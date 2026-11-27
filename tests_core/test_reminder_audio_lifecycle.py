"""Regression: asynchronous reminder audio belongs to the visible popup."""
from datetime import datetime, timezone
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

from PyQt6.QtWidgets import QApplication, QWidget
from tabs.utils import NotificationService
from unified_v4.athena_reminders_ui import AthenaReminderDelivery


class ReminderAudioLifecycle(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def setUp(self):
        self.host = QWidget()
        self.host.controller = SimpleNamespace(db_manager=Mock())
        self.host.tz_offset = 0
        self.host.sound_type = 'custom'
        self.host.sound_path = 'alarm.mp3'
        self.host.volume_level = 100
        bridge = Mock();bridge.host = self.host;bridge.store.read.return_value = []
        self.host._v4_athena_shared_conversation = bridge
        with patch('unified_v4.athena_reminders_ui.ReminderEngine') as engine:
            engine.return_value.describe.return_value = 'Reminder'
            self.delivery = AthenaReminderDelivery(self.host)
        self.now = datetime.now(timezone.utc)
        self.rows = [{'id': 'a'*32}]
        self.backend = patch('tabs.utils.winsound', Mock(SND_FILENAME=1,SND_ASYNC=2,SND_LOOP=8,SND_ALIAS=16)).start()
        self.mci = Mock()
        self.windll = patch('tabs.utils.ctypes.windll', SimpleNamespace(winmm=SimpleNamespace(mciSendStringW=self.mci)), create=True)
        self.windll.start()
        self.path = patch('tabs.utils.os.path.exists', return_value=True);self.path.start()
        self.addCleanup(patch.stopall)
        self.addCleanup(self.host.deleteLater)
        self.addCleanup(NotificationService.stop_sound)
        self.addCleanup(self.delivery.shutdown)

    def deliver(self):
        self.delivery.deliver(self.rows,self.now)
        popup = self.delivery.popup
        self.assertIs(NotificationService._sound_owner,popup.sound_owner)
        self.mci.reset_mock();self.backend.PlaySound.reset_mock()
        return popup

    def assert_stopped(self):
        self.assertIsNone(self.delivery.popup)
        self.assertIsNone(NotificationService._sound_owner)
        self.mci.assert_any_call('stop CustomAlert',None,0,None)
        self.mci.assert_any_call('close CustomAlert',None,0,None)
        self.backend.PlaySound.assert_called_with(None,0)

    def test_accept_stops_mp3(self):
        self.deliver();self.delivery.act([self.rows[0]['id']],'dismiss');self.assert_stopped()
        self.delivery.engine.act.assert_called_once()

    def test_snooze_stops_audio(self):
        self.deliver();self.delivery.act([self.rows[0]['id']],'snooze');self.assert_stopped()
        self.assertEqual(self.delivery.engine.act.call_args.args[1],'snooze')

    def test_close_button_and_timeout_stop_audio(self):
        popup=self.deliver();popup.close();self.assert_stopped()
        popup=self.deliver();popup._close_timer.timeout.emit();self.assert_stopped()

    def test_open_and_shutdown_stop_audio(self):
        self.host._v4_crystal_workspace=Mock()
        self.host._v4_crystal_workspace.open_route.return_value=True
        self.deliver();self.delivery.open_dialogue();self.assert_stopped()
        self.deliver();self.delivery.shutdown();self.assert_stopped()

    def test_newer_alert_is_not_stopped_by_old_popup(self):
        popup=self.deliver()
        NotificationService.play_sound('custom','new.mp3',owner=None)
        self.mci.reset_mock();self.backend.PlaySound.reset_mock()
        popup.close();self.assertIsNone(self.delivery.popup)
        self.mci.assert_not_called();self.backend.PlaySound.assert_not_called()

    def test_old_owner_cannot_stop_replacement(self):
        old=self.deliver();new=self.deliver()
        NotificationService.stop_owned_sound(old.sound_owner)
        self.assertIs(NotificationService._sound_owner,new.sound_owner)
        self.mci.assert_not_called()

    def test_chat_action_stops_matching_popup_only(self):
        self.deliver();self.delivery.reminder_acted(['b'*32])
        self.assertIsNotNone(self.delivery.popup);self.mci.assert_not_called()
        self.delivery.engine.outstanding.return_value=self.rows
        self.delivery.commands.execute('Принято · aaaaaaaa');self.assert_stopped()

    def test_muted_popup_does_not_stop_other_sound(self):
        NotificationService.play_sound('custom','other.mp3')
        self.host.volume_level=0
        self.mci.reset_mock();self.backend.PlaySound.reset_mock()
        self.delivery.deliver(self.rows,self.now);self.delivery.close_popup()
        self.mci.assert_not_called();self.backend.PlaySound.assert_not_called()

    def test_wav_uses_supported_stop_command(self):
        self.host.sound_path='alarm.wav';self.deliver()
        self.delivery.close_popup();self.assert_stopped()
