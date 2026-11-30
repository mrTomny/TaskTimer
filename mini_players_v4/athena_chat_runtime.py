"""Хрона V4: TEST-only read-only dialog support.

Uses the existing TaskTimer time semantics for the fast daily summary, and
AI.core.local_classifier.LocalQwenResponder for a real local chat answer.
No task mutation, no executor, no Gemini, no model downloads, no extra timers.
The chat log is isolated under TaskTimer_TestSandbox/AthenaMiniV4.
"""
from __future__ import annotations

from unified_v4.runtime import dev_root_allowed
from unified_v4.assistant_identity import assistant_display_text

import json
import os
import re
import uuid
from datetime import datetime
from pathlib import Path

from tabs.time_service import now, normalize_datetime, datetime_sort_timestamp

MAX_MESSAGES = 100
MAX_ENTRY_LENGTH = 3500
MAX_INPUT_LENGTH = 1500
LOG_NAME = 'chat_history.json'
ARCHIVED = frozenset(('Архив', 'В архиве'))
DONE = frozenset(('Завершено', 'Успешно', 'Выполнено'))


def is_today_request(query: str) -> bool:
    normalized = re.sub(r'[?.!…]+$', '', str(query).strip().lower()).strip()
    return re.fullmatch(r'(?:покажи(?: мне| мои)? задачи на сегодня|задачи на сегодня|что (?:у меня )?на сегодня|план на сегодня|мой план на сегодня)', normalized) is not None


def today_summary(tasks, tz_offset=3, *, current=None) -> str:
    """Read-only, deterministic answer from TEST tasks, no model or external IO."""
    local = current if current is not None else now(tz_offset)
    rows = []
    for task in tasks:
        status = str(getattr(task, 'status', '') or '')
        if status in ARCHIVED:
            continue
        deadline = getattr(task, 'agreed_deadline', None) or getattr(task, 'deadline', None)
        dt = normalize_datetime(deadline, tz_offset)
        if dt is None or dt.date() != local.date():
            continue
        rows.append((datetime_sort_timestamp(dt, tz_offset), task, status, dt))
    rows.sort(key=lambda row: row[0])
    if not rows:
        return 'На сегодня задач со сроком начала нет.'
    completed = sum(status in DONE for _, _, status, _ in rows)
    overdue = sum(status == 'Время вышло' for _, _, status, _ in rows)
    result = [f'На сегодня {len(rows)} задач; завершено: {completed}; просрочено: {overdue}.']
    for _, task, status, dt in rows[:8]:
        name = str(getattr(task, 'task', '') or 'Без названия').replace('\n', ' ').strip()
        if len(name) > 65:
            name = name[:64] + '…'
        result.append(f'• {dt:%H:%M} — {name} ({status or "Ожидание"})')
    if len(rows) > 8:
        result.append(f'И ещё {len(rows)-8} задач.')
    return '\n'.join(result)


def checked_test_profile(app_dir, *, dev_root=None) -> Path:
    """Fail closed on other profiles, symlinks, or non-DEV code."""
    root = Path(dev_root).resolve() if dev_root is not None else Path(__file__).resolve().parents[1]
    if not dev_root_allowed(root):
        raise RuntimeError('Хрона may run only inside TaskTimer-4-DEV')
    raw = Path(app_dir)
    from unified_v4.profile_mode import working,check_directory
    if working():
        profile=check_directory(raw)
        if not profile.is_dir():raise RuntimeError('Профиль Хроны отсутствует')
        return profile
    if raw.name != 'TaskTimer_TestSandbox' or raw.is_symlink():
        raise RuntimeError('Хрона refused a non-test or linked profile')
    resolved = raw.resolve()
    if resolved.name != 'TaskTimer_TestSandbox' or not raw.is_dir():
        raise RuntimeError('Хрона TEST profile must exist')
    return resolved


