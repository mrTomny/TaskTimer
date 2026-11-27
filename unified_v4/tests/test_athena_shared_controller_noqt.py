"""Coordinator contract without PyQt6: signal/update/serialization/error paths.

The Windows GUI test is separate and must still run on the target machine.
"""
from __future__ import annotations

import importlib
import sys
import tempfile
import time
import types
import unittest
from pathlib import Path
from types import SimpleNamespace as NS
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
from mini_players_v4.athena_chat_runtime import LocalAthenaDialogue
from tabs.time_service import now


class BoundSignal:
    def __init__(self): self.slots=[]
    def connect(self, cb): self.slots.append(cb)
    def emit(self):
        for cb in tuple(self.slots): cb()


class SignalProperty:
    def __set_name__(self, owner, name): self.key='__signal_'+name
    def __get__(self, obj, cls):
        if obj is None: return self
        return obj.__dict__.setdefault(self.key, BoundSignal())


class FakeTimer:
    def __init__(self, parent=None): self.timeout=BoundSignal();self.active=False
    def setInterval(self, x): self.interval=x
    def setSingleShot(self, value): self.single_shot=value
    def start(self):self.active=True
    def stop(self):self.active=False


class FakeQObject:
    def __init__(self, parent=None): self.parent=parent


class SharedControllerWithoutQtTests(unittest.TestCase):
    def setUp(self):
        if ROOT.name != 'TaskTimer-4-DEV':
            self.skipTest('needs isolated DEV')
        self.temp=tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.profile=Path(self.temp.name)/'TaskTimer_TestSandbox';self.profile.mkdir()
        self.host=NS(is_test_mode=True, app_dir=str(self.profile), tz_offset=3)
        class Repo:
            def get_all(self):
                return [NS(task='Обновить тестовую базу 1С', status='Ожидание',
                           deadline=now(3),agreed_deadline=None)]
        self.repo=Repo()
        core=types.ModuleType('PyQt6.QtCore')
        core.QObject=FakeQObject;core.QTimer=FakeTimer;core.pyqtSignal=lambda:SignalProperty()
        core.QCoreApplication=NS(instance=lambda: None)
        root=types.ModuleType('PyQt6');root.QtCore=core
        self.patch=patch.dict(sys.modules,{'PyQt6':root,'PyQt6.QtCore':core})
        self.patch.start();self.addCleanup(self.patch.stop)
        sys.modules.pop('unified_v4.athena_shared_conversation',None)
        module=importlib.import_module('unified_v4.athena_shared_conversation')
        self.addCleanup(lambda:sys.modules.pop('unified_v4.athena_shared_conversation',None))
        self.coordinator=module.AthenaSharedConversation(self.host,self.repo)

    def test_today_is_synchronous_and_has_no_model_call(self):
        hits=[]
        self.coordinator.history_changed.connect(lambda:hits.append('history'))
        with patch.object(LocalAthenaDialogue,'ask',side_effect=AssertionError('No Qwen for today')):
            self.assertTrue(self.coordinator.submit('Покажи задачи на сегодня'))
        self.assertEqual([entry['role'] for entry in self.coordinator.store.read()],['user','athena'])
        self.assertIn('Обновить тестовую базу',self.coordinator.store.read()[-1]['text'])
        self.assertFalse(self.coordinator.busy)
        self.assertGreaterEqual(len(hits),2)

    def test_second_request_while_local_model_busy_is_refused(self):
        from threading import Event
        gate=Event()
        def ask(*args,**kwargs):
            gate.wait(2)
            return 'Ответ готов'
        with patch.object(LocalAthenaDialogue,'ask',side_effect=ask):
            self.assertTrue(self.coordinator.submit('Первый запрос'))
            self.assertFalse(self.coordinator.submit('Второй запрос'))
            self.assertIn('Дождись',self.coordinator.last_error)
            gate.set()
            for _ in range(300):
                if not self.coordinator._inbox.empty(): break
                time.sleep(.005)
            self.coordinator._drain()
        self.assertFalse(self.coordinator.busy)
        texts=[e['text'] for e in self.coordinator.store.read()]
        self.assertIn('Первый запрос',texts)
        self.assertIn('Ответ готов',texts)
        self.assertNotIn('Второй запрос',texts)

    def test_existing_history_supplied_as_bounded_context(self):
        previous=[{'role':'user','text':'Вчера мы обсуждали 1С'}]
        self.coordinator.store.log.write(previous)
        captured=[]
        def answer(prompt,history=None):
            captured.extend(history or [])
            return 'Продолжаем'
        with patch.object(LocalAthenaDialogue,'ask',side_effect=answer):
            self.assertTrue(self.coordinator.submit('Продолжим?'))
            for _ in range(300):
                if not self.coordinator._inbox.empty(): break
                time.sleep(.005)
            self.coordinator._drain()
        self.assertEqual(captured,previous)
        self.assertEqual(self.coordinator.store.read()[-1]['text'],'Продолжаем')

    def test_cancelled_late_response_cannot_enter_shared_history(self):
        from threading import Event
        gate=Event()
        def ask(*args,**kwargs):
            gate.wait(2)
            return 'Late response must be discarded'
        with patch.object(LocalAthenaDialogue,'ask',side_effect=ask):
            self.assertTrue(self.coordinator.submit('Long request'))
            self.coordinator.cancel()
            self.assertFalse(self.coordinator.busy)
            self.assertFalse(self.coordinator.submit('Concurrent request'))
            gate.set()
            self.coordinator._worker.join(timeout=2)
            self.coordinator._drain()
        self.assertEqual([x['text'] for x in self.coordinator.store.read()],['Long request'])

    def test_timeout_marks_request_finished_without_fake_answer(self):
        self.coordinator.busy=True
        self.coordinator._timeout.timeout.emit()
        self.assertFalse(self.coordinator.busy)
        self.assertIn('ожидания',self.coordinator.last_error)
        self.assertEqual(self.coordinator.store.read(),[])


if __name__=='__main__':unittest.main()
