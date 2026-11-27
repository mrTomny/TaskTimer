"""Crystal Mini V4 live TEST shell, rendered over UNMODIFIED approved artwork.

No independent task/timer service is created. TEST host supplies the selected
Task from its repository. The existing GlobalEventBus supplies view updates,
and existing HOME actions perform state changes with their existing confirms.
The embedded sample text in the approved artwork is masked before displaying
truthful live fields. This is intentionally an interim UI integration pass.
"""
from __future__ import annotations

from unified_v4.runtime import dev_root_allowed
from pathlib import Path
from PyQt6.QtCore import Qt, QRectF, QPoint
from PyQt6.QtWidgets import QSystemTrayIcon
from PyQt6.QtGui import QColor, QFont, QPainter, QPen, QPixmap, QLinearGradient
from PyQt6.QtWidgets import QMenu, QMessageBox, QToolTip, QPushButton
from mini_players_v4.crystal_reference import CrystalApprovedReferenceV4
from mini_players_v4.crystal_live_model import display_for_task
from mini_players_v4.crystal_background_state import read_crystal_state, write_crystal_state, valid_task_id
from tabs.events import events
from mini_players_v4.task_focus import select_focus_task
from mini_players_v4.mini_close_lifecycle import return_main_on_mini_close


class CrystalLiveV4(CrystalApprovedReferenceV4):
    def __init__(self, home, host, parent=None):
        # ``parent`` is kept only to tolerate old callers; NO QWidget parent may
        # be assigned: hiding a QWidget parent hides its Qt.Tool children.
        profile = Path(getattr(host, 'app_dir', '')).resolve()
        from unified_v4.profile_mode import working,check_host
        if working():check_host(host)
        if not working() and (not dev_root_allowed(Path(__file__).resolve().parents[1])
                or not getattr(host, 'is_test_mode', False)
                or profile.name != 'TaskTimer_TestSandbox'):
            raise RuntimeError('Crystal live is allowed only in the isolated TEST host')
        super().__init__(compact=True)  # parentless, genuinely top-level Qt.Tool
        # Derived display backdrops contain ONLY the original approved artwork
        # with baked-in demo data removed. The two approved reference PNGs stay
        # byte-for-byte unchanged and are still used for the art review mode.
        backdrop_dir = Path(__file__).resolve().parent / 'assets'
        self._live_compact_backdrop = QPixmap(str(backdrop_dir / 'crystal_live_compact_backdrop.png'))
        self._live_expanded_backdrop = QPixmap(str(backdrop_dir / 'crystal_live_expanded_backdrop.png'))
        if (self._live_compact_backdrop.isNull()
                or self._live_expanded_backdrop.isNull()
                or self._live_compact_backdrop.size() != self._compact_art.size()
                or self._live_expanded_backdrop.size() != self._expanded_art.size()):
            raise RuntimeError('Crystal V4 live backdrops are missing or have invalid dimensions')
        self._home = home  # services owned by TaskTimer, not by this window
        self._host = host
        self._task_repo = home.task_repo
        self._selected_task_id = None
        self._manual_pin = False  # default: automatic active/nearest task
        self._mini_active_in_background = False
        self._mini_switch_in_progress = False
        self._opacity = 1.0
        self._state_file = profile / 'mini_players_v4' / 'crystal_window.json'
        from unified_v4.profile_mode import ui_text
        self.setWindowTitle(ui_text('Кристалл V4 — тестовые задачи (фон)'))
        self.setToolTip('Правый щелчок: выбрать задачу, действия, скрыть TaskTimer.')
        state = read_crystal_state(self._state_file)
        self._selected_task_id = valid_task_id(state.get('task_id'))
        # Previous task IDs do not override the new automatic priority on launch.
        self._manual_pin = False
        if self._selected_task_id is None:
            current = home.get_current_task()
            self._selected_task_id = valid_task_id(getattr(current, 'id', None))
        if self._selected_task_id is None:
            active = self._task_repo.get_all()
            self._selected_task_id = valid_task_id(active[0].id) if active else None
        self.set_scale(state['scale'])
        if not state['compact']:
            self._set_mode(False)
        self._pinned = bool(state['pinned'])
        if self._pinned:
            self.setWindowFlag(Qt.WindowType.WindowStaysOnTopHint, True)
        self._opacity = state['opacity']
        self.setWindowOpacity(self._opacity)
        self._restore_position(state.get('position'))
        # Expanded art already has an X; compact Crystal has none. Do not edit
        # the accepted PNGs: a real invisible hit target in expanded view and
        # one small close button in compact view suffice.
        self._mini_close_button = QPushButton(self)
        self._mini_close_button.setObjectName('crystalMiniV4Close')
        self._mini_close_button.setToolTip('Закрыть мини-плеер и открыть TaskTimer')
        self._mini_close_button.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self._mini_close_button.setCursor(Qt.CursorShape.PointingHandCursor)
        self._mini_close_button.clicked.connect(self.close)
        self._transport_buttons = {}
        for key,tip,callback in (
            ('compact','Пауза / продолжить отсчёт',self._toggle_selected),
            ('stop','Приостановить отсчёт',self._pause_selected),
            ('toggle','Пауза / продолжить отсчёт',self._toggle_selected),
            ('next','Следующая задача в фокусе',self._next_task),
            ('add','Создать задачу в TaskTimer',self._add_task),
            ('open','Открыть TaskTimer',self.open_main)):
            button=QPushButton(self);button.setText('');button.setToolTip(tip)
            button.setAccessibleName(tip);button.setFocusPolicy(Qt.FocusPolicy.NoFocus)
            button.setCursor(Qt.CursorShape.PointingHandCursor)
            button.setStyleSheet('QPushButton {background:transparent;border:none;}')
            button.clicked.connect(callback);self._transport_buttons[key]=button
        self._layout_close_button()
        self._layout_controls()
        # The controller's tick persists in the background even while the
        # main GUI is hidden. No new thread, timer or repository is created.
        events.timer_tick.connect(self.refresh_live)
        events.task_updated.connect(self.refresh_live)
        events.data_changed.connect(self.refresh_live)
        self.refresh_live()

    def _layout_controls(self):
        if not hasattr(self,'_transport_buttons'):return
        task=self._current_task()
        rects={'compact':(80,82,72,78)} if self._compact else {
            'stop':(52,162,46,47),'toggle':(102,162,49,47),
            'next':(157,162,48,47),'add':(212,162,50,47),'open':(306,162,199,47)}
        for key,button in self._transport_buttons.items():
            button.setVisible(key in rects)
            if key in rects:
                x,y,w,h=rects[key]
                button.setGeometry(round(x*self._scale),round(y*self._scale),round(w*self._scale),round(h*self._scale))
                button.setEnabled(key in ('add','open') or task is not None)
                if key=='stop':button.setEnabled(task is not None and task.status=='В работе')
                button.raise_()
        if hasattr(self,'_mini_close_button'):self._mini_close_button.raise_()

    def _pause_selected(self):
        task=self._current_task()
        if task is not None and task.status=='В работе':
            self.select_task_by_id(str(task.id))
            events.action_pause_task.emit(task)
            self.refresh_live()

    def _toggle_selected(self):
        task=self._current_task()
        if task is None:return
        self.select_task_by_id(str(task.id))
        if task.status=='В работе':events.action_pause_task.emit(task)
        elif task.status in ('Ожидание','Время вышло','Пауза'):events.action_start_work.emit(task)
        self.refresh_live()

    def _next_task(self):
        tasks=sorted(self._task_repo.get_all(),key=lambda t:(t.deadline,t.id))
        current=self._current_task()
        if tasks:
            index=next((i for i,t in enumerate(tasks) if current is not None and t.id==current.id),-1)
            self.select_task_by_id(str(tasks[(index+1)%len(tasks)].id))

    def _add_task(self):
        self.open_main()
        self._home._add_task()

    def _restore_position(self, position):
        if position is None:
            return
        from PyQt6.QtGui import QGuiApplication
        desired = QPoint(position[0], position[1])
        # Avoid an offscreen window when a second monitor is disconnected.
        if any(screen.availableGeometry().contains(desired) for screen in QGuiApplication.screens()):
            self.move(desired)

    def _current_task(self):
        tasks = list(self._task_repo.get_all())
        if self._manual_pin and self._selected_task_id:
            pinned = next((task for task in tasks
                           if str(task.id) == self._selected_task_id), None)
            if pinned is not None:
                return pinned
            self._manual_pin = False
        return select_focus_task(tasks, getattr(self._host, 'tz_offset', 3))

    def _display(self):
        return display_for_task(self._current_task(), getattr(self._host, 'tz_offset', 3))

    def refresh_live(self, *_args):
        self._layout_controls()
        if not self.isHidden():
            self.update()

    def select_task_by_id(self, task_id):
        task_id = valid_task_id(task_id)
        if task_id and any(str(t.id) == task_id for t in self._task_repo.get_all()):
            self._selected_task_id = task_id
            self._manual_pin = True
            self.save_state()
            self.update()

    def use_auto_focus(self):
        self._manual_pin = False
        self._selected_task_id = None
        self.save_state()
        self.update()

    def _context_actions(self, global_pos):
        menu = QMenu(self)
        task = self._current_task()
        view = self._display()
        menu.addAction('Открыть основное окно TaskTimer', self.open_main)
        if self._tray_ready():
            menu.addAction('Скрыть главное окно (работать в фоне)', self.hide_main)
        menu.addSeparator()
        auto_action = menu.addAction('Авто: активная / ближайшая задача')
        auto_action.setCheckable(True)
        auto_action.setChecked(not self._manual_pin)
        auto_action.triggered.connect(lambda checked=False: self.use_auto_focus())
        task_menu = menu.addMenu('Показать другую задачу вручную')
        tasks = list(self._task_repo.get_all())
        if not tasks:
            action = task_menu.addAction('Нет активных задач')
            action.setEnabled(False)
        else:
            for item in tasks:
                label = (str(getattr(item, 'client', '') or '') + ' — '
                         + str(getattr(item, 'task', '') or 'Без названия')).strip(' —')
                entry = task_menu.addAction(label[:100])
                entry.setCheckable(True)
                entry.setChecked(str(item.id) == self._selected_task_id)
                entry.triggered.connect(lambda checked=False, task_id=str(item.id):
                                        self.select_task_by_id(task_id))
        if task is not None:
            menu.addSeparator()
            if view.status in ('Ожидание', 'Время вышло', 'Пауза'):
                menu.addAction('Взять в работу (подтвердить)',
                               lambda checked=False, tid=str(task.id): self._start_selected(tid))
            elif view.status == 'В работе':
                menu.addAction('Успешно завершить этап (подтвердить)',
                               lambda checked=False, tid=str(task.id): self._complete_selected(tid))
        menu.addSeparator()
        menu.addAction('Развёрнутый вид' if self._compact else 'Компактный вид', self._toggle_view)
        scales = menu.addMenu('Размер окна')
        from mini_players_v4.crystal_reference import AVAILABLE_SCALES
        for value in AVAILABLE_SCALES:
            action = scales.addAction(f'{round(value*100)}%')
            action.setCheckable(True)
            action.setChecked(self._scale == value)
            action.triggered.connect(lambda checked=False, v=value: self._change_scale(v))
        opacity_menu = menu.addMenu('Прозрачность')
        for percent in (75, 85, 95, 100):
            action = opacity_menu.addAction(f'{percent}%')
            action.setCheckable(True)
            action.setChecked(round(self._opacity*100) == percent)
            action.triggered.connect(lambda checked=False, p=percent: self._change_opacity(p/100))
        menu.addAction('Открепить' if self._pinned else 'Поверх всех окон', self._toggle_pinned)
        menu.addSeparator()
        menu.addAction('Закрыть мини-плеер', self.close)
        menu.exec(global_pos)

    def contextMenuEvent(self, event):
        self._context_actions(event.globalPos())

    def _fresh_task(self, expected_id):
        # The selection, lifetime and state are verified again after dialogs.
        task = self._current_task()
        if task is None or str(task.id) != expected_id:
            return None
        return task

    def _start_selected(self, expected_id):
        task = self._fresh_task(expected_id)
        if task is None or str(task.status) not in ('Ожидание', 'Время вышло', 'Пауза'):
            return
        if QMessageBox.question(self, 'Взять задачу в работу',
                f'Начать работу над задачей «{str(task.task)[:90]}»?') != QMessageBox.StandardButton.Yes:
            return
        fresh = self._fresh_task(expected_id)
        if fresh is not None and str(fresh.status) in ('Ожидание', 'Время вышло', 'Пауза'):
            events.action_start_work.emit(fresh)  # single existing controller
            self.refresh_live()

    def _complete_selected(self, expected_id):
        task = self._fresh_task(expected_id)
        if task is None or str(task.status) != 'В работе':
            return
        # Same supported confirmation contract as V4, but parent is floating.
        from visual_task_confirm_v4.live_integration import confirm_live_task
        from visual_task_confirm_v4.demo_model import MODE_SUCCESS
        if not confirm_live_task(self, task, MODE_SUCCESS):
            return
        fresh = self._fresh_task(expected_id)
        if fresh is not None and str(fresh.status) == 'В работе':
            events.action_mark_success.emit(fresh)
            self.refresh_live()

    def _tray_ready(self):
        return (QSystemTrayIcon.isSystemTrayAvailable()
                and getattr(self._host, 'tray_icon', None) is not None
                and self._host.tray_icon.isVisible())

    def hide_main(self):
        if not self._tray_ready():
            QMessageBox.information(self, 'Трей недоступен',
                                    'Не удалось обнаружить значок TaskTimer в системном трее.')
            return
        if self._home.flush_notes() is False:
            return
        workspace = getattr(self._host, '_v4_crystal_workspace', None)
        if workspace is not None:
            if workspace.screens['notes'].flush_pending() is False:
                return
        self._host.save_settings()  # existing TEST settings only
        self._host.hide()  # NEVER close(): the host owns timers & notifications
        self._mini_active_in_background = True
        self.show()
        self.raise_()
        self.save_state()

    def open_main(self):
        if self._host.isMinimized():
            self._host.showNormal()
        else:
            self._host.show()
        self._host.raise_()
        self._host.activateWindow()

    def _toggle_view(self):
        self.toggle_mode()
        self._layout_close_button()
        self.save_state()

    def _change_scale(self, value):
        self.set_scale(value)
        self._layout_close_button()
        self.save_state()

    def _change_opacity(self, value):
        self._opacity = value
        self.setWindowOpacity(value)
        self.save_state()

    def _toggle_pinned(self):
        self.toggle_topmost()
        self.save_state()

    def save_state(self):
        if not hasattr(self, '_state_file'):
            return
        try:
            write_crystal_state(self._state_file, {
                'compact': self._compact, 'scale': self._scale,
                'pinned': self._pinned, 'opacity': self._opacity,
                'position': [self.x(), self.y()], 'task_id': self._selected_task_id,
            })
        except OSError as exc:
            # Persistence failure must not close a live mini player.
            print(f'[Crystal V4] TEST window state not saved: {exc}', flush=True)

    def mouseReleaseEvent(self, event):
        super().mouseReleaseEvent(event)
        if event.button() == Qt.MouseButton.LeftButton:
            self.save_state()

    def _layout_close_button(self):
        if not hasattr(self, '_mini_close_button'):
            return
        if self._compact:
            self._mini_close_button.setText('×')
            self._mini_close_button.setFixedSize(20, 20)
            self._mini_close_button.move(self.width()-24, 17)
            self._mini_close_button.setStyleSheet(
                'QPushButton {color:#F4EAFF;background:rgba(23,16,35,198);'
                'border:1px solid #815A9F;border-radius:10px;'
                'font:bold 14px "Segoe UI";}'
                'QPushButton:hover {background:#6A3E93;}')
        else:
            # A transparent button exactly above the baked-in close icon.
            w = max(20, round(28 * self._scale))
            self._mini_close_button.setText('')
            self._mini_close_button.setFixedSize(w, w)
            self._mini_close_button.move(self.width()-w-12, max(3, round(22*self._scale)))
            self._mini_close_button.setStyleSheet(
                'QPushButton {background:transparent;border:none;}'
                'QPushButton:hover {background:rgba(192,142,223,38);border-radius:8px;}')
        self._mini_close_button.raise_()

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self._layout_close_button()
        self._layout_controls()

    def closeEvent(self, event):
        self.save_state()
        super().closeEvent(event)
        if event.isAccepted():
            return_main_on_mini_close(self)

    def mouseDoubleClickEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton:
            self._toggle_view()
            event.accept()
            return
        super().mouseDoubleClickEvent(event)

    def mousePressEvent(self, event):
        # The original art has sample glyphs. They are NOT fake pause/stop.
        if event.button() == Qt.MouseButton.LeftButton:
            x, y = event.position().x()/self._scale, event.position().y()/self._scale
            if self._compact and 80 <= x <= 152 and 82 <= y <= 160:
                self._context_actions(event.globalPosition().toPoint())
                event.accept()
                return
            if not self._compact and 75 <= x <= 505 and 162 <= y <= 209:
                if x >= 306:
                    self.open_main()
                else:
                    self._context_actions(event.globalPosition().toPoint())
                event.accept()
                return
        super().mousePressEvent(event)

    def paintEvent(self, event):
        """Restore the approved Crystal composition with true live values.

        The original reference PNGs have demonstration numbers baked in.
        Only *derived* artwork backgrounds strip those old figures; the facets,
        frame, close glyph and control graphics retain their original pixels.
        There are no rectangular HUD overlays or opaque plates on the live
        image. All actual numbers are rendered once in their reference slots.
        """
        super().paintEvent(event)  # preserve approved-art reference semantics
        view = self._display()
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform, True)
        # CompositionMode_Source replaces *all* original pixels, including
        # transparent edges, so no stale demo digits can show through alpha.
        painter.setCompositionMode(QPainter.CompositionMode.CompositionMode_Source)
        painter.drawPixmap(self.rect(), (self._live_compact_backdrop if self._compact
                                        else self._live_expanded_backdrop))
        painter.setCompositionMode(QPainter.CompositionMode.CompositionMode_SourceOver)
        painter.scale(self._scale, self._scale)

        def text_in_slot(x, y, width, height, value, *, size, min_size,
                         bold=False, tint='#F6F0FF', center=False, shadow=False):
            rect = QRectF(x, y, width, height)
            painter.setClipRect(rect)
            font = QFont('Segoe UI')
            font.setBold(bold)
            text = str(value)
            for px in range(size, min_size - 1, -1):
                font.setPixelSize(px)
                if QFontMetrics(font).horizontalAdvance(text) <= width - 4:
                    break
            painter.setFont(font)
            shown = painter.fontMetrics().elidedText(text, Qt.TextElideMode.ElideRight,
                                                     max(1, int(width - 4)))
            align = (Qt.AlignmentFlag.AlignHCenter if center else Qt.AlignmentFlag.AlignLeft)
            flags = align | Qt.AlignmentFlag.AlignVCenter
            if shadow:
                painter.setPen(QColor(12, 8, 23, 214))
                painter.drawText(rect.translated(0.6, 1.0), flags, shown)
            painter.setPen(QColor(tint))
            painter.drawText(rect, flags, shown)
            painter.setClipping(False)

        from PyQt6.QtGui import QFontMetrics
        if self._compact:
            # Same clock position as the original design, not a small inset.
            # A soft GLYPH shadow retains legibility over the diamond facets.
            text_in_slot(26, 161, 176, 46, view.text,
                         size=30, min_size=18, bold=True,
                         center=True, shadow=True)
        else:
            # The original title / clock / spent / start grid remains intact.
            # The top-right frame and original X are never covered.
            text_in_slot(143, 30, 175, 29, view.name,
                         size=15, min_size=11, bold=True)
            text_in_slot(141, 61, 180, 39, view.text,
                         size=30, min_size=17, bold=True, tint='#F8EFFF')
            # Give the caption a taller baseline-safe slot, ending 4 px
            # before the progress track. No clipping at 75-100% scale.
            text_in_slot(143, 101, 174, 26, view.caption,
                         size=13, min_size=11, tint='#E5D9ED')
            text_in_slot(322, 63, 93, 19, 'Затрачено',
                         size=11, min_size=10, tint='#E5D9ED')
            text_in_slot(322, 84, 89, 25, view.spent,
                         size=15, min_size=12, bold=True)
            text_in_slot(452, 63, 58, 19, 'Начало',
                         size=11, min_size=10, tint='#E5D9ED')
            text_in_slot(451, 84, 58, 25, view.next_at,
                         size=15, min_size=12, bold=True)

            # Restore one slim progress *track* in its ORIGINAL position.
            # It represents checklist progress only, never an invented time %.
            track = QRectF(142, 131, 302, 11)
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(QColor('#40384F'))
            painter.drawRoundedRect(track, 5.5, 5.5)
            if view.checklist_ratio is not None and view.checklist_ratio > 0:
                filled = max(0.0, min(1.0, float(view.checklist_ratio)))
                gradient = QLinearGradient(142, 0, 444, 0)
                gradient.setColorAt(0, QColor('#A36FEA'))
                gradient.setColorAt(1, QColor('#D38DFA'))
                painter.setBrush(gradient)
                painter.drawRoundedRect(QRectF(142, 131, 302 * filled, 11), 5.5, 5.5)
            text_in_slot(454, 125, 52, 27, view.progress_text,
                         size=13, min_size=11, bold=True, center=True)
        painter.end()
