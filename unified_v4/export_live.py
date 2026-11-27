"""Real TEST report export behind the approved date-range dialog."""
from __future__ import annotations
import csv
from datetime import date,datetime
from html import escape
import os
from pathlib import Path
import tempfile
from PyQt6.QtCore import Qt,QThread,pyqtSignal
from PyQt6.QtWidgets import QDialog,QLabel,QFileDialog,QMessageBox
from visual_export_period_v4.window import ExportPeriodVisualPreview
from .settings_live_access import check_test_settings_access
from .profile_mode import ui_text,working

HEADERS=('Статус','Клиент','Задача','Дедлайн','История изменений')


def report_rows(tasks,start,end):
    if not isinstance(start,date) or not isinstance(end,date) or start>end:
        raise ValueError('Некорректный период выгрузки')
    unique={t.id:t for t in tasks if not getattr(t,'deleted',False)}
    rows=[]
    # A date-range report cannot place an undated legacy row in a period.
    dated=(t for t in unique.values() if isinstance(t.deadline,datetime))
    for task in sorted(dated,key=lambda t:t.deadline):
        if not start<=task.deadline.date()<=end:continue
        history=' | '.join(f'[{h.timestamp:%d.%m.%Y %H:%M:%S}] {h.action}' for h in task.history)
        rows.append((task.status,task.client,task.task,f'{task.deadline:%d.%m.%Y %H:%M}',history))
    return rows


def spreadsheet_text(value):
    value=str(value)
    # CSV and XLSX must not turn a task/client name into an executable formula.
    return "'"+value if value.lstrip().startswith(('=','+','-','@')) or value.startswith(('\t','\r','\n')) else value


def write_report(tasks,start,end,target):
    target=Path(target)
    kind=target.suffix.lower()
    if kind not in ('.csv','.xlsx','.pdf'):raise ValueError('Выбери CSV, XLSX или PDF')
    rows=report_rows(tasks,start,end)
    fd,tmp=tempfile.mkstemp(prefix='.tt4-report-',suffix=kind,dir=target.parent);os.close(fd)
    try:
        if kind=='.csv':
            with open(tmp,'w',encoding='utf-8-sig',newline='') as stream:
                writer=csv.writer(stream,delimiter=';');writer.writerow(HEADERS)
                writer.writerows([[spreadsheet_text(v) for v in row] for row in rows])
        elif kind=='.xlsx':
            import openpyxl
            workbook=openpyxl.Workbook();sheet=workbook.active;sheet.title='Контракты'
            sheet.append(HEADERS)
            for row in rows:sheet.append([spreadsheet_text(v) for v in row])
            sheet.freeze_panes='A2';sheet.auto_filter.ref=sheet.dimensions
            for name,width in [('A',18),('B',24),('C',44),('D',22),('E',75)]:sheet.column_dimensions[name].width=width
            workbook.save(tmp);workbook.close()
        else:
            from PyQt6.QtGui import QPdfWriter,QPageSize,QTextDocument
            writer=QPdfWriter(tmp);writer.setPageSize(QPageSize(QPageSize.PageSizeId.A4));writer.setResolution(150)
            document=QTextDocument()
            body='<h1>'+('Отчёт по задачам · TaskTimer 4.0' if working() else 'Отчёт по задачам · TaskTimer 4.0 TEST')+'</h1><p>'+f'{start:%d.%m.%Y} — {end:%d.%m.%Y}'+'</p>'
            body+='<table border="1" cellspacing="0" cellpadding="4"><tr>'+''.join('<th>'+escape(x)+'</th>' for x in HEADERS)+'</tr>'
            for row in rows:body+='<tr>'+''.join('<td>'+escape(str(v)).replace('\n','<br/>')+'</td>' for v in row)+'</tr>'
            document.setHtml(body+'</table>');document.print(writer)
            del document,writer  # Close native file handles before os.replace on Windows.
        with open(tmp,'rb+') as stream:os.fsync(stream.fileno())
        os.replace(tmp,target)
    finally:
        if os.path.exists(tmp):os.unlink(tmp)
    return len(rows)


class LiveExportRange(ExportPeriodVisualPreview):
    def __init__(self,parent):
        super().__init__()
        self.setParent(parent,Qt.WindowType.Dialog|Qt.WindowType.FramelessWindowHint)
        self.export_button.setText('Выгрузить')
        self.export_button.clicked.disconnect()
        self.export_button.clicked.connect(lambda:self.accept() if self.selected_range().valid else None)
        for label in self.findChildren(QLabel):
            if label.objectName()=='exportDemo':label.setText(ui_text('TEST MODE'))
            elif label.objectName()=='exportMeta':label.setText('Выбери период для отчёта CSV / Excel / PDF')
            elif label.objectName()=='exportFoot':label.setText('● Рабочие данные' if working() else '● TEST · существующие данные')
        from visual_export_period_v4.window import TitleBar
        self.findChild(TitleBar).close_button.setToolTip('Закрыть выбор периода')


class _ExportWorker(QThread):
    outcome=pyqtSignal(bool,str)
    def __init__(self,host,period,target):
        super().__init__(host);self.host,self.period,self.target=host,period,target
    def run(self):
        try:
            check_test_settings_access(self.host)
            rows=self.host.task_repo.get_all_with_deleted()
            count=write_report(rows,self.period.start,self.period.end,self.target)
            self.outcome.emit(True,f'Отчёт сохранён. Задач: {count}')
        except Exception as exc:self.outcome.emit(False,'Выгрузка не выполнена: '+str(exc))


def export_test_report(host,parent):
    check_test_settings_access(host)
    if any(w.isRunning() for w in getattr(host,'_v4_export_workers',[])):
        QMessageBox.information(parent,'Выгрузка','Дождись текущей выгрузки.');return
    dialog=LiveExportRange(parent)
    if dialog.exec()!=QDialog.DialogCode.Accepted:return
    period=dialog.selected_range()
    target,selected=QFileDialog.getSaveFileName(parent,'Сохранить отчёт' if working() else 'Сохранить TEST-отчёт','TaskTimer_Report.csv' if working() else 'TaskTimer_TEST_Report.csv',
        'CSV (*.csv);;Excel (*.xlsx);;PDF (*.pdf)')
    if not target:return
    suffix='.xlsx' if selected.startswith('Excel') else '.pdf' if selected.startswith('PDF') else '.csv'
    path=Path(target)
    if not path.suffix:path=path.with_suffix(suffix)
    if path.suffix.lower()!=suffix:
        QMessageBox.warning(parent,'Выгрузка','Расширение файла не соответствует выбранному формату.');return
    worker=_ExportWorker(host,period,str(path))
    workers=getattr(host,'_v4_export_workers',[]);workers.append(worker);host._v4_export_workers=workers
    def result(ok,text):
        (QMessageBox.information if ok else QMessageBox.warning)(parent,'Отчёт' if working() else 'Отчёт TEST',text)
    worker.outcome.connect(result)
    def release():
        if worker in workers:workers.remove(worker)
        worker.deleteLater()
    worker.finished.connect(release);worker.start()
