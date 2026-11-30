"""Tests the actual rule and early handling of read-only today queries.
Runs without PyQt6, a model, a network connection or a TaskTimer database.
"""
import ast
from pathlib import Path
import re
from types import SimpleNamespace
import unittest

ROOT=Path(__file__).resolve().parents[1]
SOURCE=(ROOT/'AI/core/engine.py').read_text(encoding='utf-8')
TREE=ast.parse(SOURCE)


def extracted_helper():
    helper=next(node for node in TREE.body if isinstance(node,ast.FunctionDef) and node.name=='is_direct_today_request')
    exec(compile(ast.Module(body=[helper],type_ignores=[]),'AI/core/engine.py','exec'),{'re':re},scope:={})
    return scope['is_direct_today_request']


class RoutingTests(unittest.TestCase):
    def test_direct_read_only_forms(self):
        matcher=extracted_helper()
        for text in ('Покажи задачи на сегодня','покажи мои задачи на сегодня!',
                     'Что у меня на сегодня?', 'План на сегодня', 'задачи на сегодня'):
            self.assertTrue(matcher(text),text)

    def test_never_steals_mutating_or_complex_requests(self):
        matcher=extracted_helper()
        for text in ('Перенеси задачи на сегодня','Добавь задачу на сегодня',
                     'Покажи и перенеси задачи на сегодня', 'Составь план на сегодня',
                     'Покажи задачи на завтра', 'Удалить все задачи'):
            self.assertFalse(matcher(text),text)

    def test_process_request_returns_before_model_paths(self):
        # Extract the real engine method; the only intentionally implemented
        # local handler is the existing period_summary skill.
        klass=next(node for node in TREE.body if isinstance(node,ast.ClassDef) and node.name=='AthenaCore')
        method=next(n for n in klass.body if isinstance(n,ast.FunctionDef) and n.name=='process_request')
        handler_calls=[]
        def handler(text,tasks,selected_client):
            handler_calls.append((text,tasks))
            return SimpleNamespace(action='chat',source='local',reply_text='На сегодня задач нет')
        scope={'re':re,'AthenaCommand':object,'is_direct_today_request':extracted_helper(),
               'skill_registry':{'period_summary':{'handler':handler}}}
        exec(compile(ast.Module(body=[method],type_ignores=[]),'engine_method','exec'),scope,scope)
        obj=SimpleNamespace(pending_clarification=None,dialog_history=[],
            _try_local_correction=lambda *args:None)
        result=scope['process_request'](obj,'Покажи задачи на сегодня',[])
        self.assertEqual(result.source,'local')
        self.assertEqual(result.action,'chat')
        self.assertEqual(len(handler_calls),1)
        self.assertIn('Пользователь:',obj.dialog_history[0])

    def test_single_engine_instance_per_widget(self):
        text=(ROOT/'AI/widget.py').read_text(encoding='utf-8')
        tree=ast.parse(text)
        klass=next(n for n in tree.body if isinstance(n,ast.ClassDef) and n.name=='SmartAssistantWidget')
        init=next(n for n in klass.body if isinstance(n,ast.FunctionDef) and n.name=='__init__')
        self.assertEqual(sum(1 for n in ast.walk(init) if isinstance(n,ast.Call) and isinstance(n.func,ast.Name) and n.func.id=='AthenaCore'),1)

if __name__=='__main__':unittest.main()
