"""Strict TEST-only boundary for the first V4 settings integration.

Only named, existing TaskTimer settings may be edited. This module never
imports a production settings manager, opens a database, or calls cloud code.
"""
from __future__ import annotations

from unified_v4.runtime import dev_root_allowed

import json
import os
import sys
import tempfile
from pathlib import Path


class SettingsAccessError(RuntimeError):
    pass


# UI key -> (existing settings.json key, persisted type).
WRITABLE = {
    'athena_reminders_enabled':'athena_reminders_enabled',
    'athena_reminder_lead_minutes':'athena_reminder_lead_minutes',
    'athena_reminder_quiet_enabled':'athena_reminder_quiet_enabled',
    'athena_reminder_quiet_start':'athena_reminder_quiet_start',
    'athena_reminder_quiet_end':'athena_reminder_quiet_end',
    'show_exit_warning': 'show_exit_warning',
    'volume_level': 'volume_level',
    'mini_player_style': 'mini_player_style',
    'v4_mini_player_kind': 'v4_mini_player_kind',
    'mini_player_opacity_percent': 'mini_player_opacity',
    'tz_offset': 'tz_offset',
    'sound_type': 'sound_type',
    'sound_path': 'sound_path',
    'athena_local_profile': 'athena_local_profile',
    'screenshots_dir': 'screenshots_dir',
    'beta_channel': 'beta_channel',
    'tasktimer_cloud_provider':'tasktimer_cloud_provider',
    'v4_auto_backup':'v4_auto_backup',
    'v4_cloud_backup_on_exit':'v4_cloud_backup_on_exit',
    'backup_interval_hours':'backup_interval_hours',
    'backup_retention_count':'backup_retention_count',
}

DEFAULTS = {
    'athena_reminders_enabled':True,
    'athena_reminder_lead_minutes':5,
    'athena_reminder_quiet_enabled':True,
    'athena_reminder_quiet_start':22,
    'athena_reminder_quiet_end':8,
    'show_exit_warning': True,
    'volume_level': 100,
    'mini_player_style': 'circular',
    'v4_mini_player_kind': 'crystal',
    'mini_player_opacity': 0.5,
    'tz_offset': 3,
    'sound_type': 'system',
    'sound_path': '',
    'athena_local_profile': 'full',
    'screenshots_dir': '',
    'beta_channel': False,
    'v4_auto_backup':True,
    'backup_interval_hours':24,
    'backup_retention_count':14,
}


def check_test_settings_access(host):
    """Validate project, launch mode, Windows profile and host bindings."""
    from .profile_mode import working,check_host,selected
    if working():
        return check_host(host,settings=True)/selected().settings
    root = Path(__file__).resolve().parents[1]
    if not dev_root_allowed(root):
        raise SettingsAccessError('Settings V4 blocked outside TaskTimer-4-DEV')
    if '--test' not in sys.argv or not getattr(host, 'is_test_mode', False):
        raise SettingsAccessError('Settings V4 requires active --test mode')
    appdata = os.getenv('APPDATA')
    if not appdata:
        raise SettingsAccessError('Settings V4 cannot verify APPDATA')
    raw_profile = Path(appdata) / 'TaskTimer_TestSandbox'
    if raw_profile.is_symlink() or (hasattr(raw_profile,'is_junction') and raw_profile.is_junction()):
        raise SettingsAccessError('Linked TEST profile refused')
    profile = raw_profile.resolve()
    for name in ('tasks_test.db','settings_test.json'):
        candidate = profile / name
        if candidate.is_symlink() or candidate.resolve().parent != profile:
            raise SettingsAccessError('Redirected TEST file refused')
    if Path(getattr(host, 'app_dir', '')).resolve() != profile:
        raise SettingsAccessError('Settings V4 blocked: unexpected profile')
    if Path(getattr(host, 'db_file', '')).resolve() != (profile / 'tasks_test.db').resolve():
        raise SettingsAccessError('Settings V4 blocked: host database differs')
    path = (profile / 'settings_test.json').resolve()
    if Path(getattr(host, 'settings_file', '')).resolve() != path:
        raise SettingsAccessError('Settings V4 blocked: wrong settings target')
    service = getattr(host, 'settings_service', None)
    if Path(getattr(service, 'settings_file', '')).resolve() != path:
        raise SettingsAccessError('Settings V4 blocked: foreign settings service')
    return path


def _read_json(path):
    if not path.exists():
        return {}
    if not path.is_file() or path.stat().st_size > 2_000_000:
        raise SettingsAccessError('Invalid TEST settings file')
    try:
        with path.open('r', encoding='utf-8') as fp:
            value = json.load(fp)
    except (OSError, UnicodeError, ValueError) as exc:
        raise SettingsAccessError('Cannot read TEST settings JSON; no values changed') from exc
    if not isinstance(value, dict):
        raise SettingsAccessError('TEST settings must contain a JSON object')
    return value


def read_test_settings(host):
    """Read only the TEST settings, retaining unset keys as verified defaults."""
    return {**DEFAULTS, **_read_json(check_test_settings_access(host))}


