"""Explicit TEST-cloud sessions using the existing Yandex/Supabase protocols.

No default production URL, identity import, automatic upload, or WebDAV. A
separate approval is required for each network action. Supabase here transfers
whole snapshots; it does not pretend to be record synchronization.
"""
from __future__ import annotations
from dataclasses import dataclass, field
from pathlib import Path
import base64
import hashlib
import json
import os
import re
import shutil
import sqlite3
import tempfile
import urllib.parse
import urllib.request
from datetime import datetime, timezone
import uuid
from . import backup_live_access as backup
from .settings_live_access import check_test_settings_access

PORTABLE = frozenset(('tz_offset','show_exit_warning','volume_level','sound_type',
                      'v4_mini_player_kind','mini_player_opacity','athena_local_profile'))


class TestCloudError(RuntimeError):
    pass


def https_endpoint(value):
    if not isinstance(value,str) or len(value)>2048:
        raise TestCloudError("Некорректный адрес TEST-сервера")
    parsed = urllib.parse.urlsplit(value)
    if (parsed.scheme != 'https' or not parsed.hostname or parsed.username or
            parsed.password or parsed.query or parsed.fragment):
        raise TestCloudError('Требуется явный HTTPS-адрес TEST-сервера без credentials/query')
    return value.rstrip('/')


@dataclass(frozen=True)
class TestCloudConfig:
    provider: str
    endpoint: str
    account_label: str
    device_token: str = field(repr=False)
    environment: str = 'test'
    bucket_name: str = ''

    def __post_init__(self):
        if self.environment != 'test' or self.provider not in ('yandex','supabase'):
            raise TestCloudError('Разрешены только явно выбранные TEST Yandex/Supabase')
        https_endpoint(self.endpoint)
        if self.provider=='yandex' and (not isinstance(self.bucket_name,str) or
                not re.fullmatch(r'[a-z0-9][a-z0-9.-]{1,61}[a-z0-9]',self.bucket_name) or
                self.bucket_name=='tasktimer-cloud-backups'):
            raise TestCloudError('Укажи отдельный TEST-бакет Yandex; бакет 3.1.1 запрещён')
        if (not isinstance(self.account_label,str) or not self.account_label.strip() or len(self.account_label)>128
                or not isinstance(self.device_token,str) or not 8<=len(self.device_token)<=16_000):
            raise TestCloudError('Укажи TEST-аккаунт и device token')
        # A service-role JWT must never become desktop credentials.
        if self.device_token.count('.')==2:
            try:
                part=self.device_token.split('.')[1]
                payload=json.loads(base64.urlsafe_b64decode(part+'='*(-len(part)%4)))
                role=payload.get('role') if isinstance(payload,dict) else None
            except (ValueError, UnicodeError, TypeError):
                role=None
            if role=='service_role':
                raise TestCloudError('service_role запрещён в настольном клиенте')

    @classmethod
    def from_file(cls, path):
        path=Path(path)
        if path.is_symlink() or not path.is_file() or path.stat().st_size>16_384:
            raise TestCloudError('Небезопасный файл TEST-конфигурации')
        value=json.loads(path.read_text('utf-8'))
        if not isinstance(value,dict) or set(value)!={'provider','endpoint','account_label','device_token','environment','bucket_name'}:
            raise TestCloudError('Некорректные поля TEST-конфигурации')
        return cls(**value)


class _ExpectedHead:
    expected_head = ...
    def status(self):
        result=super().status()
        if self.expected_head is not ...:
            current=result.get('backup_id') if result.get('has_backup') else None
            if current != self.expected_head:
                raise TestCloudError('Облачная копия изменилась. Загрузка остановлена; перечитай статус.')
        return result


def existing_client(config, db_file, settings_file):
    from .profile_mode import working
    if config.environment=='work' and not working():raise TestCloudError('Рабочее облако недоступно в TEST')
    if config.provider=='yandex':
        from tabs.yandex_tasktimer_cloud import YandexTaskTimerCloudClient
        class Client(_ExpectedHead, YandexTaskTimerCloudClient):
            APPLICATION_VERSION='4.0 DEV'
        if config.environment=='test' and config.endpoint.rstrip('/')==YandexTaskTimerCloudClient.API_URL.rstrip('/'):
            raise TestCloudError('Стандартный сервер 3.1.1 запрещён; требуется отдельный TEST API Gateway')
        client=Client(api_url=config.endpoint,device_token=config.device_token,
                      db_file=str(db_file),settings_file=str(settings_file))
        client.BUCKET_NAME=config.bucket_name
        return client
    from tabs.tasktimer_cloud import TaskTimerCloudClient
    class Client(_ExpectedHead, TaskTimerCloudClient):
        APPLICATION_VERSION='4.0 DEV'
    return Client(config.endpoint, config.device_token, str(db_file), str(settings_file))


def portable_settings(value):
    return {k:v for k,v in value.items() if k in PORTABLE}


def _download_https(url, path, limit):
    if urllib.parse.urlsplit(url).scheme != 'https':
        raise TestCloudError('Небезопасный URL скачивания')
    total=0
    with urllib.request.urlopen(url,timeout=30) as response, Path(path).open('xb') as target:
        if urllib.parse.urlsplit(response.geturl()).scheme != 'https':
            raise TestCloudError('Небезопасное перенаправление скачивания')
        while block:=response.read(1024*1024):
            total+=len(block)
            if total>limit: raise TestCloudError('Размер облачного файла превышает лимит')
            target.write(block)
        target.flush(); os.fsync(target.fileno())


