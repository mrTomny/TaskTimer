"""Real PyQt6 integration on synthetic TEST data; no model/cloud/network calls."""
from __future__ import annotations
import argparse
from datetime import datetime,timedelta
import json
import logging
import os
from pathlib import Path
import sys
import tempfile
from unittest.mock import patch

ROOT=Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:sys.path.insert(0,str(ROOT))


def main():
    os.environ['TASKTIMER_DISABLE_AUTO_UPDATE']='1'  # No live release checks in synthetic GUI runs.
    parser=argparse.ArgumentParser();parser.add_argument('--quick',action='store_true');parser.add_argument('--work-profile',action='store_true')
    parser.add_argument('--output',type=Path,default=ROOT/'reports/gui')
    args=parser.parse_args()
    if sys.platform!='win32':os.environ.setdefault('QT_QPA_PLATFORM','offscreen')
    args.output=args.output.resolve()
    if not args.quick:args.output.mkdir(parents=True,exist_ok=True)
    from PyQt6.QtCore import QTimer
    from PyQt6.QtWidgets import QApplication,QSystemTrayIcon
    app=QApplication.instance() or QApplication(['TaskTimer GUI checks'])
    native_tray=sys.platform=='win32' and app.platformName()=='windows'
    result={'backend':app.platformName(),'platform':sys.platform,'steps':[],
            'native_windows_tray':native_tray,'network':'blocked','screenshots':[]}
    failed=[]
    application_errors=[]
    class ErrorCapture(logging.Handler):
        def emit(self,record):
            if record.name=='TaskTimer':application_errors.append(record.getMessage())
    error_capture=ErrorCapture(level=logging.ERROR)
    logging.getLogger().addHandler(error_capture)
    with tempfile.TemporaryDirectory(prefix='TaskTimer4 GUI Проверка ') as folder:
        os.environ['APPDATA']=folder
        sys.argv=['run_tasktimer_v4.py']+([] if args.work_profile else ['--test'])
        profile=Path(folder)/('TaskTimer' if args.work_profile else 'TaskTimer_TestSandbox');profile.mkdir()
        database_name='tasks.db' if args.work_profile else 'tasks_test.db'
        settings_name='settings.json' if args.work_profile else 'settings_test.json'
        other=Path(folder)/('TaskTimer_TestSandbox' if args.work_profile else 'TaskTimer');other.mkdir();(other/'sentinel.bin').write_bytes(b'UNCHANGED')
        from tabs.database import DatabaseManager
        from tabs.models import Task
        db=DatabaseManager(profile/database_name,test_profile=None if args.work_profile else profile)
        due=datetime.now()+timedelta(hours=1)
        task=Task(client='Учебная база' if args.work_profile else 'TEST · учебная база',task='Проверить обновление 1С',deadline=due,
                  notes='<p>Синтетическая запись для проверки сохранения.</p>',
                  subtasks=[{'text':'Сделать копию','completed':True},{'text':'Проверить запуск','completed':False}])
        db.upsert_task(task)
        db.upsert_task(Task(client='Учебный клиент' if args.work_profile else 'TEST',task='Проверить PostgreSQL',deadline=due+timedelta(hours=1)))
        db.add_note('Личные записи' if args.work_profile else 'Тестовый блокнот','Синтетическая личная заметка')
        (profile/settings_name).write_text(json.dumps({'show_exit_warning':False,'tz_offset':3,'v4_mini_player_kind':'crystal','beta_channel':None}))

        def capture(widget,name):
            if not args.quick:
                path=args.output/name
                if not widget.grab().save(str(path),'PNG'):raise AssertionError('Screenshot save failed')
                result['screenshots'].append(name)

        def exercise():
            win=getattr(app,'_v4_main_window',None)
            try:
                assert win is not None,'Main V4 window missing'
                assert win.is_test_mode is (not args.work_profile)
                assert Path(win.db_file)==profile/database_name
                assert Path(win.settings_file)==profile/settings_name
                if args.work_profile:assert (profile/'v4-first-work-backup.json').is_file()
                assert win.current_version=='4.0 DEV','DEV host version metadata differs'
                from PyQt6.QtGui import QIcon
                expected_icon=QIcon(str(ROOT/'unified_v4/assets/TaskTimer4.ico'))
                expected=expected_icon.pixmap(32,32).toImage()
                assert win.windowIcon().pixmap(32,32).toImage()==expected
                assert app.windowIcon().pixmap(32,32).toImage()==expected
                assert win.tray_icon.icon().pixmap(32,32).toImage()==expected
                result['steps'].append('Application/window/tray use the new copper-violet icon PASS')
                assert len(win.workspaces)==1 and win.workspaces[0] is not None,'Exactly one V4 workspace must exist'
                workspace=win.main_stack.currentWidget()
                for route in ('home','notes','analytics','calendar','archive','athena','settings'):
                    workspace.open_route(route);app.processEvents()
                    assert workspace.stack.currentWidget() is workspace.screens[route]
                    if args.work_profile:
                        from tools.ui_profile_checks import assert_work_captions
                        assert_work_captions(workspace.screens[route])
                    if route=='athena':capture(win,'athena_main.png')
                    result['steps'].append(route+' route PASS')
                workspace.open_route('home');app.processEvents()
                home=workspace.screens['home']
                home.notes.text.setPlainText('Сохранение → отмена → повтор')
                assert home.flush_notes() is True
                key=home._task_id
                assert 'отмена' in win.task_repo.get_by_id(key).notes
                assert workspace._replay_change(False)
                assert 'отмена' not in win.task_repo.get_by_id(key).notes
                assert workspace._replay_change(True)
                assert 'отмена' in win.task_repo.get_by_id(key).notes
                result['steps'].append('Real editor save/Undo/Redo PASS')
                notes=workspace.screens['notes'];workspace.open_route('notes');app.processEvents()
                note_key=notes.active_key;note_count=len(win.controller.get_notes())
                notes.text_edit.setPlainText('Сохранить и закрыть вкладку без удаления')
                notes._on_tab_close(notes._tab_index(note_key));app.processEvents()
                assert notes.tabs.count()==0 and notes.active_key is None
                assert len(win.controller.get_notes())==note_count
                notes.notes_list.setCurrentRow(0);app.processEvents()
                assert notes.active_key==note_key
                assert notes.text_edit.toPlainText()=='Сохранить и закрыть вкладку без удаления'
                capture(win,'personal_notes_'+('work' if args.work_profile else 'test')+'.png')
                if args.work_profile:
                    assert_work_captions(notes)
                    from tools.ui_profile_checks import exercise_work_dialogs
                    exercise_work_dialogs(win,workspace,app)
                    result['steps'].append('WORK captions: all settings categories, calendar modes, analytics periods and nine dialogs contain no TEST/DEMO PASS')
                result['steps'].append('Notes cross closes tab, persists content, list reopens note PASS')
                workspace.open_route('home');app.processEvents()
                assert win.controller.handle_start_work(win.task_repo.get_by_id(key))
                assert win.controller.active_task_id==key
                for width,height in ((1100,720),(1672,941)):
                    win.resize(width,height);app.processEvents();capture(win,f'ui_{width}x{height}.png')
                # Linux offscreen lacks a system tray. Exercise real Qt window
                # lifecycle with only the platform capability probe simulated.
                context=patch.object(QSystemTrayIcon,'isSystemTrayAvailable',return_value=True) if not native_tray else patch.dict(os.environ,{})
                with context:
                    crystal=workspace.launch_mini_player()
                    if crystal is None:
                        result['steps'].append('Mini/tray SKIP: no native tray')
                    else:
                        app.processEvents();assert not win.isVisible();assert crystal.isVisible()
                        capture(crystal,'crystal_compact.png')
                        crystal._transport_buttons['compact'].click();app.processEvents()
                        assert win.task_repo.get_by_id(key).status=='Пауза'
                        crystal._transport_buttons['compact'].click();app.processEvents()
                        assert win.task_repo.get_by_id(key).status=='В работе'
                        result['steps'].append('Real Crystal transport pause/resume PASS')
                        crystal._toggle_view();app.processEvents();capture(crystal,'crystal_expanded.png')
                        crystal.close();app.processEvents();assert win.isVisible()
                        result['steps'].append('Crystal → hidden host → close → returned host PASS')
                athena=workspace.open_athena_mini()
                from mini_players_v4.athena_reference import ART_SIZES,SCALES,scaled_size
                for mode in ('orb','capsule','overview','dialog'):
                    athena.set_mode(mode);app.processEvents();capture(athena,'athena_'+mode+'.png')
                    if args.work_profile:assert_work_captions(athena)
                    saved_scale=athena._scale
                    for scale in SCALES:
                        athena.set_scale(scale)
                        assert (athena.width(),athena.height())==scaled_size(ART_SIZES[mode],scale)
                    athena.set_scale(saved_scale)
                result['steps'].append('Cold Athena: all four modes retain original dimensions at all four scales PASS')
                shared=win._v4_athena_shared_conversation
                history_before=len(shared.store.read())
                assert shared.submit('Покажи задачи на сегодня')
                assert len(shared.store.read())==history_before+2
                assert not shared.busy
                athena.refresh_shared_history()
                result['steps'].append('Athena four modes + shared deterministic today summary PASS')
                from unified_v4.settings_live_access import save_test_setting
                from tabs.time_service import now
                from tabs.utils import NotificationService
                save_test_setting(win,'athena_reminder_quiet_enabled',False)
                reminder_task=Task(client='Синтетический клиент',task='Напомнить без запроса пользователя',
                                   deadline=now(win.tz_offset)+timedelta(minutes=3))
                win.controller.db_manager.upsert_task(reminder_task)
                reminder=win._v4_reminders
                before=win.controller.db_manager.task_row(reminder_task.id)
                mini_size=athena.size()
                with patch.object(NotificationService,'play_sound'):
                    reminder._next_scan=0;reminder.tick();app.processEvents()
                assert reminder.popup is not None and reminder.popup.isVisible()
                assert any('Напомнить без запроса' in m['text'] for m in shared.store.read())
                assert athena.size()==mini_size,'Reminder enlarged Athena mini'
                capture(reminder.popup,'athena_reminder.png')
                save_test_setting(win,'v4_mini_player_kind','athena')
                reminder_ids=reminder.popup.ids
                reminder.act(reminder_ids,'snooze');assert reminder.popup is None
                assert win.controller.db_manager.task_row(reminder_task.id)==before
                assert shared.submit('Напоминания Хроны')
                assert not shared.busy
                result['steps'].append('Proactive Athena reminder → shared chat/mini → snooze, unchanged task/mini size PASS')
                athena.close();app.processEvents()
                win.force_quit=True;win.close();app.processEvents()
                win.controller.shutdown()
                assert not win.controller.clock_timer.isActive()
                from unified_v4.stability_preflight import ensure_profile_ready
                from unified_v4.profile_mode import selected
                ensure_profile_ready(selected())
                saved=json.loads((profile/settings_name).read_text('utf-8'))
                assert type(saved['beta_channel']) is bool
                result['steps'].append('Saved settings pass restart safety gate PASS')
            except BaseException as exc:
                import traceback
                failed.append(type(exc).__name__+': '+str(exc));traceback.print_exc()
            finally:
                if win is not None:
                    win.force_quit=True;win.show_exit_warning=False;win.controller.shutdown()
                    for key in ('_crystal_v4_live','_athena_v4_mini_live'):
                        mini=getattr(win,key,None)
                        if mini is not None:mini._mini_switch_in_progress=True;mini.close()
                    win.close()
                app.quit()
        QTimer.singleShot(350,exercise)
        from unified_v4.launcher import main as launch
        original_cwd=Path.cwd()
        os.chdir(folder)
        try:
            with patch('socket.socket.connect',side_effect=AssertionError('Network is forbidden in GUI smoke')):
                code=launch()
        finally:
            os.chdir(original_cwd)
        logging.getLogger().removeHandler(error_capture)
        logging.shutdown()
        if list(other.iterdir())!=[other/'sentinel.bin'] or (other/'sentinel.bin').read_bytes()!=b'UNCHANGED':failed.append('Other profile was modified')
        result['profile_mode']='WORK' if args.work_profile else 'TEST'
        failed.extend('Application log ERROR: '+text for text in application_errors)
        result['returncode']=code;result['errors']=failed
        result['status']='PASS' if code==0 and not failed else 'FAIL'
        if not args.quick:(args.output/'gui_results.json').write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf-8')
        print(json.dumps(result,ensure_ascii=False,indent=2))
    return int(bool(failed) or code!=0)


if __name__=='__main__':raise SystemExit(main())
