"""Reference-compatible cloud accounts for the explicitly selected WORK profile."""
from dataclasses import dataclass,field
from pathlib import Path
from .cloud_backup import TestCloudConfig,TestCloudSession,existing_client
from .settings_live_access import check_test_settings_access,read_test_settings


@dataclass(frozen=True)
class WorkCloudConfig:
    provider:str
    endpoint:str
    account_label:str
    device_token:str=field(repr=False)
    environment:str='work'
    bucket_name:str=''
    def __post_init__(self):
        if self.environment!='work' or self.provider not in ('yandex','supabase'):raise ValueError('Неверный рабочий провайдер')
        # Shared HTTPS/token validation, including rejection of service-role credentials.
        TestCloudConfig('supabase',self.endpoint,self.account_label,self.device_token)
        if self.provider=='yandex':
            import re
            if not re.fullmatch(r'[a-z0-9][a-z0-9.-]{1,61}[a-z0-9]',self.bucket_name):raise ValueError('Неверный бакет')


def defaults(provider):
    if provider=='yandex':
        from tabs.yandex_tasktimer_cloud import YandexTaskTimerCloudClient as Client
        return Client.API_URL,Client.BUCKET_NAME
    from tabs.cloud_manager import TASKTIMER_CLOUD_URL
    return TASKTIMER_CLOUD_URL,''


def load_session(host,provider):
    check_test_settings_access(host)
    if host.is_test_mode:raise ValueError('Рабочее облако недоступно в TEST')
    from .cloud_account import load_account
    config=load_account(host,provider)
    if config and config.environment=='work' and config.provider==provider:
        session=TestCloudSession(host,config);session.identity={'saved':True};return session
    # Read-only adoption of the reference binding. No state migration or network call.
    from tabs.cloud_state import CloudStateManager
    folder=Path(host.app_dir);state=folder/('cloud_state_'+provider+'.json')
    if not state.exists() and provider=='supabase':state=folder/'cloud_state.json'
    if not state.exists():return None
    if state.is_symlink() or state.stat().st_size>65536:raise ValueError('Небезопасный файл привязки')
    identity=CloudStateManager(state_file=str(state),provider=provider).load()
    if not identity:return None
    if not all(identity.get(k) for k in ('sync_id','device_id','device_token')):raise ValueError('Привязка неполна')
    endpoint,bucket=defaults(provider)
    config=WorkCloudConfig(provider,endpoint,identity.get('device_name') or 'TaskTimer PC',identity['device_token'],bucket_name=bucket)
    session=TestCloudSession(host,config);session.identity=identity;return session


def sessions(host):
    if not hasattr(host,'_v4_work_cloud_sessions'):host._v4_work_cloud_sessions={}
    return host._v4_work_cloud_sessions


def get_session(host,provider):
    cache=sessions(host)
    if provider not in cache:cache[provider]=load_session(host,provider)
    return cache[provider]


def begin_exit_backup(host,event):
    if host.is_test_mode or getattr(host,'_v4_cloud_exit_done',False):return False
    settings=read_test_settings(host)
    if not settings.get('v4_cloud_backup_on_exit',False):return False
    from .settings_jobs import settings_jobs
    from .system_messages_integration import show_v4_warning
    event.ignore();hub=settings_jobs(host)
    if 'cloud_exit' in hub.workers:return True
    provider=settings.get('tasktimer_cloud_provider','supabase')
    try:
        session=get_session(host,provider)
        if session is None:raise ValueError('Сначала подключи TaskTimer Cloud в настройках.')
        ws=getattr(host,'_v4_crystal_workspace',None)
        if ws and (ws.screens['home'].flush_notes() is False or ws.screens['notes'].flush_pending() is False):raise ValueError('Не удалось сохранить текст перед выходом.')
        host.save_settings()
    except Exception:
        host.force_quit=False;show_v4_warning(host,'Облачная копия не создана','Проверь подключение в «Данных и резервировании». Приложение осталось открытым.');return True
    def operation(worker):
        worker.check_cancel();session.connect(approved=True)
        return session.upload(approved=True)
    def complete():
        if 'cloud_exit' in hub.workers:return
        hub.changed.disconnect(complete)
        if 'cloud_exit' in hub.results:
            host._v4_cloud_exit_done=True;host.force_quit=True;host.close()
        else:
            host.force_quit=False
            show_v4_warning(host,'Облачная копия не создана','Сервер не подтвердил сохранение. Приложение осталось открытым; повтори выход или отключи автокопию в настройках.')
    hub.changed.connect(complete)
    hub.start('cloud_exit',operation)
    return True
