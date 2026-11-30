"""Pure Athena Mini integration tests, no model/server dependency."""
import sys
import tempfile
import unittest
from datetime import datetime, timezone, timedelta
from pathlib import Path
from types import SimpleNamespace as NS
from unittest.mock import patch

ROOT=Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0,str(ROOT))

from mini_players_v4.athena_chat_runtime import (
    is_today_request,today_summary,checked_test_profile,TestChatLog,
    MAX_INPUT_LENGTH,
)


class AthenaMiniChatTests(unittest.TestCase):
    def test_today_intents(self):
        for text in ('Покажи задачи на сегодня', 'задачи на сегодня?', 'план на сегодня', 'Что у меня на сегодня!'):
            self.assertTrue(is_today_request(text))
        for text in ('удали задачу', 'заверши задачу', 'перенеси на сегодня', 'покажи задачи завтра'):
            self.assertFalse(is_today_request(text))

    def test_real_today_summary_correct_timezone_and_status(self):
        tz=timezone(timedelta(hours=3))
        current=datetime(2026,11,9,10,0,tzinfo=tz)
        def t(hour,status,title):
            return NS(task=title,status=status,deadline=datetime(2026,11,9,hour,0), agreed_deadline=None)
        tasks=[t(13,'Ожидание','Проверка 1С'),t(9,'Время вышло','Установка'),
               t(18,'Успешно','Отчёт'),NS(task='Архив',status='Архив',deadline=datetime(2026,11,9,16,0))]
        summary=today_summary(tasks,3,current=current)
        self.assertIn('На сегодня 3 задач',summary)
        self.assertIn('завершено: 1',summary)
        self.assertIn('просрочено: 1',summary)
        self.assertTrue(summary.index('09:00')<summary.index('13:00')<summary.index('18:00'))
        self.assertNotIn('Архив (',summary)
        self.assertEqual(today_summary([],3,current=current),'На сегодня задач со сроком начала нет.')

    def test_bounded_history_roundtrip_and_invalid_rejected(self):
        with tempfile.TemporaryDirectory() as temp:
            profile=Path(temp)/'TaskTimer_TestSandbox';profile.mkdir()
            dev=Path(temp)/'TaskTimer-4-DEV'
            log=TestChatLog(profile,dev_root=dev)
            self.assertEqual(log.read(),[])
            log.write([{'role':'user','text':'Задачи сегодня'},{'role':'athena','text':'2 задачи'}])
            self.assertEqual(log.read()[-1]['text'],'2 задачи')
            self.assertNotIn('TaskTimer\\',str(log.path))
            with self.assertRaises(ValueError):log.write([{'role':'system','text':'No'}])
            log.path.write_text('"bad"',encoding='utf-8')
            with self.assertRaises(ValueError):log.read()

    def test_outside_profile_denied(self):
        with tempfile.TemporaryDirectory() as temp:
            a=Path(temp)/'TaskTimer';a.mkdir()
            dev=Path(temp)/'TaskTimer-4-DEV'
            with self.assertRaises(RuntimeError):checked_test_profile(a,dev_root=dev)
            with self.assertRaises(RuntimeError):checked_test_profile(a,dev_root=Path(temp)/'Production')

    def test_symlink_refused_if_supported(self):
        with tempfile.TemporaryDirectory() as temp:
            folder=Path(temp)
            source=folder/'source';source.mkdir()
            link=folder/'TaskTimer_TestSandbox'
            try:link.symlink_to(source,target_is_directory=True)
            except (OSError,NotImplementedError):self.skipTest('symlink privilege unavailable')
            with self.assertRaises(RuntimeError):checked_test_profile(link,dev_root=folder/'TaskTimer-4-DEV')

    def test_no_legacy_data_writes_or_remote_ai_in_new_code(self):
        text=(ROOT/'mini_players_v4'/'athena_live_status.py').read_text(encoding='utf-8')
        runtime=(ROOT/'mini_players_v4'/'athena_chat_runtime.py').read_text(encoding='utf-8')
        self.assertNotIn('AthenaExecutor(',text+runtime)
        self.assertNotIn('process_request(',text+runtime)
        self.assertNotIn('_route_to_gemini(',text+runtime)
        self.assertNotIn('download_model(',text+runtime)
        self.assertIn('reply_using_existing_local_model',runtime)
        self.assertIn('TestChatLog',text)
        self.assertIn('QLineEdit',text)
        self.assertIn('QTextBrowser',text)
        self.assertIn('threading.Thread(',text)


if __name__=='__main__':unittest.main()
