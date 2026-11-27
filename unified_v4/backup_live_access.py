"""Local TEST backup/restore adapter for the legacy TaskTimer Backups folder.

The original LocalBackupManager uses shutil.copy2 on a potentially open SQLite
file. V4 deliberately retains its folder convention, but uses SQLite's online
backup API. Restore is staged and applied ONLY before the V4 host opens its DB.
No cloud operations or production-profile access are provided here.
"""
from __future__ import annotations

from unified_v4.runtime import dev_root_allowed

import hashlib
import json
import os
import re
import shutil
import sqlite3
import sys
import tempfile
import uuid
from contextlib import closing
from datetime import datetime, timezone
from pathlib import Path

from .settings_live_access import check_test_settings_access

FORMAT = 'tasktimer-v4-local-1'
FILES = ('tasks_test.db', 'settings_test.json')
from .profile_mode import kind as profile_kind,working,live_name

def live_path(profile,name):
    target=profile/live_name(name) if working() and profile.name=='TaskTimer' else profile/name
    if target.is_symlink() or target.resolve().parent!=profile.resolve():raise BackupAccessError('Файл данных перенаправлен')
    return target
BACKUP_RE = re.compile(r'^V4-(?:TEST|WORK)-\d{8}T\d{6}-[0-9a-f]{8}$')
SAFETY_RE = re.compile(r'^V4-SAFETY-\d{8}T\d{6}-[0-9a-f]{8}$')
PENDING = '.v4-restore-pending'
MARKER = 'applying.json'


class BackupAccessError(RuntimeError):
    """Fail closed when backup safety, integrity or environment is uncertain."""


def _guard_folder(path: Path, parent: Path) -> Path:
    """Reject symlink/junction redirection out of the verified TEST tree."""
    if path.is_symlink() or (hasattr(path, 'is_junction') and path.is_junction()):
        raise BackupAccessError('Папка перенаправлена через ссылку/junction')
    parent = parent.resolve()
    candidate = path.resolve()
    if candidate != parent / path.name:
        raise BackupAccessError('Путь вышел за границы TEST-каталога')
    return candidate


def _profile_for_host(host) -> Path:
    check_test_settings_access(host)
    return _guard_folder(Path(host.app_dir), Path(os.environ['APPDATA']).resolve())


def verify_test_launch_context() -> Path:
    """Independent no-host verification BEFORE the DB manager is constructed."""
    from .profile_mode import working,selected
    if working():return selected().verify()
    root = Path(__file__).resolve().parents[1]
    if not dev_root_allowed(root):
        raise BackupAccessError('Восстановление разрешено только в TaskTimer-4-DEV')
    if '--test' not in sys.argv:
        raise BackupAccessError('Восстановление требует --test')
    appdata = os.getenv('APPDATA')
    if not appdata:
        raise BackupAccessError('APPDATA не задан')
    profile = Path(appdata).resolve() / 'TaskTimer_TestSandbox'
    if profile.exists() and not profile.is_dir():
        raise BackupAccessError('TEST-профиль не является каталогом')
    return _guard_folder(profile, Path(appdata).resolve())


def _folder(profile: Path) -> Path:
    backup = profile / 'Backups'  # Legacy LocalBackupManager.backup_dir
    _guard_folder(backup, profile)
    backup.mkdir(exist_ok=True)
    return _guard_folder(backup, profile)


def _sha(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open('rb') as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b''):
            digest.update(chunk)
    return digest.hexdigest()


def _write_json(path: Path, data: dict) -> None:
    with path.open('x', encoding='utf-8') as fp:
        json.dump(data, fp, ensure_ascii=False, indent=2)
        fp.write('\n')
        fp.flush()
        os.fsync(fp.fileno())


def _validate_settings(path: Path) -> None:
    if not path.is_file() or path.is_symlink() or path.stat().st_size > 2_000_000:
        raise BackupAccessError('Некорректный размер/тип TEST-настроек')
    try:
        with path.open('r', encoding='utf-8') as stream:
            payload = json.load(stream)
    except (ValueError, UnicodeError, OSError) as exc:
        raise BackupAccessError('TEST-настройки не являются корректным JSON') from exc
    if not isinstance(payload, dict):
        raise BackupAccessError('Настройки должны содержать JSON-объект')
    # Restore must enforce the same semantics as startup, before any staging
    # or replacement, rather than leave the next launch with unusable settings.
    from .stability_preflight import _check_settings, TestProfileIntegrityError
    try:
        _check_settings(path)
    except TestProfileIntegrityError as exc:
        raise BackupAccessError('Содержимое TEST-настроек не прошло проверку: '+str(exc)) from exc


def _db_connection_readonly(path: Path):
    # Path.as_uri() escapes spaces and # (especially important on Windows).
    return sqlite3.connect(path.resolve().as_uri() + '?mode=ro', uri=True, timeout=3)


