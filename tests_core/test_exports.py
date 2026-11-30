import csv
from datetime import date,datetime
import importlib.util
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
from tabs.models import Task,HistoryEvent

if not importlib.util.find_spec('PyQt6'):raise unittest.SkipTest('PyQt6 required for report/UI exports')
from unified_v4.export_live import report_rows,write_report

_APP=None


class ReportExports(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        global _APP
        from PyQt6.QtWidgets import QApplication
        _APP=QApplication.instance() or QApplication([])

    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup)
        self.folder=Path(self.tmp.name)
        self.start=self.end=date(2026,11,13)
        self.task=Task(client='=HYPERLINK("https://invalid")',task='Клиент <b> + обновление',deadline=datetime(2026,11,13,19),history=[HistoryEvent(datetime(2026,11,13,10),'Действие <script>')])

    def test_csv_actual_range_archive_dedup_and_formula_safety(self):
        archive=Task(task='Архив',status='Завершено',deadline=self.task.deadline)
        deleted=Task(task='Удалено',deleted=True,deadline=self.task.deadline)
        outside=Task(task='Другая дата',deadline=datetime(2026,11,14))
        undated=Task(task='Без даты',deadline=None)
        path=self.folder/'report.csv'
        count=write_report([self.task,self.task,archive,deleted,outside,undated],self.start,self.end,path)
        with path.open(encoding='utf-8-sig',newline='') as f:rows=list(csv.reader(f,delimiter=';'))
        self.assertEqual(count,2)
        self.assertEqual(len(rows),3)
        self.assertTrue(rows[1][1].startswith("'="))
        self.assertIn('<b>',rows[1][2])

    def test_xlsx_cell_is_a_string_and_pdf_is_real_document(self):
        import openpyxl
        xlsx=self.folder/'report.xlsx';pdf=self.folder/'report.pdf'
        write_report([self.task],self.start,self.end,xlsx)
        workbook=openpyxl.load_workbook(xlsx)
        self.assertEqual(workbook.active['B2'].data_type,'s');workbook.close()
        # PDF printing also runs in a worker in the live export action.
        from PyQt6.QtCore import QThread
        errors=[]
        test=self
        class PrintWorker(QThread):
            def run(self):
                try:write_report([test.task],test.start,test.end,pdf)
                except Exception as exc:errors.append(exc)
        worker=PrintWorker();worker.start()
        self.assertTrue(worker.wait(10_000),'PDF worker did not finish')
        self.assertEqual(errors,[])
        self.assertTrue(pdf.read_bytes().startswith(b'%PDF-'))
        self.assertGreater(pdf.stat().st_size,1000)

    def test_failed_replace_preserves_preexisting_report(self):
        path=self.folder/'report.csv';path.write_bytes(b'old report')
        with patch('unified_v4.export_live.os.replace',side_effect=OSError('disk full')):
            with self.assertRaises(OSError):write_report([self.task],self.start,self.end,path)
        self.assertEqual(path.read_bytes(),b'old report')
        self.assertFalse(list(self.folder.glob('.tt4-report-*')))

    def test_invalid_period_and_wrong_suffix_do_not_create_a_file(self):
        path=self.folder/'tasks.db'
        with self.assertRaises(ValueError):write_report([self.task],self.start,self.end,path)
        with self.assertRaises(ValueError):report_rows([self.task],date(2026,11,14),self.end)
        self.assertFalse(path.exists())

    def test_bug_report_uses_actual_basic_info_and_preserves_approved_form(self):
        from unified_v4.bug_report_live import LiveBugReport,LiveReportPreview
        from PyQt6.QtWidgets import QLabel
        dialog=LiveBugReport(None)
        self.assertEqual(dialog.desc_input.toPlainText(),'')
        self.assertTrue(all('ДЕМО' not in x.text() for x in dialog.findChildren(QLabel,'sysValue')))
        preview=LiveReportPreview('Описание без секретов',dialog)
        self.assertEqual(preview.report.toPlainText(),'Описание без секретов')
        preview.close();dialog.close();preview.deleteLater();dialog.deleteLater();_APP.processEvents()


if __name__=='__main__':unittest.main()
