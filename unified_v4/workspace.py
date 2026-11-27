"""Unified TaskTimer V4 shell: one approved title bar and one approved rail.

Personal notes, main workspace, archive, calendar and analytics use TEST services;
Settings is isolated in TEST; the embedded Athena shares Хрона TEST history.
No production TaskTimer modules are modified by the visual shell patch.
"""
from __future__ import annotations

from unified_v4.runtime import dev_root_allowed

from PyQt6.QtCore import Qt, QEvent, QPoint
from PyQt6.QtGui import QKeySequence, QShortcut
from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QStackedWidget,
    QSizeGrip,
)

from visual_prototype_v4.live_integration import LiveWorkspaceV4
from .calendar_live_integration import CalendarLiveV4
from .analytics_live_integration import AnalyticsLiveV4
# Keep the independent settings preview unchanged; the integrated TEST screen
# adds only a small entry for the approved Bug Report visual dialog.
from .settings_live_integration import SettingsLiveV4
from visual_archive_v4.window import ArchiveV4Window
from visual_athena_v4.window import AthenaV4Window
from .personal_notes_integration import PersonalNotesUnifiedV4
from .archive_live_integration import load_test_archive_records
from visual_calendar_v4.theme import STYLE as CALENDAR_STYLE
from visual_athena_v4.theme import STYLE as ATHENA_STYLE
from .embedded_theme import ATHENA_UNIFIED_OVERRIDES
from .task_card_context import task_index_at_point
from .profile_mode import working, ui_text

ROUTES = ('home', 'notes', 'calendar', 'analytics', 'archive', 'settings', 'athena')
NAV_ROUTES = ('home', 'notes', 'analytics', 'calendar', 'archive', 'athena', 'settings')
NAV_LABELS = (
    'Рабочая область', 'Личные заметки', 'Аналитика', 'Календарь',
    'Архив', 'Хрона', 'Настройки',
)