def _validate_db(path: Path) -> None:
    if not path.is_file() or path.is_symlink() or path.stat().st_size > 2_000_000_000:
        raise BackupAccessError('Некорректный размер/тип TEST-базы')
    try:
        with closing(_db_connection_readonly(path)) as db:
            integrity = db.execute('PRAGMA integrity_check').fetchone()
            if not integrity or integrity[0] != 'ok':
                raise BackupAccessError('SQLite integrity_check: FAIL')
            if not db.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='tasks'").fetchone():
                raise BackupAccessError('В базе отсутствует таблица tasks')
    except (sqlite3.Error, OSError) as exc:
        raise BackupAccessError('Невозможно проверить SQLite-копию') from exc
    # Valid SQLite pages alone do not guarantee loadable TaskTimer data.
    from .stability_preflight import _check_sqlite, TestProfileIntegrityError
    try:
        _check_sqlite(path)
    except TestProfileIntegrityError as exc:
        raise BackupAccessError('Содержимое TEST-копии не прошло проверку: '+str(exc)) from exc


def _validate_pair(folder: Path) -> None:
    for name in FILES:
        file_path = live_path(folder,name)
        if file_path.is_symlink():
            raise BackupAccessError('Ссылка вместо файла резервной копии')
    _validate_db(live_path(folder,FILES[0]))
    _validate_settings(live_path(folder,FILES[1]))


def _validate_snapshot(folder: Path, kind: str = None) -> dict:
    kind=kind or profile_kind()
    if not folder.is_dir() or folder.is_symlink() or (hasattr(folder, 'is_junction') and folder.is_junction()):
        raise BackupAccessError('Каталог копии не найден или является ссылкой')
    manifest_path = folder / 'manifest.json'
    if not manifest_path.is_file() or manifest_path.is_symlink() or manifest_path.stat().st_size > 16_384:
        raise BackupAccessError('Отсутствует безопасный manifest.json')
    try:
        manifest = json.loads(manifest_path.read_text('utf-8'))
    except (ValueError, UnicodeError, OSError) as exc:
        raise BackupAccessError('Манифест копии повреждён') from exc
    if (not isinstance(manifest, dict) or manifest.get('format') != FORMAT or
            manifest.get('kind') != kind or not isinstance(manifest.get('files'), dict) or
            set(manifest['files']) != set(FILES)):
        raise BackupAccessError('Несовместимый формат или тип резервной копии')
    for name in FILES:
        data = manifest['files'][name]
        target = folder / name
        if not isinstance(data, dict) or not isinstance(data.get('size'), int) or not isinstance(data.get('sha256'), str):
            raise BackupAccessError('Повреждён список файлов копии')
        if not target.is_file() or target.is_symlink() or target.stat().st_size != data['size']:
            raise BackupAccessError('Отсутствует файл или размер отличается: ' + name)
        if _sha(target) != data['sha256']:
            raise BackupAccessError('SHA-256 отличается: ' + name)
    _validate_pair(folder)
    return manifest


def _make_snapshot(profile: Path, kind: str) -> Path:
    if kind=='TEST':kind=profile_kind()
    if kind not in ('TEST','WORK', 'SAFETY'):
        raise BackupAccessError('Неизвестный вид копии')
    _guard_folder(profile, profile.parent)
    source_db, source_settings = (live_path(profile,name) for name in FILES)
    if not source_db.is_file() or not source_settings.is_file():
        raise BackupAccessError('Тестовая база или настройки отсутствуют; копия не создаётся')
    _validate_settings(source_settings)
    _validate_db(source_db)
    backup_dir = _folder(profile)
    name = 'V4-' + kind + '-' + datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S') + '-' + uuid.uuid4().hex[:8]
    temporary = backup_dir / ('.building-' + uuid.uuid4().hex)
    final = backup_dir / name
    temporary.mkdir()
    try:
        # SQLite.online-backup() is transactionally coherent even when the app is running.
        with closing(_db_connection_readonly(source_db)) as live:
            with closing(sqlite3.connect(str(temporary / FILES[0]))) as backup:
                live.backup(backup, pages=100, sleep=0.05)
        shutil.copy2(source_settings, temporary / FILES[1])
        _validate_pair(temporary)
        manifest = {'format': FORMAT, 'kind': kind,
                    'created_utc': datetime.now(timezone.utc).isoformat(),
                    'files': {n: {'size': (temporary/n).stat().st_size, 'sha256': _sha(temporary/n)}
                              for n in FILES}}
        _write_json(temporary / 'manifest.json', manifest)
        _validate_snapshot(temporary, kind)
        temporary.rename(final)
        return final
    except Exception:
        shutil.rmtree(temporary, ignore_errors=True)
        raise


