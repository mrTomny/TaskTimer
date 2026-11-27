"""Хрона V4 functional TEST companion, preserving all approved PNGs.

Read-only daily task summary and genuine local-model free-form dialogue.
No mutation executor, second timer, external Gemini request, or automatic model download.
"""
from __future__ import annotations

from unified_v4.runtime import dev_root_allowed
from unified_v4.assistant_identity import assistant_display_text

import html
import queue
import threading
from pathlib import Path

from PyQt6.QtCore import Qt, QRectF, QTimer
from PyQt6.QtGui import QShortcut, QKeySequence, QPainter, QFont, QColor, QFontMetrics, QLinearGradient
from PyQt6.QtWidgets import (
    QMenu, QMessageBox, QSystemTrayIcon, QTextBrowser, QLineEdit, QPushButton,
)
from mini_players_v4.athena_reference import AthenaApprovedReferenceV4, MODES, MODE_LABELS, SCALES
from mini_players_v4.task_focus import select_focus_task
from mini_players_v4.crystal_live_model import display_for_task
from mini_players_v4.athena_compact_layout import (
    CAPSULE_PLATE, CAPSULE_TITLE, CAPSULE_VALUE, OVERVIEW_HEADER, OVERVIEW_CARDS,
    capsule_lines, overview_content, overview_heading_for_scale,
)
from mini_players_v4.athena_chat_runtime import (
    TestChatLog, LocalAthenaDialogue, MAX_INPUT_LENGTH,
    is_today_request, today_summary,
)
from tabs.events import events
from mini_players_v4.athena_live_controls import AthenaLiveControls
from mini_players_v4.mini_close_lifecycle import return_main_on_mini_close


