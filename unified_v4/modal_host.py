"""Host-only TEST-mode overrides for three approved V4 dialog surfaces.

This mixin is applied only by unified_v4.launcher to V4Host. Full exit
continues into the original V4Host.closeEvent (including cloud backup);
all task commands use the existing application event bus/services.
"""
from __future__ import annotations

from PyQt6.QtWidgets import QSystemTrayIcon
from tabs.events import events
from tabs.utils import NotificationService
from .deadline_toast_integration import V4DeadlineToastDialog
from .exit_choice_integration import V4ExitChoiceDialog


class UnifiedModalHostMixin:
    def closeEvent(self, event):
        workers = getattr(self,'_v4_backup_workers',[]) + getattr(self,'_v4_cloud_workers',[]) + getattr(self,'_v4_export_workers',[])
        if any(worker.isRunning() for worker in workers):
            event.ignore()
            from .system_messages_integration import show_v4_warning
            show_v4_warning(self,'Операция ещё выполняется','Дождись завершения резервирования или облачной операции перед выходом.')
            return
        # Explicit Exit from tray/Ctrl+Q and completed cloud backup are handled
        # exclusively by V4Host. Do not display a modal twice.
        if getattr(self,'force_quit',False) or getattr(self,'_cloud_exit_backup_completed',False):
            from .work_cloud import begin_exit_backup
            if begin_exit_backup(self,event):return
            return super().closeEvent(event)

        tray_ok = (QSystemTrayIcon.isSystemTrayAvailable()
                   and getattr(self,'tray_icon',None) is not None)
        unfinished = False
        if getattr(self,'show_exit_warning',True):
            unfinished = any(getattr(task,'status','') != 'Завершено'
                             for task in self.task_repo.get_all())
        dialog=V4ExitChoiceDialog(self,tray_available=tray_ok,unfinished=unfinished)
        dialog.exec()
        if dialog.choice == 'tray' and tray_ok:
            self.save_settings()
            self.hide()
            self.tray_icon.showMessage(
                'TaskTimer','Программа продолжает работать в фоне.',
                QSystemTrayIcon.MessageIcon.Information,2000,
            )
            event.ignore()
            return
        if dialog.choice != 'quit':
            event.ignore()
            return
        # Only a deliberate quit goes through the original exit/backup logic.
        self.force_quit=True
        from .work_cloud import begin_exit_backup
        if begin_exit_backup(self,event):return
        return super().closeEvent(event)

    def reschedule_task(self, task_obj=None):
        """Use the V4 dialog while keeping TaskTimer's save event unchanged."""
        from datetime import datetime
        from PyQt6.QtWidgets import QDialog
        from .secondary_ui import V4RescheduleDialog
        NotificationService.stop_sound()
        task_obj = task_obj or self.get_current_task()
        if task_obj is None:
            return
        from tabs.time_service import now
        from tabs.time_service import normalize_datetime
        deadline = normalize_datetime(task_obj.deadline or getattr(task_obj, 'agreed_deadline', None),self.tz_offset)
        if not isinstance(deadline, datetime):
            deadline = now(self.tz_offset)
        date = deadline.strftime('%d.%m.%Y')
        time = deadline.strftime('%H:%M')
        dialog = V4RescheduleDialog(self, date, time, self.tz_offset)
        if dialog.exec() == QDialog.DialogCode.Accepted:
            value = dialog.get_new_datetime()
            new_dt = datetime.strptime(
                f"{value['date']} {value['time']}", '%d.%m.%Y %H:%M'
            )
            events.action_save_reschedule.emit(getattr(task_obj, 'id', None), new_dt)

    def show_timer_expired_toast(self, task):
        """Keep the original deadline notification and action semantics."""
        dialog=V4DeadlineToastDialog(task,self)
        result=dialog.exec()
        # Always stop the repeating notification sound before acting; existing
        # rescheduling and snooze handlers also stop it independently.
        NotificationService.stop_sound()
        if result == 0:
            return
        if result == 1:
            self.restore_window()
            events.action_start_work.emit(task)
        elif result == 3:
            self.restore_window()
            events.action_reschedule_task.emit(task)
        elif result == 4:
            self.snooze_one_hour(task)
        elif result == 5:
            # Explicit user action only, never auto-complete on timeout.
            events.action_complete_task.emit(task)
        elif result == 6:
            # Athena V4 is still VISUAL DEMO. Carry the request as a draft;
            # never claim a model has answered it or make a real model call.
            self.restore_window()
            workspace=self.main_stack.currentWidget()
            if hasattr(workspace,'_open_athena_draft'):
                name=str(getattr(task,'task','') or 'задача')
                workspace._open_athena_draft(
                    f'Срок задачи «{name}» наступил. Покажи возможные следующие шаги.'
                )