def verified_supabase_download(client, folder):
    result=client._request('sync-download')  # Existing Edge Function contract.
    if not result.get('has_backup'): raise TestCloudError('В TEST-облаке нет копии')
    files=result.get('files',{})
    manifest_entry=files.get('manifest_json') or files.get('manifest')
    if not isinstance(manifest_entry,dict) or not manifest_entry.get('url'):
        raise TestCloudError('Сервер Supabase не вернул URL manifest; непроверенное восстановление запрещено')
    manifest_path=folder/'manifest-cloud.json'
    _download_https(manifest_entry['url'],manifest_path,64_000)
    manifest=json.loads(manifest_path.read_text('utf-8'))
    if (not isinstance(manifest,dict) or manifest.get('format_version')!=1 or
        manifest.get('application')!='TaskTimer' or manifest.get('backup_id')!=result.get('backup_id')):
        raise TestCloudError('Некорректная идентичность облачного manifest')
    for key,name,hash_key,limit in (
        ('tasks_db','tasks_test.db','database_sha256',2_000_000_000),
        ('settings_json','settings_test.json','settings_sha256',2_000_000)):
        _download_https(files[key]['url'],folder/name,limit)
        if backup._sha(folder/name)!=manifest.get(hash_key):
            raise TestCloudError('Облачный SHA-256 не совпадает: '+name)
    return result


class TestCloudSession:
    def __init__(self, host, config, *, client_factory=existing_client):
        check_test_settings_access(host)
        if config.environment=='work' and host.is_test_mode:raise TestCloudError('Рабочее облако недоступно в TEST')
        self.host, self.config, self.client_factory = host, config, client_factory
        self.identity = None
        self.expected_head = None

    def _approved(self, approved):
        check_test_settings_access(self.host)
        if approved is not True:
            raise TestCloudError('Для обращения к выбранному TEST-аккаунту требуется подтверждение')

    def connect(self, *, approved=False):
        self._approved(approved)
        client=self.client_factory(self.config,self.host.db_file,self.host.settings_file)
        status=client.status()
        if not isinstance(status,dict) or not status.get('device_id') or not status.get('device_type'):
            raise TestCloudError('Сервер не подтвердил identity TEST-устройства')
        self.identity=status
        self.expected_head=status.get('backup_id') if status.get('has_backup') else None
        return {k:status.get(k) for k in ('device_id','device_type','has_backup','backup_id')}

    def _connected(self):
        if self.identity is None: raise TestCloudError('Сначала проверь подключение к TEST-аккаунту')

    def upload(self, *, approved=False):
        self._approved(approved); self._connected()
        profile=backup._profile_for_host(self.host)
        # Coherent read-only online snapshot; caller's live DB is never uploaded.
        snapshot=backup._make_snapshot(profile,'TEST')
        with tempfile.TemporaryDirectory(prefix='.v4-cloud-upload-',dir=profile) as tmp:
            folder=Path(tmp)
            shutil.copy2(snapshot/'tasks_test.db',folder/'tasks_test.db')
            value=json.loads((snapshot/'settings_test.json').read_text('utf-8'))
            backup._write_json(folder/'settings_test.json',portable_settings(value))
            client=self.client_factory(self.config,folder/'tasks_test.db',folder/'settings_test.json')
            client.expected_head=self.expected_head
            result=client.upload(base_backup_id=self.expected_head)
            if not isinstance(result,dict) or not result.get('backup_id'):
                raise TestCloudError('Сервер не подтвердил commit резервной копии')
            self.expected_head=result['backup_id']
            return result

    def stage_download(self, *, approved=False):
        self._approved(approved); self._connected()
        profile=backup._profile_for_host(self.host)
        with tempfile.TemporaryDirectory(prefix='.v4-cloud-download-',dir=profile) as tmp:
            folder=Path(tmp)
            client=self.client_factory(self.config,folder/'tasks_test.db',folder/'settings_test.json')
            if self.config.provider=='supabase':
                result=verified_supabase_download(client,folder)
            else:
                result=client.download(str(folder/'tasks_test.db'),str(folder/'settings_test.json'))
            backup._validate_pair(folder)
            # Never import credentials, machine-local paths, or identity from cloud.
            local=json.loads(Path(self.host.settings_file).read_text('utf-8'))
            remote=json.loads((folder/'settings_test.json').read_text('utf-8'))
            (folder/'settings_test.json').unlink()
            backup._write_json(folder/'settings_test.json',{**local,**portable_settings(remote)})
            manifest={'format':backup.FORMAT,'kind':backup.profile_kind(),'created_utc':datetime.now(timezone.utc).isoformat(),
                'files':{n:{'size':(folder/n).stat().st_size,'sha256':backup._sha(folder/n)} for n in backup.FILES}}
            backup._write_json(folder/'manifest.json',manifest)
            backup._validate_snapshot(folder)
            name='V4-'+backup.profile_kind()+'-'+datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S')+'-'+uuid.uuid4().hex[:8]
            target=backup._folder(profile)/name
            shutil.copytree(folder,target)
            backup.stage_test_restore(self.host,name)
            return {'local_snapshot':name,'backup_id':result.get('backup_id'),'restart_required':True}