class AthenaTaskStatusV4(AthenaLiveControls, AthenaApprovedReferenceV4):
    def __init__(self, home, host):
        profile = Path(getattr(host, 'app_dir', ''))
        from unified_v4.profile_mode import working,check_host
        if working():check_host(host)
        if not working() and (not dev_root_allowed(Path(__file__).resolve().parents[1])
                or not getattr(host, 'is_test_mode', False)
                or profile.name != 'TaskTimer_TestSandbox'):
            raise RuntimeError('Хрона requires isolated V4 TEST host')
        self._shared_conversation = getattr(host, '_v4_athena_shared_conversation', None)
        self._log = (self._shared_conversation.store.log if self._shared_conversation is not None
                     else TestChatLog(profile))
        self._conversation = self._log.read()
        self._inbox = queue.Queue()
        self._busy = False
        self._model_session = None
        self._local_generation = 0
        self._local_thread = None
        self._mini_active_in_background = False
        self._mini_switch_in_progress = False
        self._save_warning = ''
        # Text legibility is independent of the scaled decorative PNG.
        # 75% window scale must NOT produce 8 px chat text.
        self._chat_font_px = 14
        super().__init__(mode='capsule', scale=.75)
        if self._shared_conversation is not None:
            self._cancel_shortcut = QShortcut(QKeySequence('Ctrl+Alt+Escape'), self)
            self._cancel_shortcut.activated.connect(self._shared_conversation.cancel)
        self._home = home
        self._host = host
        self._task_repo = home.task_repo
        from unified_v4.profile_mode import ui_text
        self.setWindowTitle(ui_text('Хрона V4 — локальный помощник TEST'))
        self.setToolTip(ui_text('TEST-задачи, локальный диалог и управление таймером в мини-плеере.'))

        self._dialog_messages = QTextBrowser(self)
        self._dialog_messages.setOpenExternalLinks(False)
        self._dialog_messages.setReadOnly(True)
        self._dialog_messages.setObjectName('athenaMiniV4RealChat')
        self._dialog_messages.setStyleSheet(
            'QTextBrowser { background:#211A32; color:#F5EDFF;'
            'border:1px solid #9F7AC7; border-radius:9px; padding:5px;'
            'font: 14px "Segoe UI"; }'
        )
        self._chat_input = QLineEdit(self)
        self._chat_input.setObjectName('athenaMiniV4RealInput')
        self._chat_input.setMaxLength(MAX_INPUT_LENGTH)
        self._chat_input.setPlaceholderText('Спроси Хрону…')
        self._chat_input.setStyleSheet(
            'QLineEdit { background:#281A3C; color:white; border:1px solid #9A63CF;'
            'border-radius:8px; padding:4px; font: 14px "Segoe UI"; }'
        )
        self._chat_input.returnPressed.connect(self.send_query)
        self._send = QPushButton('➤', self)
        self._send.setObjectName('athenaMiniV4Send')
        self._send.setToolTip('Отправить запрос Хроне')
        self._send.setStyleSheet(
            'QPushButton {background:#7547AA; color:white; border:1px solid #BB8AEF;'
            'border-radius:8px; font: bold 13px "Segoe UI";}'
            'QPushButton:hover {background:#9962D4;}'
        )
        self._send.clicked.connect(self._send_or_cancel)
        # Real Qt hit target over the approved artwork's X, plus a subtle
        # close glyph for avatar-only mode (the PNGs themselves are untouched).
        self._mini_close_button = QPushButton(self)
        self._mini_close_button.setObjectName('athenaMiniV4Close')
        self._mini_close_button.setToolTip('Закрыть мини-плеер и открыть TaskTimer')
        self._mini_close_button.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self._mini_close_button.setCursor(Qt.CursorShape.PointingHandCursor)
        self._mini_close_button.clicked.connect(self.close)
        self._init_live_controls()
        self._poller = QTimer(self)
        self._poller.setInterval(100)
        self._poller.timeout.connect(self._drain_results)
        self._poller.start()
        events.timer_tick.connect(self.refresh_live)
        events.task_updated.connect(self.refresh_live)
        events.data_changed.connect(self.refresh_live)
        if self._shared_conversation is not None:
            self._shared_conversation.history_changed.connect(self.refresh_shared_history)
            self._shared_conversation.busy_changed.connect(self.refresh_shared_history)
        self._render_chat()
        self._layout_chat()
        self._layout_close_button()
        self.refresh_live()

    def _display(self):
        task = select_focus_task(self._task_repo.get_all(),
                                 getattr(self._host, 'tz_offset', 3))
        return display_for_task(task, getattr(self._host, 'tz_offset', 3))

    def _task_summary(self):
        return today_summary(self._task_repo.get_all(), getattr(self._host, 'tz_offset', 3))

    def refresh_live(self, *_args):
        if not self.isHidden():
            if getattr(self,'_panel','chat')!='chat':self._render_panel()
            self.update()

    def _append_message(self, role, value):
        self._conversation.append({'role': role, 'text': str(value)[:3500]})
        self._conversation = self._conversation[-100:]
        try:
            self._log.write(self._conversation)
            self._save_warning = ''
        except (OSError, ValueError, RuntimeError) as exc:
            self._save_warning = f'История не сохранена: {exc}'
        self._render_chat()

    def _render_chat(self):
        if hasattr(self,'_live_status'):
            self._live_status.setText('Обрабатываю запрос…' if self._busy else 'Локальный помощник')
        if getattr(self,'_panel','chat') != 'chat':
            self._render_panel()
            return
        self._panel_html=None
        parts = []
        for item in self._conversation[-100:]:
            who = 'Вы' if item['role'] == 'user' else 'Хрона'
            tint = '#E8B48C' if item['role'] == 'user' else '#CAA5FF'
            parts.append(
                f'<p style="margin:4px 0 9px"><b style="color:{tint}">{who}:</b> '
                + html.escape(assistant_display_text(item['text']) if item['role'] == 'athena' else item['text']).replace('\n', '<br>') + '</p>'
            )
        if not parts and self._shared_conversation is None:
            parts.append('<p style="color:#C5AEDF">Хрона готова показать задачи на сегодня. '
                         'Для свободного диалога используется локальная модель.</p>')
        if self._shared_conversation is not None:
            from urllib.parse import quote
            text, commands = self._shared_conversation.action_hint()
            if text:
                parts.append('<p style="color:#E7C5FA">'+html.escape(text).replace('\n','<br>')+'</p>')
                parts.extend('<p><a style="color:#E1BAFF" href="athena:model/'+quote(command)+'">'+html.escape(command)+'</a></p>' for command in commands)
            text, commands = self._shared_conversation.model_hint()
            if text:
                from urllib.parse import quote
                parts.append('<p style="color:#D7B6FF">'+html.escape(text)+'</p>')
                parts.extend('<p><a style="color:#E1BAFF" href="athena:model/'+quote(command)+'">'+html.escape(command)+'</a></p>' for command in commands)
        if self._busy:
            parts.append('<p style="color:#C5AEDF">Локальная Хрона обрабатывает запрос…</p>')
        if self._save_warning:
            parts.append('<p style="color:#F1A584">' + html.escape(self._save_warning) + '</p>')
        self._dialog_messages.setHtml(''.join(parts))
        bar = self._dialog_messages.verticalScrollBar()
        bar.setValue(bar.maximum())
        self.update()

    def refresh_shared_history(self):
        if self._shared_conversation is None:
            return
        try:
            self._conversation = self._shared_conversation.store.read()
            self._save_warning = self._shared_conversation.last_error
        except (ValueError, OSError, RuntimeError) as exc:
            self._save_warning = 'Не удалось прочитать общую историю: ' + str(exc)
        self._busy = self._shared_conversation.busy
        self._chat_input.setEnabled(not self._busy)
        self._send.setEnabled(True)
        self._send.setText('■' if self._busy else '➤')
        self._send.setToolTip('Отменить запрос' if self._busy else 'Отправить запрос Хроне')
        self._render_chat()

    def send_query(self, query=None):
        self._panel = 'chat'
        self._layout_live_controls()
        if self._shared_conversation is not None:
            value = str(query if isinstance(query, str) else self._chat_input.text()).strip()
            if not value:
                return
            if self._shared_conversation.submit(value):
                self._chat_input.clear()
                if self._mode != 'dialog':
                    self.set_mode('dialog')
            else:
                self.refresh_shared_history()
            return
        if self._busy:
            return
        value = str(query if isinstance(query, str) else self._chat_input.text()).strip()
        if not value:
            return
        value = value[:MAX_INPUT_LENGTH]
        self._chat_input.clear()
        if self._mode != 'dialog':
            self.set_mode('dialog')
        self._append_message('user', value)
        if is_today_request(value):
            # No model and no worker needed: main-thread read of TEST repository.
            self._append_message('athena', self._task_summary())
            return
        if self._local_thread is not None and self._local_thread.is_alive():
            self._save_warning = 'Предыдущий локальный запрос ещё завершается.'
            self._render_chat()
            return
        self._busy = True
        self._local_generation += 1
        generation = self._local_generation
        self._chat_input.setEnabled(False)
        self._send.setEnabled(True)
        self._send.setText('■')
        self._send.setToolTip('Отменить запрос')
        self._render_chat()
        if self._model_session is None:
            self._model_session = LocalAthenaDialogue(self._host.app_dir)
        session = self._model_session
        outbox = self._inbox
        # Run local inference off the Qt GUI thread. Worker receives no task or DB object.
        def run():
            try:
                result = session.ask(value)
                outbox.put((generation, 'answer', result))
            except Exception as exc:
                from unified_v4.athena_errors import describe_model_error
                outbox.put((generation, 'error', describe_model_error(exc)))
        self._local_thread = threading.Thread(target=run, name='AthenaMiniV4LocalReply', daemon=True)
        self._local_thread.start()

    def _send_or_cancel(self):
        if self._busy:self.cancel_query()
        else:self.send_query()

    def cancel_query(self):
        if self._shared_conversation is not None:
            self._shared_conversation.cancel()
        else:
            self._local_generation += 1
            self._busy = False
            self._save_warning = 'Запрос отменён. Поздний ответ не будет записан.'
            self._chat_input.setEnabled(True)
            self._send.setText('➤')
            self._send.setToolTip('Отправить запрос Хроне')
            self._render_chat()

    def _drain_results(self):
        try:
            item = self._inbox.get_nowait()
        except queue.Empty:
            return
        if len(item)==3:
            generation,kind,content=item
            if generation!=self._local_generation:return
        else:kind,content=item
        self._busy = False
        self._chat_input.setEnabled(True)
        self._send.setEnabled(True)
        self._send.setText('➤')
        if kind == 'error':
            self._append_message('athena', 'Локальная модель недоступна: ' + content)
        else:
            self._append_message('athena', content)
        self._chat_input.setFocus()

    def _layout_chat(self):
        """Scaled placement, but readable unscaled text over approved art.

        The approved 662 x 379 bitmap is never edited. UI widgets are genuine
        Qt controls over its chat/input regions; font size is in *device independent*
        Qt pixels and does not shrink again with the artwork zoom.
        """
        visible = self._mode == 'dialog'
        for widget in (self._dialog_messages, self._chat_input, self._send):
            widget.setVisible(visible)
        self._layout_live_controls()
        if not visible:
            return
        s = self._scale
        def geom(x, y, w, h):
            return round(x*s), round(y*s), round(w*s), round(h*s)
        self._dialog_messages.setGeometry(*geom(241, 127, 405, 183))
        # Keep editable controls tall enough for the selected font even at 65%.
        ix, iy, iw, ih = geom(182, 324, 397, 36)
        sx, sy, sw, sh = geom(589, 324, 45, 36)
        self._chat_input.setGeometry(ix, iy, iw, max(28, ih))
        self._send.setGeometry(sx, sy, sw, max(28, sh))
        font = QFont('Segoe UI')
        font.setPixelSize(self._chat_font_px)
        self._dialog_messages.setFont(font)
        self._dialog_messages.document().setDefaultFont(font)
        self._dialog_messages.setStyleSheet(
            f'QTextBrowser {{background-color:#1C172B; color:#FFFFFF;'
            f'border:1px solid #A27BD2; border-radius:7px; padding:5px;'
            f'font-family:"Segoe UI"; font-size:{self._chat_font_px}px;}}'
            'QScrollBar:vertical { background:#211932; width:8px; margin:2px 0; }'
            'QScrollBar::handle:vertical { background:#8362A5; border-radius:3px; min-height:22px; }'
        )
        self._chat_input.setStyleSheet(
            f'QLineEdit {{background-color:#241B34; color:#FFFFFF;'
            f'border:1px solid #B386E0; border-radius:7px; padding:4px;'
            f'font-family:"Segoe UI"; font-size:{max(13,self._chat_font_px)}px;}}'
            'QLineEdit:focus {border:2px solid #D9B2FF;}'
        )
        self._send.setStyleSheet(
            'QPushButton { background:#7547AA; color:white; border:1px solid #BB8AEF;'
            'border-radius:7px; font: bold 14px "Segoe UI"; }'
            'QPushButton:hover { background:#9962D4; }'
        )
        for widget in (self._dialog_messages, self._chat_input, self._send):
            widget.raise_()

    def _layout_close_button(self):
        if not hasattr(self, '_mini_close_button'):
            return
        # The 3 panel images already contain the X glyph; a transparent hit
        # target makes it functional without drawing a second cross on top.
        # The avatar image has no X, so it receives a small, quiet Qt glyph.
        orb = self._mode == 'orb'
        if orb:
            # Avatar has no baked-in cross: keep its small visible Qt button.
            edge = 20
            self._mini_close_button.setGeometry(max(0, self.width()-edge-3), 4, edge, edge)
        else:
            # Align to the ACTUAL cross glyph in each approved bitmap.
            # Previously capsule's click target started to the RIGHT of the
            # painted X (at 75% this was almost a full icon-width offset).
            # Coordinates are in source-art logical pixels, NOT relative to
            # the variable edge of the frameless mini-player.
            glyph_hitboxes = {
                'capsule': (396, 5, 38, 36),
                'overview': (406, 9, 40, 42),
                'dialog': (619, 10, 39, 43),
            }
            ax, ay, aw, ah = glyph_hitboxes[self._mode]
            x, y = round(ax*self._scale), round(ay*self._scale)
            w, h = max(24, round(aw*self._scale)), max(24, round(ah*self._scale))
            # Contain within bitmap window even at minimum zoom.
            self._mini_close_button.setGeometry(
                max(0, min(x, self.width()-w)),
                max(0, min(y, self.height()-h)), w, h)
        self._mini_close_button.setText('×' if orb else '')
        if orb:
            self._mini_close_button.setStyleSheet(
                'QPushButton {color:#F4E8FF; background:rgba(29,18,46,195);'
                'border:1px solid #9972C2; border-radius:10px;'
                'font:bold 14px "Segoe UI";}'
                'QPushButton:hover {background:#7646A4;}')
        else:
            self._mini_close_button.setStyleSheet(
                'QPushButton {background:transparent; border:none;}'
                'QPushButton:hover {background:rgba(185,129,224,45);border-radius:8px;}')
        self._mini_close_button.raise_()

    def closeEvent(self, event):
        super().closeEvent(event)
        if event.isAccepted():
            return_main_on_mini_close(self)

    def set_chat_font_px(self, value):
        """User-selected font size does not enlarge the entire mini-player."""
        if value not in (12, 14, 16):
            raise ValueError('Допустимые размеры текста: 12, 14, 16 px')
        self._chat_font_px = value
        self._layout_chat()

    def open_history(self):
        """Make existing persistent mini-chat history easy to locate."""
        self._panel = 'chat'
        if self._shared_conversation is not None:
            self.refresh_shared_history()
        self.set_mode('dialog')
        self._render_chat()
        self._dialog_messages.verticalScrollBar().setValue(0)
        self._dialog_messages.setFocus()

    def set_mode(self, mode):
        super().set_mode(mode)
        if hasattr(self, '_dialog_messages'):
            self._layout_chat()
            self._layout_close_button()

    def set_scale(self, scale):
        super().set_scale(scale)
        if hasattr(self, '_dialog_messages'):
            self._layout_chat()
            self._layout_close_button()

    def _tray_ready(self):
        tray = getattr(self._host, 'tray_icon', None)
        return bool(QSystemTrayIcon.isSystemTrayAvailable()
                    and tray is not None and tray.isVisible())

    def hide_main(self):
        if not self._tray_ready():
            QMessageBox.warning(self, 'Трей недоступен', 'TaskTimer останется открытым.')
            return
        if self._home.flush_notes() is False:
            return
        ws = getattr(self._host, '_v4_crystal_workspace', None)
        if ws is not None:
            if ws.screens['notes'].flush_pending() is False:
                return
        self._host.save_settings()
        self._host.hide()
        self._mini_active_in_background = True
        self.show()
        self.raise_()

    def open_main(self):
        if self._host.isMinimized():
            self._host.showNormal()
        else:
            self._host.show()
        self._host.raise_()
        self._host.activateWindow()

    def contextMenuEvent(self, event):
        menu = QMenu(self)
        from mini_players_v4.athena_live_controls import MINI_MENU_STYLE
        menu.setStyleSheet(MINI_MENU_STYLE)
        menu.addAction('Покажи задачи на сегодня', lambda: self.send_query('Покажи задачи на сегодня'))
        menu.addAction('Открыть диалог', lambda: self.set_mode('dialog'))
        menu.addAction('История переписки', self.open_history)
        menu.addAction('Открыть TaskTimer', self.open_main)
        menu.addSeparator()
        modes = menu.addMenu('Режим Хроны')
        for name in MODES:
            action = modes.addAction(MODE_LABELS[name])
            action.setCheckable(True)
            action.setChecked(self._mode == name)
            action.triggered.connect(lambda checked=False, m=name: self.set_mode(m))
        textmenu = menu.addMenu('Размер текста в диалоге')
        for value in (12, 14, 16):
            action = textmenu.addAction(f'{value} px')
            action.setCheckable(True)
            action.setChecked(value == self._chat_font_px)
            action.triggered.connect(lambda checked=False, v=value: self.set_chat_font_px(v))
        zoom = menu.addMenu('Размер')
        for value in SCALES:
            action = zoom.addAction(f'{round(value*100)}%')
            action.setCheckable(True)
            action.setChecked(self._scale == value)
            action.triggered.connect(lambda checked=False, v=value: self.set_scale(v))
        menu.addAction('Поверх всех окон' if not self._pinned else 'Открепить', self.toggle_topmost)
        menu.addSeparator()
        menu.addAction('Закрыть мини-плеер', self.close)
        menu.exec(event.globalPos())

    def paintEvent(self, event):
        """Live captions fitted *inside* original artwork's designated fields.

        The approved four PNG assets, window sizes and dialog overlay remain
        unchanged. Font sizes use logical pixels independent of bitmap scaling;
        every text draw is clipped to its own rectangle before ellipsis.
        """
        super().paintEvent(event)
        if self._mode not in ('capsule', 'overview', 'dialog'):
            return
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        s = self._scale

        def plate(rect, color='#1B142A', border=None, rounding=8):
            x, y, w, h = rect
            box = QRectF(x*s, y*s, w*s, h*s)
            p.save()
            if border:
                from PyQt6.QtGui import QPen
                p.setPen(QPen(QColor(border), 1))
            else:
                p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QColor(color))
            p.drawRoundedRect(box, rounding*s, rounding*s)
            p.restore()

        def seamless_text_cover(rect, base='#100E1D'):
            """Blend a narrow text mask into approved art without a hard box.

            The source PNG is never modified. The original baked DEMO copy is
            concealed only under the live caption, preserving the portrait,
            waveform, window rim, controls and the accepted overall artwork.
            """
            x, y, w, h = rect
            left, top, width, height = x*s, y*s, w*s, h*s
            background = QColor(base)
            faded = QColor(background)
            faded.setAlpha(0)
            gradient = QLinearGradient(left, top, left+width, top)
            gradient.setColorAt(0.00, faded)
            gradient.setColorAt(0.05, background)
            gradient.setColorAt(0.90, background)
            gradient.setColorAt(1.00, faded)
            p.save()
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(gradient)
            p.drawRoundedRect(QRectF(left, top, width, height), 9*s, 9*s)
            p.restore()

        def live_text(rect, value, size=13, bold=False, color='#F8F2FF'):
            x, y, w, h = rect
            box = QRectF(x*s, y*s, w*s, h*s)
            p.save()
            p.setClipRect(box)
            font = QFont('Segoe UI')
            font.setPixelSize(size)
            font.setBold(bold)
            p.setFont(font)
            p.setPen(QColor(color))
            metrics = QFontMetrics(font)
            fitted = metrics.elidedText(str(value), Qt.TextElideMode.ElideRight,
                                        max(1, int(box.width()) - 2))
            p.drawText(box, Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter, fitted)
            p.restore()

        if self._mode == 'capsule':
            view = self._display()
            title, clock = capsule_lines(view, s)
            # Compact fading cover conceals baked DEMO text, but preserves
            # most of the original waveform and keeps the capsule seamless.
            seamless_text_cover(CAPSULE_PLATE)
            main_font = 12 if s <= .75 else 13 if s <= .85 else 15
            clock_font = 14 if s <= .75 else 15 if s <= .85 else 18
            live_text(CAPSULE_TITLE, title, main_font, color='#E2CFF9')
            live_text(CAPSULE_VALUE, clock, clock_font, bold=True)
        elif self._mode == 'overview':
            view = self._display()
            heading, cards = overview_content(view, s)
            # Keep the original portrait, title and input strip unobstructed.
            # Each live value is bounded by exactly one existing status card;
            # no large rectangle may overlap the cards or extend past them.
            # Plain contextual subtitle; no extra visible status badge.
            seamless_text_cover((114, 46, 270, 31), '#100D1C')
            live_text(OVERVIEW_HEADER, overview_heading_for_scale(heading, s),
                      12 if s >= .75 else 11,
                      color='#D9BFFF')
            for rect, (label, value) in zip(OVERVIEW_CARDS, cards):
                plate(rect, '#211831', '#6E568C', 9)
                x, y, w, h = rect
                live_text((x+7, y+11, w-14, 23), label, 11, color='#CAB4E6')
                live_text((x+7, y+39, w-14, 33), value, 13 if s >= .85 else 12,
                          bold=True)
        elif self._mode == 'dialog':
            # The approved PNG ALREADY contains the title and subtitle.
            # A second dynamic title mask created a visible foreign dark block.
            # Do not paint anything in the header (y=34..63). Keep only the
            # opaque covers UNDER the accepted real chat/input Qt widgets, so
            # baked demonstration messages do not leak around their edges.
            p.save()
            p.scale(s, s)
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QColor(22, 18, 39, 245))
            for x, y, w, h in ((239, 125, 407, 187), (164, 321, 477, 43)):
                p.drawRoundedRect(QRectF(x, y, w, h), 9, 9)
            p.restore()
        p.end()
