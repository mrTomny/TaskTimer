"""DEV resource identity and an OS-released lock for the isolated TEST profile."""
from __future__ import annotations
from contextlib import contextmanager
import json
import os
from pathlib import Path
import sys


def resource_root():
    return Path(getattr(sys, '_MEIPASS', Path(__file__).resolve().parents[1])).resolve()


def dev_root_allowed(root):
    root = Path(root)
    if not getattr(sys, 'frozen', False):
        return root.name == 'TaskTimer-4-DEV'
    marker = resource_root() / 'tasktimer-v4-runtime.json'
    try:
        value = json.loads(marker.read_text('utf-8'))
    except (OSError, ValueError):
        return False
    legacy={'application':'TaskTimer','version':'4.0','channel':'DEV','profile':'TaskTimer_TestSandbox'}
    dual={'application':'TaskTimer','version':'4.0','channel':'DEV','profiles':['TaskTimer','TaskTimer_TestSandbox'],'default_profile':'TaskTimer'}
    return root.resolve()==resource_root() and value in (legacy,dual)


@contextmanager
def test_profile_lock():
    appdata = os.environ.get('APPDATA')
    if not appdata:
        raise RuntimeError('APPDATA не задан; TEST-профиль не подтверждён')
    parent = Path(appdata).resolve()
    if not parent.is_dir():
        raise RuntimeError('APPDATA directory is missing')
    from .profile_mode import working
    path = parent / ('.tasktimer-v4-work.lock' if working() else '.tasktimer-v4-test.lock')
    if path.is_symlink():
        raise RuntimeError('Linked TEST lock refused')
    # Lock a persistent file; unlinking a live lock creates an inode race.
    stream = path.open('a+b')
    acquired = False
    try:
        if os.name == 'nt':
            import msvcrt
            stream.seek(0, 2)
            if stream.tell() == 0:
                stream.write(b'\0'); stream.flush()
            stream.seek(0)
            try:
                msvcrt.locking(stream.fileno(), msvcrt.LK_NBLCK, 1)
            except OSError as exc:
                raise RuntimeError('TaskTimer V4 TEST уже запущен. Закрой его перед восстановлением.') from exc
        else:
            import fcntl
            try:
                fcntl.flock(stream, fcntl.LOCK_EX | fcntl.LOCK_NB)
            except OSError as exc:
                raise RuntimeError('TaskTimer V4 TEST уже запущен.') from exc
        acquired = True
        yield
    finally:
        if acquired:
            if os.name == 'nt':
                stream.seek(0); msvcrt.locking(stream.fileno(), msvcrt.LK_UNLCK, 1)
            else:
                fcntl.flock(stream, fcntl.LOCK_UN)
        stream.close()
