"""Approved Settings V4, backed by the existing TEST settings profile.

The standalone visual preview is unchanged. Editable fields and background actions share the verified TEST services.
"""
from __future__ import annotations

from PyQt6.QtWidgets import QFrame, QHBoxLayout, QVBoxLayout, QPushButton, QLabel, QComboBox, QFileDialog, QWidget, QSizePolicy, QLayout
from PyQt6.QtCore import QTimer

from visual_settings_v4.demo_model import Setting, SECTIONS
from visual_settings_v4.widgets import label as _label, SettingRow
from .profile_mode import ui_text,working

def label(text,*args,**kwargs):return _label(ui_text(text),*args,**kwargs)
from .bug_report_integration import V4BugReportSettings
from .backup_live_integration import BackupActionsV4
from .settings_live_access import (
    check_test_settings_access, read_test_settings, save_test_setting,
    SettingsAccessError,
)


# Existing TaskTimer 3.1.1 values, not invented V4-only options.
SOUND_OPTIONS = (
    ('Системный', 'system'),
    ('Голос Хроны', 'athena_voice'),
    ('Гонг', 'preset_gong'),
    ('Мягкий звонок', 'preset_bell'),
    ('Ретро-сигнал', 'preset_retro'),
    ('Свой аудиофайл', 'custom'),
)
TIMEZONE_OPTIONS = tuple((f'UTC{offset:+03d}:00', offset) for offset in range(-12, 13))
MINI_V4_OPTIONS = (('Кристалл', 'crystal'), ('Хрона', 'athena'))
MODEL_OPTIONS = (
    ('Lite — Qwen3 0.6B', 'lite'),
    ('Full — Qwen3 1.7B', 'full'),
)

class LiveChoiceRow(QFrame):
    """Compact accessible Qt combo for real TEST settings only."""
    def __init__(self, spec, current, options, callback):
        super().__init__()
        self.setObjectName('settingRow')
        self.setMinimumHeight(65)
        lay = QHBoxLayout(self)
        lay.setContentsMargins(12, 9, 12, 9)
        lay.setSpacing(10)
        description = QVBoxLayout()
        description.setSpacing(3)
        description.addWidget(label(spec.title, 'settingName'))
        description.addWidget(label(spec.description, 'tiny', True))
        lay.addLayout(description, 1)
        combo = QComboBox()
        combo.setObjectName('liveSettingCombo')
        combo.setAccessibleName(spec.title)
        combo.setMinimumWidth(170)
        combo.setMaximumWidth(230)
        combo.setFixedHeight(30)
        combo.setStyleSheet('''
          QComboBox#liveSettingCombo {
             background:#282731;color:#F0E7EC;border:1px solid #695050;
             border-radius:7px;padding:3px 8px;
          }
          QComboBox#liveSettingCombo:hover { border-color:#C98B62; }
          QComboBox#liveSettingCombo QAbstractItemView {
             background:#22232D;color:#EFE9EC;selection-background-color:#74503D;
          }
        ''')
        for title, value in options:
            combo.addItem(title, value)
        idx = combo.findData(current)
        combo.setCurrentIndex(idx if idx >= 0 else 0)
        combo.currentIndexChanged.connect(lambda idx: callback(spec.key, combo.itemData(idx)))
        lay.addWidget(combo)
        self.selector = combo

class LiveSoundPathRow(QFrame):
    """Show the currently selected TEST audio file; browsing never plays it."""
    def __init__(self, path, callback):
        super().__init__()
        self.setObjectName('settingRow')
        lay = QHBoxLayout(self)
        lay.setContentsMargins(12, 9, 12, 9)
        desc = QVBoxLayout()
        desc.addWidget(label('Файл сигнала', 'settingName'))
        desc.addWidget(label('Только WAV или MP3; файл должен существовать', 'tiny', True))
        lay.addLayout(desc, 1)
        button = QPushButton('Выбрать файл…')
        button.setObjectName('quiet')
        button.setFixedHeight(30)
        button.setToolTip(path or 'Аудиофайл пока не выбран')
        button.clicked.connect(callback)
        lay.addWidget(button)





