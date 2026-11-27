#settings.py

import os
import webbrowser
from PyQt6.QtWidgets import (QWidget, QVBoxLayout, QHBoxLayout, QLabel, 
                             QFormLayout, QComboBox, QLineEdit, QPushButton, 
                             QCheckBox, QSlider, QFrame, QFileDialog)
from PyQt6.QtCore import Qt, QThread, pyqtSignal
from PyQt6.QtGui import QFont
from PyQt6.QtWidgets import QToolTip, QMessageBox, QInputDialog
from tabs.themes import get_available_themes
from AI.core.local_classifier import (MODEL_PROFILES, DEFAULT_PROFILE,)

class SecretDevLabel(QLabel):
    """Скрытый триггер режима разработчика"""
    def __init__(self, text, main_win, parent=None):
        super().__init__(text, parent)
        self.main_win = main_win
        self.click_count = 0
        self.setCursor(Qt.CursorShape.PointingHandCursor)

    def mousePressEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton:
            if getattr(self.main_win, 'dev_mode', False):
                return
            
            self.click_count += 1
            if self.click_count >= 7:
                self.main_win.dev_mode = True
                self.main_win.save_settings()
                QMessageBox.information(self, "DEV MODE", "🛠 Режим разработчика активирован!\nВ архиве и календаре разблокировано удаление (ПКМ).")
                self.click_count = 0
            elif self.click_count >= 4:
                QToolTip.showText(event.globalPosition().toPoint(), f"Шагов до режима разработчика: {7 - self.click_count}", self)
        super().mousePressEvent(event)

class TaskTimerCloudUploadWorker(QThread):
    success = pyqtSignal(object)
    error = pyqtSignal(str)

    def __init__(self, manager, parent=None):
        super().__init__(parent)
        self.manager = manager

    def run(self):
        try:
            self.success.emit(self.manager.upload())
        except Exception as error:
            self.error.emit(str(error))
            
class TaskTimerCloudDownloadWorker(QThread):
    success = pyqtSignal(str, str)
    error = pyqtSignal(str)

    def __init__(self, manager, target_db, target_settings, parent=None):
        super().__init__(parent)
        self.manager = manager
        self.target_db = target_db
        self.target_settings = target_settings

    def run(self):
        try:
            self.manager.download_to(self.target_db, self.target_settings)
            self.success.emit(self.target_db, self.target_settings)
        except Exception as error:
            self.error.emit(str(error))

