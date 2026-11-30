"""Explicit TEST account workflows using the existing provider protocol."""
from dataclasses import asdict,replace
import json,os,tempfile
from pathlib import Path
from .cloud_backup import TestCloudConfig,TestCloudSession,existing_client,TestCloudError
from .settings_live_access import check_test_settings_access


def credential_path(host,provider=None):
    check_test_settings_access(host)
    if provider is not None and provider not in ('yandex','supabase'):raise ValueError('Unknown provider')
    path=Path(host.app_dir)/('v4-cloud-account-'+provider+'.dpapi' if provider else 'v4-cloud-account.dpapi')
    if path.is_symlink():raise OSError('Linked credentials refused')
    return path


def save_account(host,config):
    import win32crypt
    path=credential_path(host,config.provider if config.environment=='work' else None)
    encrypted=win32crypt.CryptProtectData(json.dumps(asdict(config)).encode(),'TaskTimer V4 TEST',None,None,None,1)
    fd,tmp=tempfile.mkstemp(prefix='.tt4-account-',dir=path.parent)
    try:
        with os.fdopen(fd,'wb') as out:out.write(encrypted);out.flush();os.fsync(out.fileno())
        os.replace(tmp,path)
    finally:
        if os.path.exists(tmp):os.unlink(tmp)


def load_account(host,provider=None):
    if not host.is_test_mode:
        from .settings_live_access import read_test_settings
        provider=provider or read_test_settings(host).get('tasktimer_cloud_provider','supabase')
    path=credential_path(host,provider)
    if not path.exists() and provider is not None:path=credential_path(host)
    if not path.exists():return None
    if path.stat().st_size>65536:raise ValueError('Invalid credential size')
    import win32crypt
    _,value=win32crypt.CryptUnprotectData(path.read_bytes(),None,None,None,1)
    data=json.loads(value)
    if data.get('environment')=='work':
        if host.is_test_mode:raise ValueError('Рабочая привязка запрещена в TEST')
        from .work_cloud import WorkCloudConfig
        return WorkCloudConfig(**data)
    return TestCloudConfig(**data)


def connect_account(host,config,operation,code='',factory=existing_client):
    """No upload/restore is performed while pairing a device."""
    check_test_settings_access(host)
    if config.environment=='work' and host.is_test_mode:raise ValueError('Рабочее облако запрещено в TEST')
    client=factory(config,host.db_file,host.settings_file)
    result={}
    if operation=='create':result=client.create_pairing('TaskTimer 4 DEV')
    elif operation=='join':result=client.join_pairing(code,'TaskTimer 4 DEV')
    elif operation=='recover':result=client.restore_recovery(code,device_name='TaskTimer 4 DEV')
    elif operation!='connect':raise ValueError('Unknown connection operation')
    if operation!='connect':
        if not isinstance(result,dict) or any(not result.get(k) for k in ('sync_id','device_id','device_token')):
            raise TestCloudError('Сервер не подтвердил привязку устройства')
        config=replace(config,device_token=result['device_token'])
    session=TestCloudSession(host,config,client_factory=factory)
    if config.environment=='work' and operation!='connect':
        # Keep a successfully issued device token even if the next status request would fail.
        session.identity={k:result.get(k) for k in ('device_id','device_type','device_name')}
    else:session.connect(approved=True)
    return session,str(result.get('pairing_code',''))