class LiveFolderRow(QFrame):
    """Explicit folder choice; the working profile remains protected."""
    def __init__(self, current, callback, default):
        super().__init__()
        self.setObjectName('settingRow')
        self.setMinimumHeight(65)
        line = QHBoxLayout(self)
        line.setContentsMargins(12, 9, 12, 9)
        line.setSpacing(10)
        column = QVBoxLayout()
        column.setSpacing(3)
        column.addWidget(label('Папка скриншотов', 'settingName'))
        path = current or default
        item = label(path, 'tiny', True)
        item.setToolTip(path)
        column.addWidget(item)
        line.addLayout(column, 1)
        btn = QPushButton('Папка…')
        btn.setObjectName('quiet')
        btn.setFixedHeight(30)
        btn.clicked.connect(callback)
        line.addWidget(btn)

def _s(key, title, description, kind, initial, choices=(), limits=(0, 100), unit=''):
    return Setting(key, ui_text(title), ui_text(description), kind, initial,
                   choices=choices, limits=limits, unit=unit)


def project_setting_rows(values):
    """Only adjustable parameters and a compact product identity."""
    return {
        'tasks': (
            _s('v4_mini_player_kind', 'Мини-плеер', 'Выбор мини-плеера для кнопки запуска', 'select', values.get('v4_mini_player_kind','crystal')),
            _s('show_exit_warning','Предупреждать при выходе','Показывать предупреждение о незавершённых задачах','switch',bool(values.get('show_exit_warning',True))),
            _s('tz_offset','Часовой пояс','Используется для сроков, календаря и таймеров','select',values.get('tz_offset',3)),
        ),
        'notifications': (
            _s('athena_reminders_enabled','Инициатива Хроны','Сама напоминает о приближающихся сроках и просрочке; работает без модели, пока приложение открыто или в трее','switch',bool(values.get('athena_reminders_enabled',True))),
            _s('athena_reminder_lead_minutes','Напоминать заранее','По одной задаче — один сигнал заранее и один по просрочке; повтор только после откладывания','select',values.get('athena_reminder_lead_minutes',5)),
            _s('athena_reminder_quiet_enabled','Тихие часы','Напоминания откладываются до окончания тихих часов; время берётся из настроек приложения','switch',bool(values.get('athena_reminder_quiet_enabled',True))),
            _s('athena_reminder_quiet_start','Начало тихих часов','Если начало и конец совпадают, тихие часы действуют весь день','select',values.get('athena_reminder_quiet_start',22)),
            _s('athena_reminder_quiet_end','Конец тихих часов','Пропущенные напоминания проверяются при следующем запуске','select',values.get('athena_reminder_quiet_end',8)),
            _s('volume_level','Громкость','Громкость следующих уведомлений','slider',values.get('volume_level',100),limits=(0,100),unit='%'),
            _s('sound_type','Звук уведомления','Системный, встроенный сигнал или свой аудиофайл','select',values.get('sound_type','system')),
        ),
        'data': (
            _s('v4_auto_backup','Автоматические копии','Полные проверяемые копии TEST-профиля в фоне','switch',bool(values.get('v4_auto_backup',True))),
            _s('backup_interval_hours','Периодичность','Во время работы и при запуске, когда заданный интервал прошёл','select',values.get('backup_interval_hours',24)),
            _s('backup_retention_count','Хранить автоматических копий','Ручные и страховочные копии не удаляются','slider',values.get('backup_retention_count',14),limits=(3,60)),
        ),
        'integrations': (_s('athena_local_profile','Модель Хроны','Выбор размера локальной модели','select',values.get('athena_local_profile','full')),),
        'about': (
            _s('version_info','Версия','TaskTimer · TOMNY LABS','info','4.0'),
            _s('beta_channel','Бета-выпуски','Учитывать предварительные выпуски при ручной проверке обновлений','switch',bool(values.get('beta_channel',False))),
        ),
    }

