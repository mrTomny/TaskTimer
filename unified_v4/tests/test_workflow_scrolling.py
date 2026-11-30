"""Real Qt scrolling contracts; no repositories or working profile."""
import unittest
import os,sys,tempfile
from unittest.mock import patch
from types import SimpleNamespace
from PyQt6.QtWidgets import QApplication,QStackedWidget
from PyQt6.QtCore import Qt
from PyQt6.QtTest import QTest

class WorkflowScrolling(unittest.TestCase):
    @classmethod
    def setUpClass(cls):cls.app=QApplication.instance() or QApplication([])
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory(prefix='TaskTimer-Scroll-Test-')
        self.env=patch.dict(os.environ,{'APPDATA':self.tmp.name});self.env.start()
        self.argv=patch.object(sys,'argv',['run_tasktimer_v4.py','--test']);self.argv.start()
        self.addCleanup(self.tmp.cleanup);self.addCleanup(self.env.stop);self.addCleanup(self.argv.stop)
        self.addCleanup(self._close_test_logs)
    def _close_test_logs(self):
        import logging
        from pathlib import Path
        for ref in list(logging._handlerList):
            handler=ref()
            filename=getattr(handler,'baseFilename',None)
            if filename and Path(filename).is_relative_to(self.tmp.name):handler.close()
    def test_tasks_drag_scroll_filter_and_resize(self):
        from visual_prototype_v4.panels import TaskSidebar
        view=TaskSidebar();view.tasks=view.tasks*30;view.filter_items();view.resize(265,550);view.show();QTest.qWait(30)
        try:
            bar=view.scrollbar;self.assertGreater(bar.maximum(),0)
            bar.setValue(bar.maximum());QTest.qWait(10)
            self.assertEqual(view.scroll,bar.maximum())
            self.assertTrue(any(label==view.tasks[view.indices[-1]].title for rect,fn,label in view.hits if rect.top()>=141))
            view.search.setText('No matching tasks');QTest.qWait(10)
            self.assertEqual(bar.maximum(),0);self.assertFalse(bar.isVisible())
        finally:view.close()
    def test_history_full_range_and_compact_tab(self):
        from visual_prototype_v4.panels import InspectorPanel
        from visual_prototype_v4.live_adapter import history_rows
        data=SimpleNamespace(history=[SimpleNamespace(action=str(i),timestamp=None) for i in range(90)])
        self.assertEqual(len(history_rows(data,limit=None)),90)
        view=InspectorPanel();view.history_entries=history_rows(data,limit=None);view.resize(330,440);view.show();QTest.qWait(20)
        try:
            bar=view.history_scrollbar;self.assertGreater(bar.maximum(),0)
            bar.setValue(bar.maximum());QTest.qWait(10);self.assertEqual(bar.value(),bar.maximum())
            view.resize(330,250);view.choose_tab('История');view.update();QTest.qWait(20)
            self.assertTrue(bar.isVisible());self.assertGreater(bar.pageStep(),100)
            view.choose_tab('Файлы');view.update();QTest.qWait(10);self.assertFalse(bar.isVisible())
        finally:view.close()
    def test_hidden_chat_opens_at_end_and_can_read_older_messages(self):
        from visual_athena_v4.window import AthenaV4Window
        stack=QStackedWidget();from PyQt6.QtWidgets import QWidget
        stack.addWidget(QWidget());view=AthenaV4Window();stack.addWidget(view)
        original=view.session.current.messages[0]
        view.session.current.messages=[original]*60;view._render_messages()
        stack.resize(1100,720);stack.show();QTest.qWait(20);stack.setCurrentWidget(view);QTest.qWait(60)
        try:
            bar=view.chat_area.verticalScrollBar();self.assertGreater(bar.maximum(),0)
            self.assertEqual(bar.value(),bar.maximum())
            bar.setValue(0);QTest.qWait(20);self.assertEqual(bar.value(),0)
            stack.setCurrentIndex(0);stack.setCurrentWidget(view);QTest.qWait(30)
            self.assertEqual(bar.value(),bar.maximum())
        finally:stack.close()
    def test_short_template_popup_keeps_complete_rows_on_reopen(self):
        from unified_v4.modals import V4TaskDialog
        from unified_v4.combo_popup_guard import install_combo_popup_guard
        install_combo_popup_guard(self.app)
        rows=[(i,'Шаблон '+str(i),'текст','[]','#ab55cc') for i in range(2)]
        dialog=V4TaskDialog(get_templates_cb=lambda:rows);dialog.show();QTest.qWait(20)
        try:
            combo=dialog.template_combo
            for _ in range(2):
                combo.showPopup();QTest.qWait(30)
                view=combo.view()
                self.assertGreaterEqual(view.viewport().height(),sum(view.sizeHintForRow(i) for i in range(3)))
                combo.hidePopup()
            rows.extend((i,'Шаблон '+str(i),'текст','[]','#ab55cc') for i in range(2,80))
            dialog.load_templates();combo.showPopup();QTest.qWait(30)
            view=combo.view();self.assertGreaterEqual(view.viewport().height(),6*view.sizeHintForRow(0))
            index=combo.model().index(65,0);view.setCurrentIndex(index);view.scrollTo(index);QTest.qWait(20)
            QTest.mouseClick(view.viewport(),Qt.MouseButton.LeftButton,pos=view.visualRect(index).center())
            self.assertEqual(combo.currentData()[0],64)
            self.assertEqual(dialog.task_input.text(),'текст')
        finally:dialog.close()
