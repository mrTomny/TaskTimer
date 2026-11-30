"""Allowed visual-only tray actions, copied from TaskTimer.py setup_tray_icon().

No real app methods are called: these messages only update the preview label.
"""
from dataclasses import dataclass

ACTIONS = (
    ('restore', 'Развернуть окно'),
    ('quit', 'Выход (Ctrl+Q)'),
)

@dataclass(frozen=True)
class PreviewAction:
    code: str
    title: str
    result: str


def build_actions() -> tuple[PreviewAction, ...]:
    results = {
        'restore': 'ДЕМО: выбран пункт «Развернуть окно». TaskTimer не изменён.',
        'quit': 'ДЕМО: выбран пункт «Выход». TaskTimer не закрывается.',
    }
    return tuple(PreviewAction(code, title, results[code]) for code, title in ACTIONS)


def demo_response(code: str) -> str:
    for action in build_actions():
        if action.code == code:
            return action.result
    raise ValueError(f'Unknown visual tray action: {code}')