ACTION_SEARCH = {
    'tasks':'задачи таймер часовой пояс предупреждение мини-плеер кристалл хрона',
    'notifications':'звук громкость тест сигнал файл инициатива хрона напоминания заранее тихие часы просрочка',
    'data':'данные резервирование копии восстановить резервная копия backup экспорт отчёт csv excel pdf папка скриншоты облако подключение аккаунт yandex supabase код восстановление',
    'integrations':'хрона локальная модель скачать проверить файл помощник',
    'about':'о приложении версия обновления бета поддержать проект ошибка отчёт github',
}


class SettingsLiveV4(V4BugReportSettings):
    """Embedded TEST-only settings; no fake functional controls."""

    def __init__(self, main_win):
        self._test_host = main_win
        check_test_settings_access(main_win)
        try:
            self._live_values = read_test_settings(main_win)
            self._live_status = ui_text('Настройки тестового профиля загружены')
        except SettingsAccessError as exc:
            # An invalid JSON file must NOT prevent the V4 window launching.
            # Saving remains blocked by the access layer until it is repaired.
            self._live_values = {}
            self._live_status = ui_text('Ошибка чтения TEST-настроек: ') + str(exc)
        super().__init__('compact')
        self.setWindowTitle(ui_text('TaskTimer 4.0 — Настройки · TEST MODE'))
        self.search.setAccessibleName('Поиск настроек')
        for key,button in self._category_buttons.items():
            button.setToolTip(ACTION_SEARCH[key])
        self._category_buttons['integrations'].setText('Хрона')
        self._replace_demo_labels()
        self._refresh_rows()

    def _make_category_sidebar(self):
        panel=super()._make_category_sidebar()
        # Mini-player choice belongs to the task workflow, so no empty category remains.
        previous=self._category_buttons.pop('appearance')
        panel.layout().removeWidget(previous)
        previous.hide();previous.setParent(None);previous.deleteLater()
        self.category='tasks'
        return panel

    def _replace_demo_labels(self):
        for item in self.findChildren(QLabel):
            txt = item.text()
            replacements = {
                '●  VISUAL FIRST': '●  TEST MODE',
                'Настройки не записываются в приложение.': 'Изменения записываются только в TEST-профиль.',
                'ТОЧНАЯ НАСТРОЙКА  /  VISUAL FIRST': 'ТОЧНАЯ НАСТРОЙКА  /  TEST MODE',
                'ЛОКАЛЬНЫЙ ДЕМО-РЕЖИМ': 'ТЕСТОВЫЙ ПРОФИЛЬ',
                'Настройки 4.0 · визуальный прототип · без записи в профиль': 'Настройки 4.0 · тестовый профиль · безопасное сохранение',
            }
            if txt == 'Интеграции подключим только после визуальной приёмки.':
                item.setText('Подключения и файлы проверяются перед операциями.')
            elif txt in replacements:
                item.setText(ui_text(replacements[txt]))
        for button in self.hero.findChildren(QPushButton):
            if 'Сбросить демо' in button.text():
                button.setText('↻  Обновить')
                button.setToolTip(ui_text('Повторно прочитать настройки тестового профиля; ничего не сбрасывать'))

    def reset_demo(self):
        """The old Reset Demo button becomes an explicit reload; never resets disk."""
        self.refresh_live_settings()

    def refresh_live_settings(self):
        try:
            self._live_values = read_test_settings(self._test_host)
            self._live_status = ui_text('Настройки тестового профиля загружены')
        except (SettingsAccessError, OSError) as exc:
            self._live_status = ui_text('Ошибка чтения TEST-настроек: ') + str(exc)
        self._refresh_rows()
        if self._live_status.startswith('Ошибка'):
            self.hero_subtitle.setText(ui_text(self._live_status))

    def _on_search(self, text):
        query = text.strip().casefold()
        projected = project_setting_rows(self._live_values)
        matches = [key for key,items in projected.items() if not query or query in
                   (ACTION_SEARCH[key]+' '+ ' '.join(s.title+' '+s.description for s in items)).casefold()]
        for key, button in self._category_buttons.items():button.setVisible(key in matches)
        if matches and self.category not in matches:self._select_category(matches[0])
        else:self._refresh_rows()
        if not matches:self.hero_subtitle.setText('Совпадений нет — уточни запрос')
        elif not query:self._update_demo_status()

    def _select_category(self,key):
        # The base preview opens appearance; the working page starts with tasks.
        if key=='appearance':key='tasks'
        super()._select_category(key)
        if key=='integrations':
            self.hero_title.setText('Хрона')
            self.hero_subtitle.setText('Локальная модель и состояние готовности помощника')
        elif key=='data':self.hero_subtitle.setText('Локальные и облачные копии, файлы и восстановление')

    def _make_preview_panel(self):
        # No fictional demo preview in the working settings page.
        panel=QFrame();panel.hide();return panel

    def _update_layout(self):
        super()._update_layout()
        if hasattr(self,'context'):self.context.hide()

    def _refresh_rows(self):
        self._clear_scroll()
        query=self.search.text().strip().casefold()
        projected=project_setting_rows(self._live_values)
        if query and not any(query in (ACTION_SEARCH[k]+' '+ ' '.join(s.title+' '+s.description for s in v)).casefold() for k,v in projected.items()):
            self.scroll_col.addWidget(label('Настройки не найдены', 'muted', True))
            self.scroll_col.addStretch(1)
            return
        items = project_setting_rows(self._live_values)[self.category]
        sheet = QFrame();sheet.setObjectName('sheet')
        col = QVBoxLayout(sheet);col.setContentsMargins(12,12,12,12);col.setSpacing(8)
        heading = QHBoxLayout();heading.setSpacing(8)
        texts = QVBoxLayout();texts.setSpacing(4)
        eyebrow = {
            'tasks':'РАБОЧИЙ ПРОЦЕСС',
            'notifications':'СИГНАЛЫ И НАПОМИНАНИЯ','data':'СОХРАННОСТЬ',
            'integrations':'ПОМОЩНИК','about':'TOMNY LABS',
        }[self.category]
        texts.addWidget(label(eyebrow, 'eyebrow'))
        names = {
            'tasks':'Задачи и таймер',
            'notifications':'Уведомления','data':'Данные и резервирование',
            'integrations':'Хрона','about':'О приложении',
        }
        texts.addWidget(label(names[self.category], 'heading'))
        heading.addLayout(texts);heading.addStretch(1)
        heading.addWidget(label('Параметры и действия', 'tiny'))
        col.addLayout(heading)
        for spec in items:
            options = {
                'athena_reminder_lead_minutes':tuple((f'За {m} мин',m) for m in (5,15,30,60)),
                'athena_reminder_quiet_start':tuple((f'{h:02d}:00',h) for h in range(24)),
                'athena_reminder_quiet_end':tuple((f'{h:02d}:00',h) for h in range(24)),
                'v4_mini_player_kind': MINI_V4_OPTIONS,
                'tz_offset': TIMEZONE_OPTIONS,
                'sound_type': SOUND_OPTIONS,
                'athena_local_profile': MODEL_OPTIONS,
                'backup_interval_hours':(('Каждый час',1),('Каждые 6 часов',6),('Каждый день',24),('Каждую неделю',168)),
            }.get(spec.key)
            if options is not None:
                col.addWidget(LiveChoiceRow(spec, spec.initial, options, self._set_value))
            else:
                col.addWidget(SettingRow(spec, spec.initial, self._set_value))
            if spec.key == 'sound_type':
                if spec.initial == 'custom':
                    col.addWidget(LiveSoundPathRow(
                        str(self._live_values.get('sound_path', '')),
                        self._choose_custom_sound,
                    ))
                play = QPushButton('▶  Тест звука')
                play.setObjectName('quiet')
                play.setMinimumHeight(30)
                play.clicked.connect(self._play_test_sound)
                col.addWidget(play)
                stop=QPushButton('Остановить сигнал');stop.setObjectName('quiet')
                stop.clicked.connect(self._stop_test_sound);col.addWidget(stop)
        sheet.setMinimumHeight(col.sizeHint().height())
        self.scroll_col.addWidget(sheet)
        self.scroll_col.addStretch(1)
        if self.category == 'data':
            from .automatic_backup import AutoBackupStatus
            self.scroll_col.insertWidget(max(0,self.scroll_col.count()-1),AutoBackupStatus.widget(self._test_host))
            self.scroll_col.insertWidget(max(0,self.scroll_col.count()-1),LiveFolderRow(str(self._live_values.get('screenshots_dir','')),self._choose_test_screenshots_folder,str(self._test_host.test_screenshots_dir)))
            self.scroll_col.insertWidget(max(0,self.scroll_col.count()-1),BackupActionsV4(self._test_host))
            from .cloud_backup_ui import CloudBackupActionsV4
            from .work_cloud_ui import WorkCloudActionsV4
            self.scroll_col.insertWidget(max(0,self.scroll_col.count()-1),(CloudBackupActionsV4(self._test_host) if self._test_host.is_test_mode else WorkCloudActionsV4(self._test_host)))
            self._add_export_period_entry()  # Existing export action.
        if self.category == 'integrations':
            from .model_setup_ui import ModelSetupV4
            self.scroll_col.insertWidget(max(0,self.scroll_col.count()-1),ModelSetupV4(self._test_host))
        if self.category == 'about':
            from .release_settings_ui import ReleaseSettingsV4
            self.scroll_col.insertWidget(max(0,self.scroll_col.count()-1),ReleaseSettingsV4(self._test_host))
            support=QPushButton('Поддержать проект');support.setObjectName('quiet')
            support.clicked.connect(self._support_project)
            self.scroll_col.insertWidget(max(0,self.scroll_col.count()-1),support)
            self._add_bug_report_entry()  # Approved non-sending visual dialog.
        # Scroll content must grow with wrapped descriptions and real action panels.
        self.scroll_col.setSizeConstraint(QLayout.SizeConstraint.SetMinimumSize)
        for index in range(self.scroll_col.count()):
            child=self.scroll_col.itemAt(index).widget()
            if child:child.setSizePolicy(QSizePolicy.Policy.Preferred,QSizePolicy.Policy.Minimum)
        self.scroll_col.invalidate()
        self._update_demo_status()

    def _support_project(self):
        from PyQt6.QtCore import QUrl
        from PyQt6.QtGui import QDesktopServices
        QDesktopServices.openUrl(QUrl('https://yoomoney.ru/fundraise/1J6VD9DG74P.260723'))

    def _add_bug_report_entry(self):
        entry = QFrame();entry.setObjectName('hint')
        row = QHBoxLayout(entry);row.setContentsMargins(12,10,12,10);row.setSpacing(10)
        description = QVBoxLayout();description.setSpacing(4)
        description.addWidget(label('СООБЩЕНИЕ ОБ ОШИБКЕ', 'eyebrow'))
        description.addWidget(label('Локальный отчёт с базовой технической информацией · ничего не отправляется', 'muted', True))
        row.addLayout(description, 1)
        button = QPushButton('Подготовить отчёт');button.setObjectName('primary')
        button.setMinimumHeight(34)
        button.clicked.connect(self.open_bug_report_visual)
        row.addWidget(button)
        self.scroll_col.insertWidget(max(0, self.scroll_col.count()-1), entry)

    def _add_export_period_entry(self):
        super()._add_export_period_entry()
        self.export_period_button.setText('Выгрузить отчёт…')
        self.export_period_button.setToolTip(ui_text('CSV / Excel / PDF из TEST-профиля'))
        for label in self.export_period_button.parentWidget().findChildren(QLabel):
            if 'визуальная демонстрация' in label.text():
                label.setText(ui_text('CSV / Excel / PDF · существующие TEST-задачи'))

    def open_export_period_visual(self):
        from .export_live import export_test_report
        export_test_report(self._test_host,self)

    def open_bug_report_visual(self):
        from .bug_report_live import LiveBugReport
        dialog=LiveBugReport(self)
        dialog.exec()
        dialog.deleteLater()

    def _choose_test_screenshots_folder(self):
        from pathlib import Path
        root = Path(self._test_host.test_screenshots_dir).resolve()
        selected = QFileDialog.getExistingDirectory(
            self, 'Выбери папку для скриншотов', str(root)
        )
        if not selected:
            return
        try:
            save_test_setting(self._test_host, 'screenshots_dir', selected)
            self._live_values = read_test_settings(self._test_host)
            self._live_status = 'Тестовая папка скриншотов сохранена'
            self.hero_subtitle.setText(ui_text(self._live_status))
        except (SettingsAccessError, ValueError, OSError) as exc:
            self._live_status = 'Не удалось выбрать папку: ' + str(exc)
            self.hero_subtitle.setText(ui_text(self._live_status))
        QTimer.singleShot(0, self._refresh_rows)

    def _play_test_sound(self):
        """Preview the existing notification sound once without a repeating loop."""
        try:
            sound = self._live_values.get('sound_type', 'system')
            if sound == 'athena_voice':
                from AI.voice import SpeakerThread
                self._sound_preview = SpeakerThread(
                    'Проверка связи. Я буду сообщать вам о задачах.', self._test_host
                )
                self._sound_preview.start()
            else:
                from tabs.utils import NotificationService
                from .resources import get_resource_path
                NotificationService.play_sound(
                    sound,
                    str(self._live_values.get('sound_path', '')),
                    loop=False,
                    base_path=get_resource_path(''),
                    volume=int(self._live_values.get('volume_level', 100)),
                )
            self._live_status = 'Тест сигнала запущен'
        except (ImportError, OSError, RuntimeError, ValueError) as exc:
            self._live_status = 'Не удалось воспроизвести сигнал: ' + str(exc)
        self.hero_subtitle.setText(ui_text(self._live_status))

    def _stop_test_sound(self):
        from tabs.utils import NotificationService
        NotificationService.stop_sound()
        self._live_status='Звуковой сигнал остановлен'
        self._update_demo_status()

    def _choose_custom_sound(self):
        selected, _ = QFileDialog.getOpenFileName(
            self, 'Выбери звук уведомления', '', 'Аудиофайлы (*.wav *.mp3)'
        )
        if not selected:
            return False
        try:
            save_test_setting(self._test_host, 'sound_path', selected)
            save_test_setting(self._test_host, 'sound_type', 'custom')
            self._live_values = read_test_settings(self._test_host)
            self._live_status = 'Сохранён пользовательский сигнал в TEST-профиле'
            QTimer.singleShot(0, self._refresh_rows)
            return True
        except (SettingsAccessError, ValueError, OSError) as exc:
            self._live_status = 'Ошибка выбора файла: ' + str(exc)
            self.hero_subtitle.setText(ui_text(self._live_status))
            QTimer.singleShot(0, self._refresh_rows)
            return False

    def _set_value(self, key, value):
        if key == 'sound_type' and value == 'custom':
            from pathlib import Path
            existing = str(self._live_values.get('sound_path', ''))
            if not existing or not Path(existing).is_file():
                if not self._choose_custom_sound():
                    QTimer.singleShot(0, self._refresh_rows)  # Revert selection safely after Qt signal finishes.
                return
        try:
            save_test_setting(self._test_host, key, value)
            if key == 'tz_offset':
                workspace=getattr(self._test_host,'_v4_crystal_workspace',None)
                if workspace is not None:
                    workspace.titlebar.application_clock.refresh()
                    home=workspace.screens['home'];home._tick()
                    task=home.get_current_task()
                    if task is not None:home._show_inspector(task)
            self._live_values = read_test_settings(self._test_host)
            self._live_status = 'Сохранено в TEST-профиле'
            QTimer.singleShot(0, self._refresh_rows)
            self.hero_subtitle.setText('Изменение сохранено')
        except (SettingsAccessError, ValueError, OSError) as exc:
            self._live_status = 'Ошибка сохранения: ' + str(exc)
            self.hero_subtitle.setText(ui_text(self._live_status))
            QTimer.singleShot(0, self._refresh_rows)  # Restore after Qt event.
            return
        self._update_demo_status()

    def _update_demo_status(self):
        if hasattr(self,'hero_subtitle'):self.hero_subtitle.setText(ui_text(self._live_status))