class UnifiedWorkspaceV4(QWidget):
    """One host, one chrome, seven pages, one controller/timer."""

    # The existing TaskTimer host expects this contract for its add/edit flows.
    # New V4 task form; it retains the legacy BaseTaskDialog data contract.
    from .modals import V4TaskDialog
    dialog_class = V4TaskDialog

    def __init__(self, task_repo, controller, main_win):
        super().__init__(main_win)
        self.task_repo = task_repo
        self.controller = controller
        self.main_win = main_win
        main_win._v4_crystal_workspace = self  # TEST tray callbacks, not a QWidget parent
        main_win.installEventFilter(self)   # Flush notes before close/tray.
        self._route = 'home'
        self.setObjectName('unifiedV4')
        self.setMinimumSize(0, 0)
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        # A selector scoped to this host: never paint the nested approved pages.
        self.setStyleSheet(
            'QWidget#unifiedV4 {background:#0B0D12;'
            'border:1px solid #78503C;border-radius:14px;}'
        )

        # Construct LIVE home before extracting the exact approved painter
        # components. Other screens are still entirely independent.
        self.screens = {
            'home': LiveWorkspaceV4(task_repo, controller, main_win),
            'notes': PersonalNotesUnifiedV4(controller),
            'calendar': CalendarLiveV4(task_repo, main_win),
            'analytics': AnalyticsLiveV4(task_repo, main_win),
            'archive': ArchiveV4Window('compact'),
            'settings': SettingsLiveV4(main_win),
            'athena': AthenaV4Window('compact'),
        }
        # Never expose standalone sample rows inside the integrated TEST host.
        self.screens['archive'].set_live_records((), profile='WORK' if working() else 'TEST')
        self.screens['calendar'].task_requested.connect(self._open_calendar_task)
        home = self.screens['home']
        self.titlebar = home.top
        self.rail = home.rail

        # Move the REAL main-screen components into the shell. Creating another
        # approximation of the rail is deliberately avoided.
        home.layout_root.removeWidget(self.titlebar)
        home.layout_main.removeWidget(self.rail)
        home.layout_root.setContentsMargins(0, 0, 0, 0)
        home.layout_root.setSpacing(0)
        home.layout_main.setContentsMargins(0, 0, 0, 0)
        self.rail.choose = self._navigate_from_index
        self.titlebar.live_mode = True
        self.titlebar.on_mini_player = self.launch_mini_player
        from .application_clock import ApplicationClock
        self.titlebar.application_clock = ApplicationClock(self.titlebar,main_win)

        outer = QVBoxLayout(self)
        outer.setContentsMargins(5, 5, 5, 5)
        outer.setSpacing(6)
        outer.addWidget(self.titlebar)
        center = QHBoxLayout()
        center.setContentsMargins(6, 0, 6, 0)
        center.setSpacing(8)
        center.addWidget(self.rail)
        self.stack = QStackedWidget(self)
        self.stack.setObjectName('unifiedV4Screens')
        center.addWidget(self.stack, 1)
        outer.addLayout(center, 1)

        # The main painter's approved geometry is based on the whole window
        # width, not the child page width after removing the rail. Recompute
        # from the host width, preventing the inspector from disappearing at
        # the approved 1100x720 compact size.
        home.adjust_geometry = self._sync_home_geometry

        for route in ROUTES:
            page = self.screens[route]
            page.setWindowFlags(Qt.WindowType.Widget)
            page.setMinimumSize(0, 0)
            self.stack.addWidget(page)
            if route != 'home':
                self._embed_demo_page(route, page)
            self._disable_child_window_shortcuts(page)
            grip = getattr(page, 'grip', None) or getattr(page, 'resize_grip', None)
            if grip is not None:
                grip.hide()

        self.stack.setCurrentWidget(home)
        self._install_main_athena_route()
        # TEST-only entry to the approved standalone Athena history preview.
        from .athena_history_integration import install_athena_history_entry
        install_athena_history_entry(self.screens['athena'], main_win)
        from .athena_shared_conversation import AthenaSharedConversation
        shared_athena = AthenaSharedConversation(main_win, task_repo)
        shared_athena.context_provider = self.get_current_task
        main_win._v4_athena_shared_conversation = shared_athena
        self.screens['athena'].attach_live_conversation(shared_athena)
        # Previously a demonstration history popup; now use the actual shared log.
        history_button = self.screens['athena']._history_preview_button
        history_button.clicked.disconnect()
        history_button.setText('Обновить общий диалог')
        history_button.setToolTip(ui_text('Перечитать общую историю Хроны из TEST-профиля'))
        history_button.clicked.connect(lambda _checked=False: shared_athena.reload())
        self._install_v4_secondary_menus()
        self._update_selected_rail()
        self._window_grip = QSizeGrip(self)
        self._window_grip.setFixedSize(16, 16)
        self._window_grip.setStyleSheet('background:transparent;')
        self._window_grip.raise_()

        self.controller = controller
        controller.operation_failed.connect(self._show_operation_error)
        self._shortcuts = []
        for seq, callback in (
            ('F11', self._toggle_max),
            ('Ctrl+Alt+Z', lambda: self._replay_change(False)),
            ('Ctrl+Alt+Y', lambda: self._replay_change(True)),
            ('Ctrl+Alt+Escape', shared_athena.cancel),
            ('Ctrl+Shift+C', self.launch_mini_player),
            ('Ctrl+1', lambda: self._resize_host(1100, 720)),
            ('Ctrl+2', lambda: self._resize_host(1672, 941)),
            ('Alt+1', lambda: self.open_route('home')),
            ('Alt+2', lambda: self.open_route('calendar')),
            ('Alt+3', lambda: self.open_route('analytics')),
            ('Alt+4', lambda: self.open_route('settings')),
            ('Alt+5', lambda: self.open_route('athena')),
            ('Alt+6', lambda: self.open_route('archive')),
            ('Alt+7', lambda: self.open_route('notes')),
        ):
            shortcut = QShortcut(QKeySequence(seq), main_win)
            shortcut.setContext(Qt.ShortcutContext.WindowShortcut)
            shortcut.activated.connect(callback)
            self._shortcuts.append(shortcut)

        self._sync_home_geometry()
        self._align_home_note_surface()

    def _show_operation_error(self, message):
        from .system_messages_integration import show_v4_warning
        show_v4_warning(self, 'Изменение не сохранено', message)

    def _replay_change(self, redo=False):
        if self.screens['home'].flush_notes() is False or self.screens['notes'].flush_pending() is False:
            self._show_operation_error('Сначала сохрани текущий текст; отмена остановлена.')
            return False
        result = self.controller.handle_redo() if redo else self.controller.handle_undo()
        if result:
            page = self.screens['notes']
            page.model.reload()
            if page.active_key is not None and page.model.get(page.active_key) is not None:
                page._loading_editor = True
                page.text_edit.setPlainText(page.model.get(page.active_key).content)
                page._loading_editor = False
        return result

    def _align_home_note_surface(self):
        """Match the live task editor to approved V4 graphite, not legacy black.

        Only the embedded LIVE home editor is touched. The standalone visual
        prototype and the independent personal-notes editor remain untouched.
        """
        editor = self.screens['home'].notes.text
        existing = editor.styleSheet()
        if 'background:#151922' in existing:
            editor.setStyleSheet(existing.replace('background:#151922', 'background:#1B1D26'))

    @staticmethod
    def _align_scroll_surface(scroll, color):
        """Paint scroller and its viewport/content, not the host's black base.

        The independent visual previews use transparent QScrollArea styles; in
        a nested QStackedWidget that exposes the host's deep black background.
        Use a *local* stylesheet so sibling cards and other routes are unchanged.
        """
        viewport = scroll.viewport()
        canvas = scroll.widget()
        viewport.setObjectName('v4EmbeddedScrollViewport')
        if canvas is not None:
            canvas.setObjectName('v4EmbeddedScrollCanvas')
        scroll.setStyleSheet(
            f'QScrollArea {{ background-color:{color}; border:0; }}'
            f' QWidget#v4EmbeddedScrollViewport {{ background-color:{color}; }}'
            f' QWidget#v4EmbeddedScrollCanvas {{ background-color:{color}; }}'
        )

    def _install_v4_secondary_menus(self):
        """Replace only popups, retaining the approved main V4 painter."""
        from .secondary_ui import make_v4_menu, V4_MENU_STYLE
        home = self.screens['home']
        old_action = home._action
        old_notes_action = home._notes_action

        def popup_position(menu, host):
            # The main actions bar is at the bottom of the compact window.
            # Open its menu above the ellipsis instead of at window centre.
            hint = menu.sizeHint()
            return host.mapToGlobal(QPoint(
                max(0, host.width() - hint.width()), -hint.height() - 6
            ))

        def task_action(index):
            if index != 4:
                return old_action(index)
            task = home._ensure_selected()
            menu = make_v4_menu(home.actions)
            edit = menu.addAction('Редактировать задачу')
            start = menu.addAction('Взять в работу')
            add = menu.addAction('Добавить пункт чек-листа')
            manage = menu.addAction('Управление чек-листом')
            manage.setEnabled(task is not None)
            crystal = menu.addAction('Открыть мини-плеер V4')
            start.setEnabled(task is not None and str(getattr(task, 'status', '')) != 'В работе')
            edit.setEnabled(task is not None)
            add.setEnabled(task is not None)
            menu.addSeparator()
            undo = menu.addAction('Отменить изменение · Ctrl+Alt+Z')
            redo = menu.addAction('Повторить изменение · Ctrl+Alt+Y')
            available = self.controller.db_manager.journal.available()
            undo.setEnabled(available['undo'])
            redo.setEnabled(available['redo'])
            chosen = menu.exec(popup_position(menu, home.actions))
            if chosen is edit:
                home._edit_task()
            elif chosen is start:
                home._timer_action(0)
            elif chosen is add:
                home._add_check()
            elif chosen is manage:
                home._manage_checklist()
            elif chosen is crystal:
                self.launch_mini_player()
            elif chosen is undo:
                self._replay_change(False)
            elif chosen is redo:
                self._replay_change(True)

        def notes_action(index):
            if index != 2:
                return old_notes_action(index)
            editor = home.notes.text
            menu = make_v4_menu(editor)
            bold = menu.addAction('Полужирный (Ctrl+B)')
            italic = menu.addAction('Курсив (Ctrl+I)')
            underline = menu.addAction('Подчёркнутый (Ctrl+U)')
            menu.addSeparator()
            select_all = menu.addAction('Выделить всё')
            picked = menu.exec(editor.mapToGlobal(QPoint(
                max(0, editor.width() - menu.sizeHint().width()), 3
            )))
            if picked is bold:
                editor.setFontWeight(700)
            elif picked is italic:
                editor.setFontItalic(not editor.fontItalic())
            elif picked is underline:
                editor.setFontUnderline(not editor.fontUnderline())
            elif picked is select_all:
                editor.selectAll()
            editor.setFocus()

        def editor_context_menu(point):
            # Qt's standard edit menu retains Undo/Redo/Cut/Copy/Paste, only
            # its presentation changes. Do not replace editing behaviour.
            editor = home.notes.text
            menu = editor.createStandardContextMenu()
            menu.setStyleSheet(V4_MENU_STYLE)
            menu.exec(editor.mapToGlobal(point))
            menu.deleteLater()

        def sidebar_context_menu(point):
            # The task list is custom-painted, not a QListWidget. Find the
            # exact displayed task under the pointer, accounting for filters,
            # card height and current scroll offset. Do not show a menu in gaps.
            sidebar = home.sidebar
            index = task_index_at_point(sidebar, point)
            if index is None:
                return
            if home.select_task(index) is False:
                return
            task = home._ensure_selected()
            if task is None:
                return
            selected_id = str(task.id)
            menu = make_v4_menu(sidebar)
            commands = {}
            color_actions = {}

            def add(text, command):
                action = menu.addAction(text)
                commands[action] = command
                return action

            status = str(getattr(task, 'status', '') or '')
            if status in ('Ожидание', 'Время вышло'):
                add('Взять в работу', 'start')
                add('Завершить (в архив)', 'complete')
                menu.addSeparator()
            elif status == 'В работе':
                add('Успешно завершить этап', 'success')
                add('Перенести срок', 'reschedule')
                add('Завершить (в архив)', 'complete')
                menu.addSeparator()

            add('Открыть мини-плеер V4', 'crystal')
            add('Редактировать задачу', 'edit')
            add('Добавить пункт чек-листа', 'checklist')
            add('Управление чек-листом', 'checklist_manage')
            menu.addSeparator()

            from tabs.themes import get_tag_colors
            from tabs.events import events
            colors = menu.addMenu('Цвет тега')
            colors.setStyleSheet(V4_MENU_STYLE)
            for color_name, color_hex in get_tag_colors().items():
                a = colors.addAction(color_name)
                color_actions[a] = color_hex
            menu.addSeparator()

            add('Сделать скриншот', 'screenshot')
            folder = add('Открыть папку скриншотов', 'folder')
            from pathlib import Path
            folder_path = getattr(self.main_win, 'screenshots_dir', None)
            folder.setEnabled(bool(folder_path and Path(folder_path).is_dir()))
            from visual_prototype_v4.live_adapter import screenshot_paths
            screen_files = screenshot_paths(task)
            last_file = screen_files[-1] if screen_files else None
            open_last = add('Открыть последний скриншот', 'last_screenshot')
            open_last.setEnabled(bool(last_file and Path(last_file).is_file()))
            menu.addSeparator()
            add('Удалить задачу', 'delete')
            menu.addSeparator()
            available = self.controller.db_manager.journal.available()
            undo_action = add('Отменить изменение  ·  Ctrl+Alt+Z', 'undo')
            redo_action = add('Повторить изменение  ·  Ctrl+Alt+Y', 'redo')
            undo_action.setEnabled(available['undo'])
            redo_action.setEnabled(available['redo'])

            chosen = menu.exec(sidebar.mapToGlobal(point))
            if chosen is None:
                return
            # A modal menu runs a nested event loop; the task might have been
            # deleted by another event. Never perform a different task's action.
            current = home.task_repo.get_by_id(selected_id)
            if current is None:
                return
            if str(home._task_id) != selected_id:
                idx = next((i for i, view in enumerate(sidebar.tasks)
                            if view.id == selected_id), None)
                if idx is None:
                    return
                home.select_task(idx)
            if chosen in color_actions:
                events.action_change_color.emit(selected_id, color_actions[chosen])
                return
            command = commands.get(chosen)
            if command == 'undo':
                self._replay_change(False)
            elif command == 'redo':
                self._replay_change(True)
            elif command == 'crystal':
                self.launch_mini_player()
            elif command == 'start':
                events.action_start_work.emit(current)
            elif command == 'success':
                home._confirm_success(current)
            elif command == 'reschedule':
                events.action_reschedule_task.emit(current)
            elif command == 'complete':
                home._confirm_complete(current)
            elif command == 'edit':
                home._edit_task()
            elif command == 'checklist':
                home._add_check()
            elif command == 'checklist_manage':
                home._manage_checklist()
            elif command == 'screenshot':
                events.action_screenshot.emit(current)
            elif command in ('folder', 'last_screenshot'):
                from PyQt6.QtCore import QUrl
                from PyQt6.QtGui import QDesktopServices
                path = folder_path if command == 'folder' else last_file
                if path and Path(path).exists():
                    QDesktopServices.openUrl(QUrl.fromLocalFile(str(path)))
            elif command == 'delete':
                # Delete is destructive: require a separate affirmative V4
                # dialog. No task is removed when cancelled or closed with X.
                from PyQt6.QtWidgets import QDialog, QHBoxLayout
                from .modals import setup_modal, card, label, action
                dialog = QDialog(self.main_win)
                content = setup_modal(dialog, 'Удаление задачи', 'file', 420, 218)
                panel = card(content, info=True, pad=12)
                heading = label('Удалить выбранную задачу?', 'v4Strong')
                panel.addWidget(heading)
                message = label(
                    ui_text('Задача будет удалена из тестовой базы. '
                    'Удаление можно отменить через меню «Отменить изменение» или Ctrl+Alt+Z.'), 'v4Hint'
                )
                message.setWordWrap(True)
                panel.addWidget(message)
                buttons = QHBoxLayout()
                buttons.setSpacing(8)
                buttons.addWidget(action('Отмена', dialog.reject))
                buttons.addWidget(action('Удалить', dialog.accept, 'v4Primary'))
                content.addLayout(buttons)
                if dialog.exec() == QDialog.DialogCode.Accepted:
                    # Recheck after confirmation: dialog can process events.
                    confirmed = home.task_repo.get_by_id(selected_id)
                    if confirmed is not None:
                        events.action_delete_task.emit(confirmed)

        home.sidebar.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        home.sidebar.customContextMenuRequested.connect(sidebar_context_menu)
        home.actions.on_action = task_action
        home.notes.on_format = notes_action
        home.notes.text.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        home.notes.text.customContextMenuRequested.connect(editor_context_menu)

    @staticmethod
    def _disable_child_window_shortcuts(page):
        """The unified host owns window size and maximize keyboard actions."""
        for shortcut in page.findChildren(QShortcut):
            if shortcut.key().toString() in ('F11', 'Ctrl+1', 'Ctrl+2'):
                shortcut.setEnabled(False)

    def _embed_demo_page(self, route, page):
        """Remove duplicate chrome; keep the page-specific content as-is."""
        page.titlebar.hide()
        if route != 'notes':
            old_rail = page.nav if route == 'analytics' else page.rail
            old_rail.hide()
        # These independently created windows already own inner layouts.
        # Hiding both widgets frees their space without rewriting the layout.
        # Calendar's standalone launcher applies STYLE to QApplication; the
        # unified launcher does not. Scope the exact same QSS to this page.
        if route == 'calendar':
            page.setStyleSheet(CALENDAR_STYLE)
            # The independent calendar paints a gradient on its day inspector.
            # In the embedded host, a separate dark scroll viewport made a
            # visible black rectangular patch. Give the entire selected-day
            # panel and its scrolling canvas one matching graphite surface.
            page.detail.setStyleSheet(
                'QFrame#detail { background:#20222B; border:1px solid #3C3944; '
                'border-radius:12px; }'
            )
            self._align_scroll_surface(page.detail.scroll, '#20222B')
        elif route == 'settings':
            # The lower empty part of Settings exposed the old black base.
            self._align_scroll_surface(page.scroller, '#1B1D26')
        elif route == 'athena':
            # Keep violet for the assistant, but use the shared graphite for
            # large surfaces and keep the purple accents localized.
            page.setStyleSheet(ATHENA_STYLE + '\n' + ATHENA_UNIFIED_OVERRIDES)
        # Hidden titlebars must never control the host. The shared titlebar
        # from the main screen is the sole owner of window operations.

    def _sync_home_geometry(self):
        """Keep the original approved compact layout at 1100x720."""
        if not hasattr(self, 'screens'):
            return
        home = self.screens['home']
        w = max(1, self.main_win.width())
        rail_width = 76 if w >= 1400 else 60 if w >= 1040 else 53
        sidebar_width = 406 if w >= 1450 else 292 if w >= 1180 else 264 if w >= 1000 else 216
        self.rail.setFixedWidth(rail_width)
        home.sidebar.setFixedWidth(sidebar_width)
        available = w - 10 - 12 - rail_width - sidebar_width - 24
        if available < 525:
            home.sidebar.hide()
            available += sidebar_width + 8
        else:
            home.sidebar.show()
        home.header.setFixedHeight(164 if w >= 1320 else 140)
        home.athena.setFixedHeight(151 if w >= 1450 else 87)
        home.actions.setFixedHeight(66 if w >= 1450 else 54)
        show_inspector = home.inspector_requested and available >= 670
        home.inspector.setVisible(show_inspector)
        if show_inspector:
            home.inspector.setFixedWidth(min(530, max(255, int(available * .46))))
        home.update()

    def _navigate_from_index(self, index):
        if not 0 <= index < len(NAV_ROUTES):
            return
        route = NAV_ROUTES[index]
        self.open_route(route)

    def _install_main_athena_route(self):
        home = self.screens['home']
        home.athena.on_query = self._open_athena_draft
        try:
            home.athena.query.returnPressed.disconnect()
        except (TypeError, RuntimeError):
            pass
        home.athena.query.returnPressed.connect(
            lambda: self._open_athena_draft(home.athena.query.text())
        )
        home.athena.query.setToolTip(
            'Открыть общий локальный диалог Хроны V4.'
        )

    def _open_athena_draft(self, prompt=''):
        prompt = (prompt or '').strip()
        if self.open_route('athena') is False:
            return False
        if prompt:
            self.screens['athena']._set_prompt(prompt)
            self.screens['home'].athena.query.clear()

    def _open_calendar_task(self, task_id):
        """Open the exact active task from the calendar without changing its data."""
        if self.open_route('home') is False:
            return False
        home = self.screens['home']
        for index, view in enumerate(home.sidebar.tasks):
            if str(getattr(view, 'id', '')) == str(task_id):
                home.select_task(index)
                break

    def open_route(self, route):
        if route not in self.screens:
            raise ValueError(f'Unsupported V4 route: {route}')
        if route != self._route:
            if self._route == 'home':
                saved = self.screens['home'].flush_notes()
            elif self._route == 'notes':
                saved = self.screens['notes'].flush_pending()
            else:
                saved = True
            if saved is False:
                self._show_operation_error('Не удалось сохранить текст. Повтори сохранение перед переходом.')
                return False
        if route == 'archive':
            # Load and validate before switching the visible page.
            self.screens['archive'].set_live_records(
                load_test_archive_records(self.main_win, self.task_repo),
                profile='WORK' if working() else 'TEST'
            )
        self._route = route
        self.stack.setCurrentWidget(self.screens[route])
        if route == 'athena':
            self.screens['athena'].refresh_live_history()
        if route == 'analytics':
            self.screens['analytics'].refresh_live_data()
        if route == 'settings':
            self.screens['settings'].refresh_live_settings()
        if route == 'calendar':
            # Re-enter on the actual current month, not the last browsed day.
            self.screens['calendar'].refresh_live_data(return_to_today=True)
        if route == 'home':
            self.screens['home'].refresh_data()
            self._sync_home_geometry()
        self._update_selected_rail()
        return True

    def _update_selected_rail(self):
        # There is exactly ONE visible rail, the approved main painter.
        self.rail.active = {
            'home': 0, 'notes': 1, 'analytics': 2, 'calendar': 3,
            'archive': 4, 'athena': 5, 'settings': 6,
        }[self._route]
        self.rail.update()

    def _toggle_max(self):
        self.main_win.showNormal() if self.main_win.isMaximized() else self.main_win.showMaximized()

    def _resize_host(self, width, height):
        self.main_win.showNormal()
        self.main_win.resize(width, height)

    def open_crystal(self):
        """Show an independent Crystal even while the TEST host is hidden."""
        from pathlib import Path
        from unified_v4.profile_mode import working,check_host
        if working():check_host(self.main_win)
        if not working() and (not dev_root_allowed(Path(__file__).resolve().parents[1])
                or not getattr(self.main_win, 'is_test_mode', False)
                or Path(getattr(self.main_win, 'app_dir', '')).resolve().name != 'TaskTimer_TestSandbox'):
            raise RuntimeError('Crystal V4 blocked: only isolated TaskTimer-4-DEV TEST host permitted')
        widget = getattr(self.main_win, '_crystal_v4_live', None)
        if widget is None:
            from mini_players_v4.crystal_live import CrystalLiveV4
            # No QWidget parent. The host retains a Python reference, not a Qt parent.
            widget = CrystalLiveV4(self.screens['home'], self.main_win)
            self.main_win._crystal_v4_live = widget
            from PyQt6.QtWidgets import QApplication
            QApplication.instance().aboutToQuit.connect(widget.save_state)
        widget.refresh_live()
        widget.show()
        widget.raise_()
        return widget

    def launch_mini_player(self):
        """One user-facing entry: selected skin opens, main window hides to tray."""
        from pathlib import Path
        from PyQt6.QtWidgets import QSystemTrayIcon, QMessageBox
        from .settings_live_access import (read_test_settings, check_test_settings_access, SettingsAccessError)
        if self.screens['home'].flush_notes() is False or self.screens['notes'].flush_pending() is False:
            self._show_operation_error('Сначала сохрани текущий текст; запуск мини-плеера остановлен.')
            return None
        check_test_settings_access(self.main_win)
        tray = getattr(self.main_win, 'tray_icon', None)
        if (not QSystemTrayIcon.isSystemTrayAvailable()
                or tray is None or not tray.isVisible()):
            QMessageBox.warning(self.main_win, 'Мини-плеер V4',
                'Системный трей недоступен. Основное окно останется открытым.')
            return None
        try:
            choice = read_test_settings(self.main_win).get('v4_mini_player_kind', 'crystal')
        except (SettingsAccessError, ValueError, OSError) as exc:
            QMessageBox.warning(self.main_win, 'Мини-плеер V4', f'Не удалось прочитать TEST-настройки: {exc}')
            return None
        if choice == 'crystal':
            widget = self.open_crystal()
            other = getattr(self.main_win, '_athena_v4_mini_live', None)
        elif choice == 'athena':
            widget = self.open_athena_mini()
            other = getattr(self.main_win, '_crystal_v4_live', None)
        else:
            QMessageBox.warning(self.main_win, 'Мини-плеер V4', 'Неизвестный вид мини-плеера')
            return None
        # One chosen visual style. Never leave the previous skin floating.
        if other is not None and other.isVisible():
            # Switching skins is NOT a user close: keep the main window hidden.
            other._mini_switch_in_progress = True
            try:
                other.close()
            finally:
                other._mini_switch_in_progress = False
        # Hide only AFTER the independent window has been created and shown.
        widget.hide_main()
        return widget

    def open_athena_mini(self):
        """Independent artwork-preserving live task status for Хрона."""
        widget = getattr(self.main_win, '_athena_v4_mini_live', None)
        if widget is None:
            from mini_players_v4.athena_live_status import AthenaTaskStatusV4
            widget = AthenaTaskStatusV4(self.screens['home'], self.main_win)
            self.main_win._athena_v4_mini_live = widget
        widget.refresh_shared_history()
        widget.refresh_live()
        widget.show()
        widget.raise_()
        return widget

    def crystal_to_background(self):
        """Explicit one-click workflow: leave Crystal visible, hide the host."""
        return self.launch_mini_player()

    def get_current_task(self):
        return self.screens['home'].get_current_task()

    def refresh_data(self):
        self.screens['home'].refresh_data()

    def resizeEvent(self, event):
        super().resizeEvent(event)
        if hasattr(self, 'rail'):
            self._sync_home_geometry()
        if hasattr(self, '_window_grip'):
            self._window_grip.move(max(0, self.width()-19), max(0, self.height()-19))
            self._window_grip.raise_()

    def eventFilter(self, obj, event):
        if obj is self.main_win and event.type() == QEvent.Type.Close:
            if hasattr(self, 'screens'):
                if self.screens['home'].flush_notes() is False or self.screens['notes'].flush_pending() is False:
                    event.ignore()
                    return True
        return super().eventFilter(obj, event)

    def closeEvent(self, event):
        if self.screens['home'].flush_notes() is False or self.screens['notes'].flush_pending() is False:
            event.ignore()
            return
        super().closeEvent(event)