class SettingsPanelWidget(QWidget):
    def __init__(self, main_window, parent=None):
        super().__init__(parent)
        self.main_win = main_window
        self.setup_ui()
        
    def setup_ui(self):
        main_layout = QVBoxLayout(self)
        main_layout.setContentsMargins(30, 30, 30, 30)

        form_layout = QFormLayout()
        form_layout.setHorizontalSpacing(16)
        form_layout.setVerticalSpacing(9)
        form_layout.setLabelAlignment(
            Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter
        )

        def add_section(title):
            label = QLabel(title, self)
            label.setObjectName("settingsSection")
            label.setFont(QFont("Segoe UI", 11, QFont.Weight.Bold))
            form_layout.addRow(label)

        # 0. Вид интерфейса (АВТОМАТИЧЕСКАЯ СБОРКА ИЗ РЕЕСТРА)
        self.combo_ui_mode = QComboBox(self)
        self.combo_ui_mode.setFont(QFont("Segoe UI", 11))
        
        from tabs.events import REGISTERED_WORKSPACES
        for idx, ws_info in enumerate(REGISTERED_WORKSPACES):
            self.combo_ui_mode.addItem(ws_info["name"], idx)
        
        # Определяем текущий индекс окна
        current_idx = 0
        p = self.parent()
        while p:
            # Ищем, какому классу из реестра принадлежит этот родитель
            for idx, ws_info in enumerate(REGISTERED_WORKSPACES):
                if isinstance(p, ws_info["class"]):
                    current_idx = idx
                    break
            p = p.parent()

        self.combo_ui_mode.blockSignals(True)
        self.combo_ui_mode.setCurrentIndex(current_idx)
        self.combo_ui_mode.blockSignals(False)

        def switch_ui_mode(idx):
            from tabs.events import events
            events.action_switch_ui_mode.emit(idx)

        self.combo_ui_mode.currentIndexChanged.connect(switch_ui_mode)

        # 1. Стиль мини-плеера
        self.combo_mini_style = QComboBox(self)
        self.combo_mini_style.setFont(QFont("Segoe UI", 11))
        self.combo_mini_style.addItem("Круглый (Плавающий)", "circular")
        self.combo_mini_style.addItem("Квадратный (Встроенный)", "square")
        self.combo_mini_style.addItem("Песочные часы", "hourglass")
        
        style_idx = self.combo_mini_style.findData(getattr(self.main_win, 'mini_player_style', 'circular'))
        if style_idx >= 0:
            self.combo_mini_style.setCurrentIndex(style_idx)
            
        self.combo_mini_style.currentIndexChanged.connect(lambda: (
            setattr(self.main_win, 'mini_player_style', self.combo_mini_style.currentData()),
            self.main_win.save_settings()
        ))

        # 2. Тема оформления
        self.combo_theme = QComboBox(self)
        self.combo_theme.setFont(QFont("Segoe UI", 11))

        for theme in get_available_themes():
            self.combo_theme.addItem(
                theme["name"],
                theme["id"]
            )

        theme_idx = self.combo_theme.findData(
            getattr(self.main_win, 'current_theme', 'dark_fantasy')
        )

        if theme_idx >= 0:
            self.combo_theme.setCurrentIndex(theme_idx)

        self.combo_theme.currentIndexChanged.connect(
            lambda: self.main_win.on_theme_changed(
                self.combo_theme.currentData()
            )
        )
        
        # 3. Локальная модель Хроны
        self.combo_athena_profile = QComboBox()
        self.combo_athena_profile.setFont(QFont("Segoe UI", 11))

        self.combo_athena_profile.addItem("Lite — Qwen3-0.6B Q4_0", "lite",)
        self.combo_athena_profile.addItem("Full — Qwen3-1.7B Q4_K_M", "full",)

        current_profile = getattr(self.main_win, "athena_local_profile", DEFAULT_PROFILE,)

        profile_idx = (self.combo_athena_profile.findData(current_profile))

        if profile_idx >= 0:
            self.combo_athena_profile.setCurrentIndex(profile_idx)

        def on_athena_profile_changed():
            profile = (self.combo_athena_profile.currentData())

            if profile not in MODEL_PROFILES:
                profile = DEFAULT_PROFILE

            self.main_win.athena_local_profile = (profile)

            self.main_win.save_settings()

        self.combo_athena_profile.currentIndexChanged.connect(on_athena_profile_changed)

        # 3. Часовой пояс
        self.combo_tz = QComboBox(self)
        self.combo_tz.setFont(QFont("Segoe UI", 11))
        timezone_items = [
            ("(UTC-12:00)", -12), ("(UTC-11:00)", -11), ("(UTC-10:00)", -10), ("(UTC-09:00)", -9),
            ("(UTC-08:00)", -8), ("(UTC-07:00)", -7), ("(UTC-06:00)", -6), ("(UTC-05:00)", -5),
            ("(UTC-04:00)", -4), ("(UTC-03:00)", -3), ("(UTC-02:00)", -2), ("(UTC-01:00)", -1),
            ("(UTC+00:00) Лондон", 0), ("(UTC+01:00) Берлин", 1), ("(UTC+02:00) Киев", 2),
            ("(UTC+03:00) Москва, Санкт-Петербург", 3), ("(UTC+04:00) Самара", 4), 
            ("(UTC+05:00) Екатеринбург", 5), ("(UTC+06:00) Омск", 6), 
            ("(UTC+07:00) Красноярск", 7), ("(UTC+08:00) Иркутск", 8), 
            ("(UTC+09:00) Якутск", 9), ("(UTC+10:00) Владивосток", 10), 
            ("(UTC+11:00) Магадан", 11), ("(UTC+12:00) Камчатка", 12)
        ]
        for label, val in timezone_items:
            self.combo_tz.addItem(label, val)
            if val == getattr(self.main_win, 'tz_offset', 3):
                self.combo_tz.setCurrentIndex(self.combo_tz.count() - 1)
        self.combo_tz.currentIndexChanged.connect(lambda: (
            setattr(self.main_win, 'tz_offset', self.combo_tz.currentData()),
            self.main_win.save_settings()
        ))

        # 4. Тип оповещения
        self.combo_sound = QComboBox(self)
        self.combo_sound.setFont(QFont("Segoe UI", 11))
        self.combo_sound.addItem("Голос Хроны", "athena_voice")
        self.combo_sound.addItem("Системный звук", "system")
        self.combo_sound.addItem("Встроенный: Гонг", "preset_gong")
        self.combo_sound.addItem("Встроенный: Мягкий звонок", "preset_bell")
        self.combo_sound.addItem("Встроенный: Ретро-сигнал", "preset_retro")
        self.combo_sound.addItem("Свой аудиофайл (.wav, .mp3)", "custom")
        
        sound_idx = self.combo_sound.findData(getattr(self.main_win, 'sound_type', 'system'))
        if sound_idx >= 0:
            self.combo_sound.setCurrentIndex(sound_idx)
        self.combo_sound.currentIndexChanged.connect(self.main_win.on_sound_type_changed)

        # 5. Файл звука
        sound_file_layout = QHBoxLayout()
        self.line_sound_path = QLineEdit(getattr(self.main_win, 'sound_path', ''), self)
        self.line_sound_path.setEnabled(getattr(self.main_win, 'sound_type', 'system') == "custom")
        self.line_sound_path.textChanged.connect(lambda text: (
            setattr(self.main_win, 'sound_path', text),
            self.main_win.save_settings()
        ))

        self.btn_browse_sound = QPushButton("Обзор...", self)
        self.btn_browse_sound.setEnabled(getattr(self.main_win, 'sound_type', 'system') == "custom")
        self.btn_browse_sound.clicked.connect(self.main_win.browse_sound_file)

        self.btn_test_sound = QPushButton("Тест звука", self)
        self.btn_test_sound.setObjectName("success_btn")
        self.btn_test_sound.clicked.connect(self.main_win.toggle_test_sound)

        sound_file_layout.addWidget(self.line_sound_path)
        sound_file_layout.addWidget(self.btn_browse_sound)
        sound_file_layout.addWidget(self.btn_test_sound)
        
        # 5.5 Громкость
        volume_layout = QHBoxLayout()
        current_vol = getattr(self.main_win, 'volume_level', 100)
        self.lbl_volume = QLabel(f"Громкость: {current_vol}%", self)
        
        self.slider_volume = QSlider(Qt.Orientation.Horizontal, self)
        self.slider_volume.setRange(0, 100)
        self.slider_volume.setValue(current_vol)
        self.slider_volume.valueChanged.connect(self.on_volume_changed)
        
        volume_layout.addWidget(self.lbl_volume)
        volume_layout.addWidget(self.slider_volume)

        # 6. Папка скриншотов
        screenshot_layout = QHBoxLayout()
        self.line_screenshot_dir = QLineEdit(getattr(self.main_win, 'screenshots_dir', ''), self)
        self.line_screenshot_dir.setPlaceholderText("По умолчанию (диалоговое окно сохранения)")
        self.line_screenshot_dir.textChanged.connect(lambda: self.main_win.save_settings())

        self.btn_browse_screenshot = QPushButton("Папка...", self)
        self.btn_browse_screenshot.clicked.connect(self.main_win.browse_screenshot_dir)
        if getattr(self.main_win, "is_test_mode", False):
            self.line_screenshot_dir.setReadOnly(True)
            self.btn_browse_screenshot.setEnabled(False)

        screenshot_layout.addWidget(self.line_screenshot_dir)
        screenshot_layout.addWidget(self.btn_browse_screenshot)

        # 7. Чекбокс выхода
        self.cb_exit_warning = QCheckBox("Предупреждать о незавершённых задачах при выходе", self)
        self.cb_exit_warning.setChecked(getattr(self.main_win, 'show_exit_warning', True))
        self.cb_exit_warning.stateChanged.connect(lambda state: self.main_win.on_warning_cb_changed(state))

        sep1 = QFrame(self)
        sep1.setFrameShape(QFrame.Shape.HLine)
        
        # ==========================================
        # TASKTIMER CLOUD
        # ==========================================


        self.tasktimer_cloud_status = QLabel(self)
        self.tasktimer_cloud_status.setWordWrap(True)
        
        self.combo_tasktimer_cloud_provider = QComboBox(self)
        self.combo_tasktimer_cloud_provider.addItem("Supabase", "supabase")
        self.combo_tasktimer_cloud_provider.addItem("Yandex", "yandex")
        cloud_provider = self.main_win.settings_service.load().get("tasktimer_cloud_provider", "supabase")
        provider_idx = self.combo_tasktimer_cloud_provider.findData(cloud_provider)
        self.combo_tasktimer_cloud_provider.setCurrentIndex(provider_idx if provider_idx >= 0 else 0)
        self.combo_tasktimer_cloud_provider.currentIndexChanged.connect(self.on_tasktimer_cloud_provider_changed)

        self.tasktimer_cloud_actions = QWidget(self)
        tasktimer_cloud_layout = QVBoxLayout(self.tasktimer_cloud_actions)
        tasktimer_cloud_layout.setContentsMargins(0, 0, 0, 0)
        tasktimer_cloud_layout.setSpacing(7)

        tasktimer_cloud_pairing_layout = QHBoxLayout()
        tasktimer_cloud_pairing_layout.setContentsMargins(0, 0, 0, 0)

        self.btn_tasktimer_cloud_create = QPushButton("Создать синхронизацию", self)
        self.btn_tasktimer_cloud_create.clicked.connect(
            self.on_tasktimer_cloud_create)

        self.btn_tasktimer_cloud_join = QPushButton("Подключиться по коду", self)
        self.btn_tasktimer_cloud_join.clicked.connect(
            self.on_tasktimer_cloud_join)

        tasktimer_cloud_pairing_layout.addWidget(
            self.btn_tasktimer_cloud_create
        )
        tasktimer_cloud_pairing_layout.addWidget(
            self.btn_tasktimer_cloud_join
        )

        tasktimer_cloud_recovery_layout = QHBoxLayout()
        tasktimer_cloud_recovery_layout.setContentsMargins(0, 0, 0, 0)

        self.btn_tasktimer_cloud_create_recovery = QPushButton(
            "Создать код восстановления",
            self,
        )
        self.btn_tasktimer_cloud_create_recovery.setObjectName("success_btn")
        self.btn_tasktimer_cloud_create_recovery.clicked.connect(
            self.on_tasktimer_cloud_create_recovery
        )

        self.btn_tasktimer_cloud_restore = QPushButton(
            "Восстановить доступ",
            self,
        )
        self.btn_tasktimer_cloud_restore.clicked.connect(
            self.on_tasktimer_cloud_restore
        )

        tasktimer_cloud_recovery_layout.addWidget(
            self.btn_tasktimer_cloud_create_recovery
        )
        tasktimer_cloud_recovery_layout.addWidget(
            self.btn_tasktimer_cloud_restore
        )

        tasktimer_cloud_layout.addLayout(tasktimer_cloud_pairing_layout)
        tasktimer_cloud_layout.addLayout(tasktimer_cloud_recovery_layout)
        
        tasktimer_cloud_sync_layout = QHBoxLayout()
        tasktimer_cloud_sync_layout.setContentsMargins(0, 0, 0, 0)

        self.btn_tasktimer_cloud_upload = QPushButton("☁ Загрузить данные", self)
        self.btn_tasktimer_cloud_upload.clicked.connect(self.on_tasktimer_cloud_upload)

        self.btn_tasktimer_cloud_download = QPushButton("📥 Скачать данные", self)
        self.btn_tasktimer_cloud_download.clicked.connect(self.on_tasktimer_cloud_download)

        tasktimer_cloud_sync_layout.addWidget(self.btn_tasktimer_cloud_upload)
        tasktimer_cloud_sync_layout.addWidget(self.btn_tasktimer_cloud_download)

        tasktimer_cloud_layout.addLayout(tasktimer_cloud_sync_layout)
        cloud_settings = self.main_win.settings_service.load()
        self.cb_auto_backup = QCheckBox("Автоматически делать бэкап при выходе", self)
        self.cb_auto_backup.setChecked(cloud_settings.get("auto_backup", False))
        self.cb_auto_backup.stateChanged.connect(lambda: self.main_win.save_settings())
        tasktimer_cloud_layout.addWidget(self.cb_auto_backup)

        # ==========================================
        # 8. ОБЛАКО И СИНХРОНИЗАЦИЯ
        # ==========================================
        self.combo_cloud = QComboBox(self)
        self.combo_cloud.setFont(QFont("Segoe UI", 11))
        # === ДОБАВИЛИ НОВЫЙ ПУНКТ В СПИСОК ===
        self.combo_cloud.addItems(["Отключено", "Supabase Storage", "WebDAV (Яндекс.Диск, Nextcloud)"])
        data_settings = self.main_win.settings_service.load()
        saved_cloud_idx = data_settings.get("cloud_type_idx", 0)
        self.combo_cloud.setCurrentIndex(saved_cloud_idx)
        self.combo_cloud.currentIndexChanged.connect(self.on_cloud_combo_changed)

        # --- Контейнер Supabase ---
        self.supabase_container = QWidget(self)
        supabase_form = QFormLayout(self.supabase_container)
        supabase_form.setContentsMargins(0, 0, 0, 0)
        supabase_form.setSpacing(8)

        self.line_supabase_url = QLineEdit(data_settings.get("supabase_url", ""), self.supabase_container)
        self.line_supabase_url.setPlaceholderText("https://xxxxxx.supabase.co")
        self.line_supabase_url.textChanged.connect(lambda: self.main_win.save_settings())

        self.line_supabase_key = QLineEdit(data_settings.get("supabase_key", ""), self.supabase_container)
        self.line_supabase_key.setPlaceholderText("service_role key (или anon key)")
        self.line_supabase_key.setEchoMode(QLineEdit.EchoMode.Password)
        self.line_supabase_key.textChanged.connect(lambda: self.main_win.save_settings())

        supabase_form.addRow("Project URL:", self.line_supabase_url)
        supabase_form.addRow("API Key:", self.line_supabase_key)

        # --- НОВЫЙ: Контейнер WebDAV ---
        self.webdav_container = QWidget(self)
        webdav_form = QFormLayout(self.webdav_container)
        webdav_form.setContentsMargins(0, 0, 0, 0)
        webdav_form.setSpacing(8)

        self.line_webdav_url = QLineEdit(data_settings.get("webdav_url", ""), self.webdav_container)
        self.line_webdav_url.setPlaceholderText("https://webdav.yandex.ru/TaskTimer/")
        self.line_webdav_url.textChanged.connect(lambda: self.main_win.save_settings())

        self.line_webdav_login = QLineEdit(data_settings.get("webdav_login", ""), self.webdav_container)
        self.line_webdav_login.setPlaceholderText("Логин (email)")
        self.line_webdav_login.textChanged.connect(lambda: self.main_win.save_settings())

        self.line_webdav_pass = QLineEdit(data_settings.get("webdav_pass", ""), self.webdav_container)
        self.line_webdav_pass.setPlaceholderText("Пароль приложения")
        self.line_webdav_pass.setEchoMode(QLineEdit.EchoMode.Password)
        self.line_webdav_pass.textChanged.connect(lambda: self.main_win.save_settings())

        webdav_form.addRow("URL сервера:", self.line_webdav_url)
        webdav_form.addRow("Логин:", self.line_webdav_login)
        webdav_form.addRow("Пароль:", self.line_webdav_pass)


        self.backup_actions_widget = QWidget(self)
        backup_layout = QHBoxLayout(self.backup_actions_widget)
        backup_layout.setContentsMargins(0, 0, 0, 0)
        
        # Внимание: тут нужно будет обновить методы в main_win, чтобы они понимали, какое облако выбрано!
        self.btn_cloud_upload = QPushButton("☁ Выгрузить данные", self.backup_actions_widget)
        self.btn_cloud_upload.setObjectName("primary_btn")
        self.btn_cloud_upload.clicked.connect(self.main_win.upload_to_cloud)     # <--- Изменили название

        self.btn_cloud_download = QPushButton("📥 Скачать из облака", self.backup_actions_widget)
        self.btn_cloud_download.setObjectName("success_btn")
        self.btn_cloud_download.clicked.connect(self.main_win.download_from_cloud) # <--- Изменили название

        backup_layout.addWidget(self.btn_cloud_upload)
        backup_layout.addWidget(self.btn_cloud_download)

        # Настраиваем начальную видимость
        show_supabase = (saved_cloud_idx == 1)
        show_webdav = (saved_cloud_idx == 2)
        show_actions = (saved_cloud_idx > 0)

        self.supabase_container.setVisible(show_supabase)
        self.webdav_container.setVisible(show_webdav)
        self.backup_actions_widget.setVisible(show_actions)

        sep2 = QFrame(self)
        sep2.setFrameShape(QFrame.Shape.HLine)

        # 9. Кнопки действий
        def make_action_btn(text, obj_name, callback):
            btn = QPushButton(text)
            btn.setObjectName(obj_name)
            btn.clicked.connect(callback)
            return btn

        self.btn_export = make_action_btn("Выгрузить отчеты (CSV, Excel, PDF)", "action_btn", self.main_win.export_tasks)
        self.btn_donate = make_action_btn("☕ Поддержать проект", "action_btn", lambda: webbrowser.open("https://yoomoney.ru/fundraise/1J6VD9DG74P.260723"))
        self.btn_check_update = make_action_btn("Проверить обновления вручную", "action_btn", self.main_win.manual_check_for_updates)
        self.btn_bug_report = make_action_btn("🐞 Сообщить об ошибке", "danger_btn", self.main_win.open_bug_report)
        
        # === ДОБАВЛЯЕМ ЧЕКБОКС БЕТА-ВЕРСИЙ ===
        self.cb_beta_channel = QCheckBox("Получать бета-версии обновлений (pre-releases)", self)
        self.cb_beta_channel.setChecked(getattr(self.main_win, 'beta_channel', False))
        self.cb_beta_channel.stateChanged.connect(lambda state: (
            setattr(self.main_win, 'beta_channel', self.cb_beta_channel.isChecked()),
            self.main_win.save_settings()
        ))
        # =====================================

        # 10. Слайдер
        opacity_container = QWidget()
        opacity_layout = QVBoxLayout(opacity_container)
        opacity_layout.setContentsMargins(0, 0, 0, 0)
        opacity_layout.setSpacing(4)
        
        current_opacity = int(getattr(self.main_win, 'mini_player_opacity', 0.5) * 100)
        self.opacity_lbl = QLabel(f"Прозрачность мини-плеера: {current_opacity}%")
        self.opacity_lbl.setObjectName("sub_label")
        
        self.slider = QSlider(Qt.Orientation.Horizontal)
        self.slider.setRange(20, 100)
        self.slider.setValue(current_opacity)
        self.slider.valueChanged.connect(lambda val: (
            self.opacity_lbl.setText(f"Прозрачность мини-плеера: {val}%"),
            self.main_win.on_opacity_changed(val)
        ))

        opacity_layout.addWidget(self.opacity_lbl)
        opacity_layout.addWidget(self.slider)

        # Сборка формы
        add_section("▣ ИНТЕРФЕЙС")
        form_layout.addRow(QLabel("Вид интерфейса:"), self.combo_ui_mode)
        form_layout.addRow(QLabel("Стиль мини-плеера:"), self.combo_mini_style)
        form_layout.addRow(QLabel("Тема оформления:"), self.combo_theme)
        form_layout.addRow(QLabel("Локальная модель Хроны:"), self.combo_athena_profile)
        form_layout.addRow(QLabel("Часовой пояс:"), self.combo_tz)
        add_section("🔔 ОПОВЕЩЕНИЯ")
        form_layout.addRow(QLabel("Тип оповещения:"), self.combo_sound)
        form_layout.addRow(QLabel("Файл звука:"), sound_file_layout)
        form_layout.addRow(QLabel("Громкость:"), volume_layout)
        form_layout.addRow(QLabel("Папка скриншотов:"), screenshot_layout)
        form_layout.addRow("", self.cb_exit_warning)
        form_layout.addRow(sep1)
        
        add_section("☁ TASKTIMER CLOUD")
        form_layout.addRow(QLabel("Провайдер:"), self.combo_tasktimer_cloud_provider)
        form_layout.addRow("", self.tasktimer_cloud_status)
        form_layout.addRow("", self.tasktimer_cloud_actions)

        # ==========================================
        # LEGACY CLOUD PROVIDERS
        # ==========================================
        add_section("☁ ДОПОЛНИТЕЛЬНОЕ ОБЛАКО")
        form_layout.addRow(QLabel("Дополнительное облачное хранилище:"), self.combo_cloud)
        form_layout.addRow("", self.supabase_container)
        form_layout.addRow("", self.webdav_container)
        form_layout.addRow(QLabel("Управление базой:"), self.backup_actions_widget)
        
        form_layout.addRow(sep2)
        add_section("⚙ СИСТЕМА И СЕРВИС")
        form_layout.addRow(QLabel("Экспорт:"), self.btn_export)
        form_layout.addRow(QLabel("Благодарность:"), self.btn_donate)
        form_layout.addRow(QLabel("Обновления:"), self.btn_check_update)
        form_layout.addRow("", self.cb_beta_channel)
        form_layout.addRow(QLabel("Помощь:"), self.btn_bug_report)
        form_layout.addRow(opacity_container)
        
        version_str = getattr(self.main_win, 'current_version', 'v3.1.1')
        self.lbl_version = SecretDevLabel(f"Версия программы: {version_str}", self.main_win, self)
        self.lbl_version.setObjectName("sub_label")
        form_layout.addRow("", self.lbl_version)

        main_layout.addLayout(form_layout)
        self.refresh_tasktimer_cloud_ui()

    def refresh_tasktimer_cloud_ui(self):
        if getattr(self.main_win, "is_test_mode", False):
            self.tasktimer_cloud_status.setText("ТЕСТ: облачная синхронизация отключена")
            self.combo_tasktimer_cloud_provider.setEnabled(False)
            for name in (
                "btn_tasktimer_cloud_create", "btn_tasktimer_cloud_join",
                "btn_tasktimer_cloud_create_recovery", "btn_tasktimer_cloud_restore",
                "btn_tasktimer_cloud_upload", "btn_tasktimer_cloud_download",
                "cb_auto_backup",
            ):
                control = getattr(self, name, None)
                if control is not None:
                    control.setEnabled(False)
            return
        provider = self.combo_tasktimer_cloud_provider.currentData()

        if provider=="yandex":
            manager=getattr(self.main_win,"cloud_manager",None)

            if not manager or not manager.is_connected:
                self.tasktimer_cloud_status.setText("☁ Статус: Yandex — не подключено")
                self.tasktimer_cloud_status.setStyleSheet("color: #AAAAAA; background: transparent;")
                self.btn_tasktimer_cloud_create.setEnabled(True)
                self.btn_tasktimer_cloud_join.setEnabled(True)
                self.btn_tasktimer_cloud_create_recovery.setEnabled(False)
                self.btn_tasktimer_cloud_restore.setEnabled(False)
                self.btn_tasktimer_cloud_upload.setEnabled(False)
                self.btn_tasktimer_cloud_download.setEnabled(False)
                self.cb_auto_backup.setEnabled(False)
                return

            identity=manager.get_identity() or {}
            device_name=identity.get("device_name") or "устройство"
            device_type=identity.get("device_type") or "desktop"

            self.tasktimer_cloud_status.setText(f"☁ Статус: Yandex — подключено\nУстройство: {device_name} ({device_type})")
            self.tasktimer_cloud_status.setStyleSheet("color: #22C55E; background: transparent;")
            self.btn_tasktimer_cloud_create.setEnabled(False)
            self.btn_tasktimer_cloud_join.setEnabled(False)
            self.btn_tasktimer_cloud_create_recovery.setEnabled(True)
            self.btn_tasktimer_cloud_restore.setEnabled(True)
            self.btn_tasktimer_cloud_upload.setEnabled(True)
            self.btn_tasktimer_cloud_download.setEnabled(True)
            self.cb_auto_backup.setEnabled(True)
            return

        manager = getattr(self.main_win, "cloud_manager", None)

        if not manager or not manager.is_connected:
            self.tasktimer_cloud_status.setText(
                "☁ Статус: не подключено"
            )
            self.tasktimer_cloud_status.setStyleSheet(
                "color: #AAAAAA; background: transparent;"
            )

            self.btn_tasktimer_cloud_create.setEnabled(True)
            self.btn_tasktimer_cloud_join.setEnabled(True)
            self.btn_tasktimer_cloud_create_recovery.setEnabled(False)
            self.btn_tasktimer_cloud_upload.setEnabled(False)
            self.btn_tasktimer_cloud_download.setEnabled(False)
            self.cb_auto_backup.setEnabled(False)

            return

        identity = manager.get_identity() or {}
        device_name = identity.get("device_name") or "устройство"
        device_type = identity.get("device_type") or "desktop"

        self.tasktimer_cloud_status.setText(
            f"☁ Статус: подключено\n"
            f"Устройство: {device_name} ({device_type})"
        )

        self.tasktimer_cloud_status.setStyleSheet(
            "color: #22C55E; background: transparent;"
        )

        self.btn_tasktimer_cloud_create.setEnabled(False)
        self.btn_tasktimer_cloud_join.setEnabled(False)
        self.btn_tasktimer_cloud_create_recovery.setEnabled(True)
        self.btn_tasktimer_cloud_upload.setEnabled(True)
        self.btn_tasktimer_cloud_download.setEnabled(True)
        self.cb_auto_backup.setEnabled(True)

    def on_tasktimer_cloud_create(self):
        if getattr(self.main_win, "is_test_mode", False):
            return
        manager = getattr(self.main_win, "cloud_manager", None)

        if not manager:
            QMessageBox.warning(
                self,
                "TaskTimer Cloud",
                "Менеджер TaskTimer Cloud недоступен.",
            )
            return

        try:
            result = manager.create_pairing(
                device_name="TaskTimer PC"
            )

            pairing_code = result.get("pairing_code", "")

            if not pairing_code:
                raise RuntimeError(
                    "Сервер не вернул код сопряжения."
                )

            QMessageBox.information(
                self,
                "TaskTimer Cloud",
                "Синхронизация создана.\n\n"
                f"Код сопряжения:\n\n"
                f"{pairing_code}\n\n"
                "Введите этот код на другом устройстве.",
            )

            self.refresh_tasktimer_cloud_ui()

        except Exception as error:
            QMessageBox.warning(
                self,
                "TaskTimer Cloud",
                f"Не удалось создать синхронизацию:\n\n{error}",
            )

    def on_tasktimer_cloud_join(self):
        if getattr(self.main_win, "is_test_mode", False):
            return
        manager = getattr(self.main_win, "cloud_manager", None)

        if not manager:
            QMessageBox.warning(
                self,
                "TaskTimer Cloud",
                "Менеджер TaskTimer Cloud недоступен.",
            )
            return

        pairing_code, accepted = QInputDialog.getText(
            self,
            "TaskTimer Cloud",
            "Введите код сопряжения:",
        )

        if not accepted or not pairing_code.strip():
            return

        try:
            result = manager.join_pairing(
                pairing_code=pairing_code,
                device_name="TaskTimer PC",
            )

            sync_id = result.get("sync_id", "")

            QMessageBox.information(
                self,
                "TaskTimer Cloud",
                "Устройство успешно подключено.\n\n"
                f"sync_id:\n{sync_id}",
            )

            self.refresh_tasktimer_cloud_ui()

        except Exception as error:
            QMessageBox.warning(
                self,
                "TaskTimer Cloud",
                f"Не удалось подключить устройство:\n\n{error}",
            )

    def on_tasktimer_cloud_create_recovery(self):
        if getattr(self.main_win, "is_test_mode", False):
            return
        manager = getattr(self.main_win, "cloud_manager", None)

        if not manager or not manager.is_connected:
            QMessageBox.warning(
                self,
                "TaskTimer Cloud",
                "Сначала подключите устройство к TaskTimer Cloud.",
            )
            return

        try:
            identity = manager.get_identity() or {}

            result = manager.create_recovery_code(
                device_name=identity.get(
                    "device_name",
                    "TaskTimer PC",
                )
            )

            recovery_code = result.get(
                "recovery_code",
                "",
            )

            if not recovery_code:
                raise RuntimeError(
                    "Сервер не вернул Recovery Code."
                )

            QMessageBox.information(
                self,
                "Код восстановления",
                "Сохраните этот код в безопасном месте.\n\n"
                f"{recovery_code}\n\n"
                "Код одноразовый. Создание нового кода "
                "заменяет предыдущий.",
            )

        except Exception as error:
            QMessageBox.warning(
                self,
                "TaskTimer Cloud",
                f"Не удалось создать Recovery Code:\n\n{error}",
            )

    def on_tasktimer_cloud_restore(self):
        if getattr(self.main_win, "is_test_mode", False):
            return
        manager = getattr(self.main_win, "cloud_manager", None)

        if not manager:
            QMessageBox.warning(
                self,
                "TaskTimer Cloud",
                "Менеджер TaskTimer Cloud недоступен.",
            )
            return

        recovery_code, accepted = QInputDialog.getText(
            self,
            "Восстановление TaskTimer Cloud",
            "Введите Recovery Code:",
        )

        if not accepted or not recovery_code.strip():
            return

        try:
            result = manager.restore_recovery(
                recovery_code=recovery_code,
                device_name="TaskTimer PC",
            )

            QMessageBox.information(
                self,
                "TaskTimer Cloud",
                "Доступ к TaskTimer Cloud восстановлен.\n\n"
                f"Устройство: {result.get('device_id', '')}",
            )

            self.refresh_tasktimer_cloud_ui()

        except Exception as error:
            QMessageBox.warning(
                self,
                "TaskTimer Cloud",
                f"Не удалось восстановить доступ:\n\n{error}",
            )

    def on_tasktimer_cloud_upload(self):
        if getattr(self.main_win, "is_test_mode", False):
            return
        manager = getattr(self.main_win, "cloud_manager", None)

        if not manager or not manager.is_connected:
            QMessageBox.warning(self, "TaskTimer Cloud", "TaskTimer Cloud не подключён.")
            return

        if getattr(self, "_cloud_upload_thread", None) and self._cloud_upload_thread.isRunning():
            return

        self.btn_tasktimer_cloud_upload.setEnabled(False)
        self.btn_tasktimer_cloud_upload.setText("⏳ Загрузка...")

        self._cloud_upload_thread = TaskTimerCloudUploadWorker(manager, self)
        self._cloud_upload_thread.success.connect(self._on_tasktimer_cloud_upload_success)
        self._cloud_upload_thread.error.connect(self._on_tasktimer_cloud_upload_error)
        self._cloud_upload_thread.finished.connect(self._on_tasktimer_cloud_upload_finished)
        self._cloud_upload_thread.start()
        
    def _on_tasktimer_cloud_upload_success(self, result):
        backup_id = result.get("backup_id", "неизвестен") if isinstance(result, dict) else "неизвестен"
        QMessageBox.information(self, "TaskTimer Cloud", f"Данные успешно загружены в облако.\n\nBackup ID:\n{backup_id}")

    def _on_tasktimer_cloud_upload_error(self, error):
        QMessageBox.warning(self, "TaskTimer Cloud", f"Не удалось загрузить данные:\n\n{error}")

    def _on_tasktimer_cloud_upload_finished(self):
        self.btn_tasktimer_cloud_upload.setText("☁ Загрузить данные")
        self.refresh_tasktimer_cloud_ui()
        
    def on_tasktimer_cloud_download(self):
        if getattr(self.main_win, "is_test_mode", False):
            return
        manager = getattr(self.main_win, "cloud_manager", None)

        if not manager or not manager.is_connected:
            QMessageBox.warning(self, "TaskTimer Cloud", "TaskTimer Cloud не подключён.")
            return

        if getattr(self, "_cloud_download_thread", None) and self._cloud_download_thread.isRunning():
            return

        result = QMessageBox.question(
            self,
            "Скачать данные",
            "Локальные данные TaskTimer будут заменены данными из облака.\n\nПродолжить?",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No,
        )

        if result != QMessageBox.StandardButton.Yes:
            return

        temp_db = self.main_win.db_file + ".cloud_download"
        temp_settings = self.main_win.settings_file + ".cloud_download"

        for file_path in (temp_db, temp_settings):
            try:
                if os.path.exists(file_path):
                    os.remove(file_path)
            except OSError:
                pass

        self.btn_tasktimer_cloud_upload.setEnabled(False)
        self.btn_tasktimer_cloud_download.setEnabled(False)
        self.btn_tasktimer_cloud_download.setText("⏳ Скачивание...")

        self._cloud_download_thread = TaskTimerCloudDownloadWorker(manager, temp_db, temp_settings, self)
        self._cloud_download_thread.success.connect(self._on_tasktimer_cloud_download_success)
        self._cloud_download_thread.error.connect(self._on_tasktimer_cloud_download_error)
        self._cloud_download_thread.finished.connect(self._on_tasktimer_cloud_download_finished)
        self._cloud_download_thread.start()
        

    def _on_tasktimer_cloud_download_success(self, temp_db, temp_settings):
        if not os.path.exists(temp_db) or not os.path.exists(temp_settings):
            for file_path in (temp_db, temp_settings):
                try:
                    if os.path.exists(file_path): os.remove(file_path)
                except OSError: pass

            QMessageBox.warning(self, "TaskTimer Cloud", "Скачивание завершено, но получены не все необходимые файлы.")
            return

        QMessageBox.information(
            self,
            "TaskTimer Cloud",
            "Данные успешно скачаны из облака.\n\n"
            "Они будут применены после перезапуска TaskTimer.",
        )

    def _on_tasktimer_cloud_download_error(self, error):
        QMessageBox.warning(self, "TaskTimer Cloud", f"Не удалось скачать данные:\n\n{error}")

    def _on_tasktimer_cloud_download_finished(self):
        self.btn_tasktimer_cloud_download.setText("📥 Скачать данные")
        self.refresh_tasktimer_cloud_ui()

    def on_cloud_combo_changed(self, index):
        """Переключатель видимости контейнеров настроек облака"""
        show_supabase = (index == 1)
        show_webdav = (index == 2)
        show_actions = (index > 0)

        self.supabase_container.setVisible(show_supabase)
        self.webdav_container.setVisible(show_webdav)
        self.backup_actions_widget.setVisible(show_actions)
        self.main_win.save_settings()
        
    def on_tasktimer_cloud_provider_changed(self):
        self.main_win.save_settings()
        self.refresh_tasktimer_cloud_ui()
    
    def on_volume_changed(self, val):
        self.lbl_volume.setText(f"Громкость: {val}%")
        setattr(self.main_win, 'volume_level', val)
        self.main_win.save_settings()
        
    def load_from_data(self, data):
        """Метод инкапсуляции: панель сама настраивает свой UI на основе словаря данных"""
        main_win = self.main_win
        try:
            if hasattr(self, 'combo_mini_style'):
                self.slider.blockSignals(True)
                opacity = getattr(main_win, 'mini_player_opacity', 0.5)
                self.slider.setValue(int(opacity * 100))
                self.slider.blockSignals(False)
                self.opacity_lbl.setText(f"Прозрачность мини-плеера: {int(opacity * 100)}%")
                
                style = getattr(main_win, 'mini_player_style', 'circular')
                style_idx = self.combo_mini_style.findData(style)
                if style_idx >= 0:
                    self.combo_mini_style.blockSignals(True)
                    self.combo_mini_style.setCurrentIndex(style_idx)
                    self.combo_mini_style.blockSignals(False)

            if hasattr(self, 'combo_ui_mode'):
                self.combo_ui_mode.blockSignals(True)
                self.combo_ui_mode.setCurrentIndex(getattr(main_win, 'current_ui_index', 0))
                self.combo_ui_mode.blockSignals(False)
                    
            if hasattr(self, 'combo_tz'): self.combo_tz.blockSignals(True)
            if hasattr(self, 'combo_sound'): self.combo_sound.blockSignals(True)
            if hasattr(self, 'combo_theme'): self.combo_theme.blockSignals(True)
            if hasattr(self, 'combo_athena_profile'): self.combo_athena_profile.blockSignals(True)
            if hasattr(self, 'combo_cloud'): self.combo_cloud.blockSignals(True)
            if hasattr(self, 'combo_tasktimer_cloud_provider'): self.combo_tasktimer_cloud_provider.blockSignals(True)
            if hasattr(self, 'cb_exit_warning'): self.cb_exit_warning.blockSignals(True)

            if hasattr(self, 'combo_tz'):
                tz_idx = self.combo_tz.findData(getattr(main_win, 'tz_offset', 3))
                if tz_idx >= 0: self.combo_tz.setCurrentIndex(tz_idx)
            
            if hasattr(self, 'combo_sound'):
                sound_idx = self.combo_sound.findData(getattr(main_win, 'sound_type', 'system'))
                if sound_idx >= 0: self.combo_sound.setCurrentIndex(sound_idx)
                
            if hasattr(self, 'line_sound_path'):
                self.line_sound_path.blockSignals(True)
                self.line_sound_path.setText(getattr(main_win, 'sound_path', ''))
                self.line_sound_path.blockSignals(False)
                
            if hasattr(self, 'line_screenshot_dir'):
                self.line_screenshot_dir.blockSignals(True)
                self.line_screenshot_dir.setText(getattr(main_win, 'screenshots_dir', ''))
                self.line_screenshot_dir.blockSignals(False)
                
            if hasattr(self, 'cb_exit_warning'):
                self.cb_exit_warning.setChecked(getattr(main_win, 'show_exit_warning', True))

            if hasattr(self, "cb_auto_backup"):
                self.cb_auto_backup.blockSignals(True)
                self.cb_auto_backup.setChecked(data.get("auto_backup", False))
                self.cb_auto_backup.blockSignals(False)

            if hasattr(self, 'combo_theme'):
                theme_idx = self.combo_theme.findData(getattr(main_win, 'current_theme', 'dark_fantasy'))
            
            if hasattr(self, 'combo_athena_profile'):
                profile = data.get("athena_local_profile", getattr(self.main_win, "athena_local_profile", DEFAULT_PROFILE,),)
                profile_idx = (self.combo_athena_profile.findData(profile))
                if profile_idx >= 0:
                    self.combo_athena_profile.setCurrentIndex(profile_idx)
            if hasattr(self, 'combo_tasktimer_cloud_provider'):
                provider_idx = self.combo_tasktimer_cloud_provider.findData(data.get("tasktimer_cloud_provider", "supabase"))
                if provider_idx >= 0: self.combo_tasktimer_cloud_provider.setCurrentIndex(provider_idx)

            if hasattr(self, 'line_supabase_url'):
                self.line_supabase_url.blockSignals(True)
                self.line_supabase_url.setText(data.get("supabase_url", ""))
                self.line_supabase_url.blockSignals(False)
                
                self.line_supabase_key.blockSignals(True)
                self.line_supabase_key.setText(data.get("supabase_key", ""))
                self.line_supabase_key.blockSignals(False)
                
                # --- НОВОЕ: Загрузка данных WebDAV ---
                self.line_webdav_url.blockSignals(True)
                self.line_webdav_url.setText(data.get("webdav_url", ""))
                self.line_webdav_url.blockSignals(False)

                self.line_webdav_login.blockSignals(True)
                self.line_webdav_login.setText(data.get("webdav_login", ""))
                self.line_webdav_login.blockSignals(False)

                self.line_webdav_pass.blockSignals(True)
                self.line_webdav_pass.setText(data.get("webdav_pass", ""))
                self.line_webdav_pass.blockSignals(False)
                
                # Обновляем видимость блоков при загрузке
                saved_cloud_idx = data.get("cloud_type_idx", 0)
                self.combo_cloud.setCurrentIndex(saved_cloud_idx)
                
                self.supabase_container.setVisible(saved_cloud_idx == 1)
                self.webdav_container.setVisible(saved_cloud_idx == 2)
                
                show_actions = saved_cloud_idx > 0
                self.backup_actions_widget.setVisible(show_actions)

            if hasattr(self, 'combo_tz'): self.combo_tz.blockSignals(False)
            if hasattr(self, 'combo_sound'): self.combo_sound.blockSignals(False)
            if hasattr(self, 'combo_theme'): self.combo_theme.blockSignals(False)
            if hasattr(self, 'combo_athena_profile'): self.combo_athena_profile.blockSignals(False)
            if hasattr(self, 'combo_cloud'): self.combo_cloud.blockSignals(False)
            if hasattr(self, 'combo_tasktimer_cloud_provider'): self.combo_tasktimer_cloud_provider.blockSignals(False)
            if hasattr(self, 'cb_exit_warning'): self.cb_exit_warning.blockSignals(False)
            if hasattr(self, "refresh_tasktimer_cloud_ui"): self.refresh_tasktimer_cloud_ui()
            
            is_custom = (getattr(main_win, 'sound_type', 'system') == "custom")
            if hasattr(self, 'line_sound_path'): self.line_sound_path.setEnabled(is_custom)
            if hasattr(self, 'btn_browse_sound'): self.btn_browse_sound.setEnabled(is_custom)
            
            if hasattr(self, 'slider_volume'):
                self.slider_volume.blockSignals(True)
                vol = data.get("volume_level", 100)
                self.slider_volume.setValue(vol)
                self.lbl_volume.setText(f"Громкость: {vol}%")
                self.slider_volume.blockSignals(False)
            
            if hasattr(self, 'slider_volume'):
                self.slider_volume.blockSignals(True)
                vol = data.get("volume_level", 100)
                self.slider_volume.setValue(vol)
                self.lbl_volume.setText(f"Громкость: {vol}%")
                self.slider_volume.blockSignals(False)

            # === СИНХРОНИЗАЦИЯ ЧЕКБОКСА БЕТА-ВЕРСИЙ ===
            if hasattr(self, 'cb_beta_channel'):
                self.cb_beta_channel.blockSignals(True)
                self.cb_beta_channel.setChecked(data.get("beta_channel", False))
                self.cb_beta_channel.blockSignals(False)
            # ==========================================

        except Exception as e:
            from tabs.logger import log
            log.error(f"Ошибка применения настроек к панели: {e}")
            
    def apply_theme(self, palette):
        bg = palette.get("menu_bg", "#1A1A1A")
        panel = palette.get("panel_bg", "#202020")
        input_bg = palette.get("input_bg", "#121212")
        fg = palette.get("menu_fg", "#FFFFFF")
        muted = palette.get("history_fg", "#AAAAAA")
        border = palette.get("border", "#444444")
        border_strong = palette.get("border_strong", "#666666")
        accent = palette.get("in_progress", "#3498DB")
        hover = palette.get("hover_bg", "#303030")
        pressed = palette.get("pressed_bg", "#3A3A3A")
        selected = palette.get("menu_sel", "#303030")
        success = palette.get("success", "#22C55E")
        danger = palette.get("danger", "#EF4444")

        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)

        self.setStyleSheet(f"""
            SettingsPanelWidget {{
                background: {bg};
                color: {fg};
            }}

            QLabel {{
                color: {fg};
                background: transparent;
            }}

            QLabel#sub_label {{
                color: {muted};
            }}
            
            QLabel#settingsSection {{color: {accent}; background: transparent; padding: 8px 0 3px 0; border-bottom: 1px solid {border};}}

            QCheckBox {{
                color: {fg};
                background: transparent;
            }}

            QCheckBox::indicator {{
                width: 18px;
                height: 18px;
                border: 2px solid {border};
                border-radius: 4px;
                background: transparent;
            }}

            QCheckBox::indicator:hover {{
                border-color: {accent};
            }}

            QCheckBox::indicator:checked {{
                background: {accent};
                border-color: {accent};
            }}

            QComboBox,
            QLineEdit {{
                background: {input_bg};
                color: {fg};
                border: 1px solid {border};
                border-radius: 7px;
                padding: 7px 9px;
            }}

            QComboBox:hover,
            QLineEdit:hover {{
                border-color: {border_strong};
            }}

            QComboBox:focus,
            QLineEdit:focus {{
                border-color: {accent};
            }}

            QComboBox:disabled,
            QLineEdit:disabled {{
                background: {palette.get("disabled_bg", input_bg)};
                color: {palette.get("disabled_fg", muted)};
                border-color: {palette.get("disabled_border", border)};
            }}

            QComboBox QAbstractItemView {{
                background: {panel};
                color: {fg};
                border: 1px solid {border};
                selection-background-color: {selected};
                selection-color: {fg};
                outline: none;
            }}

            QPushButton {{
                background: {panel};
                color: {fg};
                border: 1px solid {border};
                border-radius: 7px;
                padding: 7px 11px;
            }}

            QPushButton:hover {{
                background: {hover};
                border-color: {accent};
            }}

            QPushButton:pressed {{
                background: {pressed};
                border-color: {border_strong};
            }}

            QPushButton:disabled {{
                background: {palette.get("disabled_bg", bg)};
                color: {palette.get("disabled_fg", muted)};
                border-color: {palette.get("disabled_border", border)};
            }}

            QPushButton#success_btn {{
                color: {success};
                border-color: {success};
            }}

            QPushButton#danger_btn {{
                color: {danger};
                border-color: {danger};
            }}

            QPushButton#primary_btn {{
                background: {accent};
                color: {palette.get("text_on_accent", "#FFFFFF")};
                border-color: {accent};
                font-weight: bold;
            }}

            QPushButton#primary_btn:hover {{
                background: {selected};
                color: {accent};
                border-color: {accent};
            }}

            QSlider::groove:horizontal {{
                height: 6px;
                background: {border};
                border-radius: 3px;
            }}

            QSlider::handle:horizontal {{
                width: 16px;
                margin: -5px 0;
                background: {accent};
                border-radius: 8px;
            }}

            QFrame {{
                color: {border};
            }}
        """)
        for label in self.findChildren(QLabel):
            if label.objectName() == "sub_label":
                label.setStyleSheet(f"color: {muted}; background: transparent;")
            else:
                label.setStyleSheet(f"color: {fg}; background: transparent; font-size: 11px;")