def create_test_backup(host) -> str:
    profile = _profile_for_host(host)
    return _make_snapshot(profile, 'TEST').name


def list_test_backups(host) -> list[str]:
    profile = _profile_for_host(host)
    return sorted((p.name for p in _folder(profile).iterdir()
                   if BACKUP_RE.fullmatch(p.name) and p.is_dir() and not p.is_symlink()), reverse=True)


def stage_test_restore(host, name: str) -> str:
    profile = _profile_for_host(host)
    if not isinstance(name, str) or not BACKUP_RE.fullmatch(name):
        raise BackupAccessError('Недопустимое имя копии')
    source = _folder(profile) / name
    _validate_snapshot(source)
    pending = profile / PENDING
    if pending.exists() or pending.is_symlink() or (profile/'.v4-full-restore-pending').exists():
        raise BackupAccessError('Уже назначено восстановление; сначала перезапусти приложение')
    temp = profile / ('.v4-restore-stage-' + uuid.uuid4().hex)
    temp.mkdir()
    try:
        for file in (*FILES, 'manifest.json'):
            shutil.copy2(source / file, temp / file)
        _validate_snapshot(temp)
        temp.rename(pending)
        return name
    except Exception:
        shutil.rmtree(temp, ignore_errors=True)
        raise


def _rollback_using_safety(profile: Path, safety: Path) -> None:
    _validate_snapshot(safety, 'SAFETY')
    for name in FILES:
        temp = profile / ('.v4-recover-' + uuid.uuid4().hex)
        try:
            shutil.copy2(safety / name, temp)
            os.replace(temp, live_path(profile,name))
        finally:
            if temp.exists():
                temp.unlink()
    _validate_pair(profile)


def _checkpoint_existing_db(path: Path) -> None:
    """Avoid restoring over an uncheckpointed SQLite WAL from a prior crash."""
    if not path.is_file() or path.is_symlink():
        raise BackupAccessError('Текущая TEST-база отсутствует')
    with closing(sqlite3.connect(str(path), timeout=1)) as db:
        mode = db.execute('PRAGMA journal_mode').fetchone()
        if mode and str(mode[0]).lower() == 'wal':
            result = db.execute('PRAGMA wal_checkpoint(TRUNCATE)').fetchone()
            if not result or result[0] != 0:
                raise BackupAccessError('SQLite WAL занят; закрой все другие копии TaskTimer DEV')
    wal = Path(str(path) + '-wal')
    if wal.exists() and wal.stat().st_size > 0:
        raise BackupAccessError('Остался активный SQLite WAL; восстановление остановлено')


def apply_pending_test_restore() -> bool:
    """Call in unified_v4.launcher BEFORE importing unified_v4.host/V4Host."""
    profile = verify_test_launch_context()
    pending = profile / PENDING
    if not pending.exists() and not pending.is_symlink():
        return False
    _guard_folder(pending, profile)
    marker = pending / MARKER
    if marker.exists():
        # Previous process died mid-apply. Restore preimage instead of guessing.
        try:
            saved = json.loads(marker.read_text('utf-8'))
            name = saved.get('safety') if isinstance(saved, dict) else ''
            if not isinstance(name, str) or not SAFETY_RE.fullmatch(name):
                raise BackupAccessError('Неправильный recovery journal')
            safety = _folder(profile) / name
            _rollback_using_safety(profile, safety)
        except Exception as exc:
            raise BackupAccessError('Восстановление прервано; автоматический откат не удался. Не запускай приложение: ' + str(exc)) from exc
        shutil.rmtree(pending)
        raise BackupAccessError('После аварийного прерывания возвращены предыдущие TEST-данные. Запусти V4 повторно.')
    _validate_snapshot(pending)
    _checkpoint_existing_db(live_path(profile,FILES[0]))
    safety = _make_snapshot(profile, 'SAFETY')
    _write_json(marker, {'safety': safety.name})
    # The journal survives process crashes, and safety copy is never auto-removed.
    try:
        for name in FILES:
            temp = profile / ('.v4-apply-' + uuid.uuid4().hex)
            try:
                shutil.copy2(pending / name, temp)
                os.replace(temp, live_path(profile,name))
            finally:
                if temp.exists():
                    temp.unlink()
        _validate_pair(profile)
    except Exception as exc:
        try:
            _rollback_using_safety(profile, safety)
            shutil.rmtree(pending)
        except Exception as recovery_exc:
            raise BackupAccessError('ОШИБКА ВОССТАНОВЛЕНИЯ; автоматический откат не удался: ' + str(recovery_exc)) from exc
        raise BackupAccessError('Восстановление отменено; прежние TEST-данные возвращены: ' + str(exc)) from exc
    shutil.rmtree(pending)
    return True
