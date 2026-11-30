"""Native checks for application captions; synthetic data only, never a rewrite."""
import re
from PyQt6.QtWidgets import QWidget,QLabel,QPushButton,QLineEdit,QComboBox,QTabBar

TEST_CAPTION=re.compile(r'\bTEST\b|\bDEMO\b|VISUAL FIRST|ДЕМО|тестов|демонстрац',re.I)


def assert_work_captions(root):
    failures=[]
    if TEST_CAPTION.search(root.windowTitle()):failures.append(('windowTitle',root.windowTitle()))
    for item in (root,*root.findChildren(QWidget)):
        if not item.isVisible():continue
        values=[('toolTip',item.toolTip())]
        if isinstance(item,(QLabel,QPushButton)):values.append(('text',item.text()))
        if isinstance(item,QLineEdit):values.append(('placeholder',item.placeholderText()))
        if isinstance(item,QComboBox):values.extend(('choice',item.itemText(i)) for i in range(item.count()))
        if isinstance(item,QTabBar):values.extend(('tabToolTip',item.tabToolTip(i)) for i in range(item.count()))
        for kind,value in values:
            if TEST_CAPTION.search(value):failures.append((type(item).__name__+'.'+kind,value))
    assert not failures,'Working UI contains preview/test captions: '+repr(failures)


def exercise_work_dialogs(win,workspace,app):
    settings=workspace.screens['settings']
    workspace.open_route('settings')
    for category in ('tasks','notifications','data','integrations','about'):
        settings._select_category(category);app.processEvents();assert_work_captions(settings)
    workspace.open_route('calendar')
    calendar=workspace.screens['calendar']
    for button in calendar.mode_buttons.values():
        button.click();app.processEvents();assert_work_captions(calendar)
    workspace.open_route('analytics')
    analytics=workspace.screens['analytics']
    for button in analytics.period_buttons.values():
        button.click();app.processEvents();assert_work_captions(analytics)
    workspace.open_route('notes');app.processEvents()
    from unified_v4.templates_ui import V4TemplateManagerDialog,V4TemplateEditor,V4TemplateDelete
    from unified_v4.export_live import LiveExportRange
    from unified_v4.bug_report_live import LiveBugReport,LiveReportPreview
    from unified_v4.deadline_toast_integration import V4DeadlineToastDialog
    from visual_task_confirm_v4.live_integration import LiveTaskConfirmationV4
    from visual_task_confirm_v4.demo_model import MODE_SUCCESS,MODE_COMPLETE
    task=win.task_repo.get_all()[0]
    dialogs=[V4TemplateManagerDialog(win.controller.get_templates,win),V4TemplateEditor(parent=win),
             V4TemplateDelete('Рабочий шаблон',win),LiveExportRange(win),LiveBugReport(win),
             LiveReportPreview('Описание реальной проблемы',win),V4DeadlineToastDialog(task,win),
             LiveTaskConfirmationV4(task,MODE_SUCCESS,win),LiveTaskConfirmationV4(task,MODE_COMPLETE,win)]
    try:
        for dialog in dialogs:
            dialog.show();app.processEvents();assert_work_captions(dialog)
            dialog.reject();app.processEvents()
        win.open_calculator();app.processEvents()
        calculator=win.calc_window
        assert not calculator._history and not calculator.expression.text()
        assert_work_captions(calculator)
        calculator.expression.setText('2+2');calculator.evaluate()
        assert calculator._history and calculator.answer.text()=='4'
        calculator.reject();app.processEvents()
        win.open_calculator();app.processEvents()
        assert win.calc_window is calculator and calculator.answer.text()=='4'
        assert len(calculator._history)==1
        calculator.reject();app.processEvents()
    finally:
        for dialog in dialogs:dialog.reject();dialog.deleteLater()
