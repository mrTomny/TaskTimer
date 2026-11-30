"""Shared TEST-only Athena conversation history and bounded context.

One existing AthenaMiniV4/chat_history.json is the source of truth.  No schema
migration, demo threads, production profile, or task mutation is involved.
This module intentionally has no Qt dependency.
"""
from __future__ import annotations

import threading
from .profile_mode import ui_text
from visual_athena_v4.demo_model import DemoThread, Message
from mini_players_v4.athena_chat_runtime import TestChatLog, MAX_INPUT_LENGTH


class SharedConversationStore:
    """Serialize every read/append/write inside one TaskTimer process."""
    def __init__(self, profile, *, dev_root=None):
        self.log = TestChatLog(profile, dev_root=dev_root)
        self._lock = threading.RLock()

    def read(self):
        with self._lock:
            return self.log.read()

    def append(self, role, text):
        if role not in ('user', 'athena'):
            raise ValueError('Invalid Athena message role')
        message = str(text)
        if not message or len(message) > 3500:
            raise ValueError('Invalid Athena message size')
        with self._lock:
            latest = self.log.read()  # No silent overwrite of malformed history.
            latest.append({'role': role, 'text': message})
            self.log.write(latest)
            return latest[-100:]


class SharedConversationSession:
    """One real conversation adapted to the approved V4 sidebar/cards UI."""
    def __init__(self, store):
        self.store = store
        self.context_open = False  # The old task-context panel is fictional.
        self.selected = 'shared'
        self.threads = {'shared': DemoThread('shared', 'Общий диалог',
                                           ui_text('Хрона · TEST · общая история'), [])}
        self.last_error = ''
        try:
            self.refresh()
        except (OSError, ValueError, RuntimeError) as exc:
            # The GUI remains open; never overwrite or erase a corrupted log.
            self.last_error = f'Не удалось прочитать историю: {exc}'

    @property
    def current(self):
        return self.threads['shared']

    def refresh(self):
        messages = []
        for item in self.store.read():
            role = 'user' if item['role'] == 'user' else 'assistant'
            messages.append(Message(role, item['text'], ''))
        self.current.messages = messages
        self.last_error = ''
        return len(messages)

    def select(self, key):
        if key != 'shared':
            raise KeyError(key)
        return self.current

    def send(self, text):
        raise RuntimeError('Live messages must go through the shared Athena controller')