class TestChatLog:
    """Atomic bounded history; only writable inside explicitly checked TEST profile."""
    __test__ = False  # helper, not a pytest test class
    def __init__(self, app_dir, *, dev_root=None):
        self.dev_root = Path(dev_root).resolve() if dev_root is not None else Path(__file__).resolve().parents[1]
        self.profile = checked_test_profile(app_dir, dev_root=self.dev_root)
        self.folder = self.profile / 'AthenaMiniV4'
        if self.folder.is_symlink():
            raise RuntimeError('Linked Хрона history folder is refused')
        self.path = self.folder / LOG_NAME
        if self.path.is_symlink():
            raise RuntimeError('Linked Хрона chat history is refused')

    def read(self):
        checked_test_profile(self.profile, dev_root=self.dev_root)
        if self.folder.is_symlink() or self.folder.resolve().parent != self.profile:
            raise RuntimeError("History location changed")
        if not self.path.exists():
            return []
        if self.path.is_symlink() or self.path.stat().st_size > 1024*1024:
            raise RuntimeError('Unsafe Хрона history file')
        content = json.loads(self.path.read_text(encoding='utf-8'))
        if not isinstance(content, list):
            raise ValueError('Хрона chat history format is invalid')
        items = []
        for item in content[-MAX_MESSAGES:]:
            if (not isinstance(item, dict) or item.get('role') not in ('user', 'athena')
                    or not isinstance(item.get('text'), str)
                    or len(item['text']) > MAX_ENTRY_LENGTH):
                raise ValueError('Хрона chat history contains an invalid entry')
            items.append({'role': item['role'], 'text': item['text']})
        return items

    def write(self, items):
        checked_test_profile(self.profile, dev_root=self.dev_root)
        if self.folder.is_symlink() or self.path.is_symlink():
            raise RuntimeError('Linked Хрона history destination is refused')
        clean = []
        for item in items[-MAX_MESSAGES:]:
            if item.get('role') not in ('user', 'athena'):
                raise ValueError('Unknown chat role')
            value = str(item.get('text', ''))[:MAX_ENTRY_LENGTH]
            clean.append({'role': item['role'], 'text': value})
        self.folder.mkdir(parents=True, exist_ok=True)
        if self.folder.is_symlink() or self.folder.resolve().parent != self.profile:
            raise RuntimeError('History location changed')
        if self.path.is_symlink():
            raise RuntimeError('History destination became a link')
        temp = self.folder / ('.tmp-chat-' + uuid.uuid4().hex)
        try:
            with temp.open('x', encoding='utf-8') as stream:
                json.dump(clean, stream, ensure_ascii=False, indent=2)
                stream.flush()
                os.fsync(stream.fileno())
            os.replace(temp, self.path)
        finally:
            if temp.exists():
                temp.unlink()


class LocalAthenaDialogue:
    def __init__(self, app_dir):
        self.app_dir = str(checked_test_profile(app_dir))
        self._responder = None

    def ask(self, query: str, history=None) -> str:
        # Same bounded conversational context for main Athena and Хрона.
        return reply_using_existing_local_model(
            contextual_prompt(query, history or []), self.app_dir, self)


def contextual_prompt(query: str, history) -> str:
    """Add at most eight preceding turns; never include unrelated task data."""
    question = str(query).strip()
    prior = [x for x in history if isinstance(x, dict)
             and x.get('role') in ('user', 'athena')
             and isinstance(x.get('text'), str)][-8:]
    identity = ('Ты Хрона (Chrona), локальная помощница TaskTimer 4.0. '
                'Твой характер спокойный, доброжелательный, внимательный и тактичный. '
                'Отвечай по делу, кратко и ясно, без навязчивости и выдуманных действий. '
                'При необходимости мягко напоминай о сроках, но не утверждай, '
                'что изменила задачи или выполнила действие без подтверждения и реального инструмента. '
                'Не раскрывай персональные данные и не выдумывай содержание задач.\n')
    if not prior:
        return identity + 'Запрос пользователя: ' + question
    turns = []
    for entry in prior:
        name = 'Пользователь' if entry['role'] == 'user' else 'Хрона'
        prior_text = entry['text'][:420]
        if entry['role'] == 'athena':
            prior_text = assistant_display_text(prior_text)
        turns.append(f"{name}: {prior_text}")
    return (identity + 'Контекст предыдущего локального разговора (только для ответа, '
            'без выполнения действий над задачами):\n'
            + '\n'.join(turns)
            + '\nНовый запрос пользователя: ' + question
            + '\nОтветь на новый запрос с учётом уместного контекста.')


def reply_using_existing_local_model(query: str, app_dir: str, session=None) -> str:
    """Call existing Qwen responder only, never Gemini or mutation executor.

    A missing model isn't downloaded as a side effect of opening the mini-player.
    The existing LlamaServerManager may start an already installed local model.
    """
    checked_test_profile(app_dir)
    from tabs.services import ModelDownloadService
    from AI.core.local_classifier import LlamaServerManager, LocalQwenResponder, load_profile
    profile = load_profile()
    installed = ModelDownloadService(str(app_dir)).is_model_installed(profile)
    if not installed and not LlamaServerManager.is_running():
        from unified_v4.profile_mode import ui_text
        return (ui_text('Локальная модель Хроны не установлена в TEST-профиле. ')
                + 'Обзор задач на сегодня доступен без модели. '\
                'Предлагаю скачать её: напиши «Скачать локальную модель». '
                'Я запрошу подтверждение перед загрузкой.')
    if session is None or session._responder is None:
        responder = LocalQwenResponder(auto_start_server=True)
        if session is not None:
            session._responder = responder
    else:
        responder = session._responder
    return responder.respond(query)
