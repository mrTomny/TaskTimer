"""Store ONLY the Crystal floating-window presentation state in TEST sandbox.

No task data, SQLite, production paths or secrets. Fail closed on symlinks.
"""
from __future__ import annotations
import json
import os
from pathlib import Path
import uuid

DEFAULT_STATE = {'compact': True, 'scale': .90, 'pinned': False,
                 'opacity': 1.00, 'position': None, 'task_id': None}
SCALES = (.85, .90, .95, 1.00)
OPACITIES = (.75, .85, .95, 1.00)


def valid_task_id(value):
    return value if isinstance(value, str) and 0 < len(value) <= 128 else None


def _check_path(path):
    path = Path(path)
    # No arbitrary target files and no traversal through a linked directory.
    from unified_v4.profile_mode import working,check_directory
    if working():
        check_directory(path.parent.parent)
        if path.name!='crystal_window.json' or path.parent.name!='mini_players_v4':raise ValueError('Invalid Crystal file')
    if not working() and (path.name != 'crystal_window.json' or path.parent.name != 'mini_players_v4' or path.parent.parent.name != 'TaskTimer_TestSandbox'):
        raise ValueError('Crystal state path must be inside TEST sandbox')
    for parent in (path, path.parent, path.parent.parent):
        if parent.is_symlink() or (hasattr(parent, 'is_junction') and parent.is_junction()):
            raise ValueError('Refusing reparse path in Crystal state path')
    return path


def normalize_state(data):
    d = data if isinstance(data, dict) else {}
    position = d.get('position')
    if not (isinstance(position, list) and len(position) == 2
            and all(type(v) is int and -32768 <= v <= 32768 for v in position)):
        position = None
    scale = d.get('scale')
    if type(scale) not in (int, float) or scale not in SCALES:
        scale = DEFAULT_STATE['scale']
    opacity = d.get('opacity')
    if type(opacity) not in (int, float) or opacity not in OPACITIES:
        opacity = DEFAULT_STATE['opacity']
    return {'compact': d.get('compact') if type(d.get('compact')) is bool else True,
            'scale': float(scale),
            'pinned': d.get('pinned') if type(d.get('pinned')) is bool else False,
            'opacity': float(opacity), 'position': position,
            'task_id': valid_task_id(d.get('task_id'))}


def read_crystal_state(path):
    path = _check_path(path)
    if not path.exists():
        return dict(DEFAULT_STATE)
    try:
        if path.stat().st_size > 8192:
            return dict(DEFAULT_STATE)
        content = path.read_text(encoding='utf-8')
        if len(content) > 8192:
            return dict(DEFAULT_STATE)
        return normalize_state(json.loads(content))
    except (OSError, UnicodeError, json.JSONDecodeError, ValueError):
        return dict(DEFAULT_STATE)


def write_crystal_state(path, state):
    path = _check_path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    _check_path(path)  # re-check after mkdir
    tmp = path.parent / ('.crystal-' + uuid.uuid4().hex + '.tmp')
    try:
        # exclusive create; never follows a pre-existing link
        with tmp.open('x', encoding='utf-8') as handle:
            json.dump(normalize_state(state), handle, ensure_ascii=False)
        _check_path(path)
        os.replace(tmp, path)
    finally:
        if tmp.exists():
            tmp.unlink()