def _validated_setting(key, value, host=None):
    if key in ('athena_reminders_enabled','athena_reminder_quiet_enabled'):
        if type(value) is not bool:raise ValueError('Требуется переключатель напоминаний')
        return key,value
    if key=='athena_reminder_lead_minutes':
        if type(value) is not int or value not in (5,15,30,60):raise ValueError('Выбери 5, 15, 30 или 60 минут')
        return key,value
    if key in ('athena_reminder_quiet_start','athena_reminder_quiet_end'):
        if type(value) is not int or not 0<=value<=23:raise ValueError('Час должен быть от 0 до 23')
        return key,value
    if key=='tasktimer_cloud_provider':
        if value not in ('supabase','yandex'):raise ValueError('Неизвестный провайдер')
        return key,value
    if key in ('v4_auto_backup','v4_cloud_backup_on_exit'):
        if type(value) is not bool:raise ValueError('Требуется переключатель автокопирования')
        return key,value
    if key=='backup_interval_hours':
        if type(value) is not int or value not in (1,6,24,168):raise ValueError('Недопустимый интервал')
        return key,value
    if key=='backup_retention_count':
        if type(value) is not int or not 3<=value<=60:raise ValueError('Количество копий: от 3 до 60')
        return key,value
    if key == 'show_exit_warning':
        if type(value) is not bool:
            raise ValueError('show_exit_warning requires bool')
        return 'show_exit_warning', value
    if key == 'volume_level':
        if type(value) is not int or not 0 <= value <= 100:
            raise ValueError('volume_level requires an integer from 0 to 100')
        return 'volume_level', value
    if key == 'v4_mini_player_kind':
        if type(value) is not str or value not in ('crystal', 'athena'):
            raise ValueError('Unknown V4 mini-player variant')
        return 'v4_mini_player_kind', value
    if key == 'mini_player_style':
        options = {'Плавающий': 'circular', 'Встроенный': 'square', 'Песочные часы': 'hourglass'}
        if value not in options:
            raise ValueError('Unknown mini-player style')
        return 'mini_player_style', options[value]
    if key == 'mini_player_opacity_percent':
        if type(value) is not int or not 20 <= value <= 100:
            raise ValueError('mini_player_opacity requires an integer from 20 to 100')
        return 'mini_player_opacity', round(value / 100, 2)
    if key == 'tz_offset':
        if type(value) is not int or not -12 <= value <= 12:
            raise ValueError('tz_offset requires an integer from -12 to +12')
        return 'tz_offset', value
    if key == 'sound_type':
        if type(value) is not str or value not in (
            'system', 'athena_voice', 'preset_gong', 'preset_bell',
            'preset_retro', 'custom',
        ):
            raise ValueError('Unknown sound_type')
        return 'sound_type', value
    if key == 'sound_path':
        if type(value) is not str or len(value) > 2048:
            raise ValueError('Invalid sound path')
        candidate = Path(value)
        if candidate.suffix.lower() not in ('.wav', '.mp3') or not candidate.is_file():
            raise ValueError('Choose an existing WAV or MP3 file')
        return 'sound_path', str(candidate)
    if key == 'athena_local_profile':
        # Exactly the profiles defined in AI.core.local_classifier.MODEL_PROFILES.
        # This does NOT install a model or enable chat access.
        if type(value) is not str or value not in ('lite', 'full'):
            raise ValueError('Unknown Athena model profile')
        return 'athena_local_profile', value
    if key == 'screenshots_dir':
        if type(value) is not str or len(value) > 2048:
            raise ValueError('Invalid screenshots folder')
        from tabs.screenshot_paths import validate_screenshot_folder
        root = Path(getattr(host,'test_screenshots_dir','')).resolve()
        try:validated=validate_screenshot_folder(value,root.parent)
        except ValueError as exc:raise SettingsAccessError(str(exc)) from exc
        return 'screenshots_dir', validated
    if key == 'beta_channel':
        if type(value) is not bool:
            raise ValueError('beta_channel requires bool')
        return 'beta_channel', value
    raise SettingsAccessError('Unsupported settings key; saving blocked')


def save_test_setting(host, key, value):
    """Atomically update one allowlisted TEST field, preserving all other keys.

    Host state changes only AFTER the file replacement succeeds. On failure,
    the previous settings file is left unchanged and the UI can show an error.
    """
    path = check_test_settings_access(host)
    field, normalized = _validated_setting(key, value, host)
    previous = _read_json(path)
    updated = previous.copy()
    updated[field] = normalized
    if previous.get(field) == normalized:
        setattr(host, field, normalized)
        return normalized
    if not path.parent.is_dir():
        raise SettingsAccessError('TEST profile directory is missing')
    payload = (json.dumps(updated, ensure_ascii=False, indent=4) + '\n').encode('utf-8')
    if len(payload) > 2_000_000:
        raise SettingsAccessError('TEST settings payload too large')
    tmp_name = None
    try:
        fd, tmp_name = tempfile.mkstemp(prefix='.tt4-settings-', suffix='.tmp', dir=str(path.parent))
        with os.fdopen(fd, 'wb') as out:
            out.write(payload)
            out.flush()
            os.fsync(out.fileno())
        os.replace(tmp_name, path)
        tmp_name = None
    finally:
        if tmp_name is not None:
            try:
                os.unlink(tmp_name)
            except OSError:
                pass
    setattr(host, field, normalized)
    return normalized
