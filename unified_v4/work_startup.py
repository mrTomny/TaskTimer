"""Working-profile startup safety, before importing writable legacy services."""
import ctypes,json,os,subprocess,sys,uuid,shutil,sqlite3
from pathlib import Path
from contextlib import closing
from types import SimpleNamespace as NS
from .profile_mode import selected,working


def check_other_working_instance():
    if not working() or sys.platform!='win32':return
    # A test APPDATA override has no data in common with the native user's app.
    buffer=ctypes.create_unicode_buffer(32768)
    if ctypes.windll.shell32.SHGetFolderPathW(None,26,None,0,buffer)!=0:raise RuntimeError('Не удалось проверить рабочий профиль Windows.')
    if Path(buffer.value).resolve()!=selected().appdata:return
    script="$ErrorActionPreference='Stop'; [Console]::OutputEncoding=[System.Text.UTF8Encoding]::new($false); Get-CimInstance Win32_Process | Where-Object { $_.Name -like 'TaskTimer*.exe' -or $_.Name -in @('python.exe','pythonw.exe') } | Select-Object ProcessId,Name,CommandLine | ConvertTo-Json -Compress"
    result=subprocess.run(['powershell.exe','-NoProfile','-NonInteractive','-Command',script],capture_output=True,text=True,encoding='utf-8',timeout=15,creationflags=subprocess.CREATE_NO_WINDOW)
    if result.returncode:raise RuntimeError('Не удалось проверить другие экземпляры TaskTimer. Запуск остановлен.')
    rows=json.loads(result.stdout.strip() or '[]');rows=rows if isinstance(rows,list) else [rows]
    for item in rows:
        if item['ProcessId']==os.getpid():continue
        name=str(item.get('Name','')).lower();command=str(item.get('CommandLine') or '')
        if '--test' in command:continue
        if name.startswith('tasktimer') or ('tasktimer.py' in command.lower() and 'run_tasktimer_v4.py' not in command.lower()):
            raise RuntimeError('Уже запущен TaskTimer с рабочими данными. Закрой эталон перед запуском 4-DEV: они используют одну базу.')


def ensure_first_work_backup():
    if not working():return
    spec=selected();profile=spec.verify()
    marker=profile/'v4-first-work-backup.json'
    if marker.is_symlink():raise RuntimeError('Ссылка вместо отметки страховочной копии.')
    if marker.exists():
        value=json.loads(marker.read_text('utf-8'))
        if not isinstance(value,dict) or value.get('format')!=1:raise RuntimeError('Некорректная отметка страховочной копии.')
        return
    if not profile.exists() or not any((profile/n).exists() for n in (spec.database,spec.settings,'tasks.json')):return
    if (profile/spec.database).is_file() and (profile/spec.settings).is_file():
        from .full_backup import create
        host=NS(is_test_mode=False,app_dir=str(profile),db_file=str(profile/spec.database),settings_file=str(profile/spec.settings),settings_service=NS(settings_file=str(profile/spec.settings)))
        name=create(host);backup='FullBackups/'+name
    else:
        # A partially populated legacy profile must also retain its preimages.
        target=profile/'Backups'/('V4-before-first-work-'+uuid.uuid4().hex)
        if target.parent.is_symlink():raise RuntimeError('Каталог резервирования перенаправлен.')
        target.mkdir(parents=True)
        for name in (spec.database,spec.settings,'tasks.json'):
            source=profile/name
            if not source.is_file():continue
            if name==spec.database:
                with closing(sqlite3.connect(source.resolve().as_uri()+'?mode=ro',uri=True)) as old,closing(sqlite3.connect(target/name)) as new:old.backup(new)
            else:shutil.copy2(source,target/name)
        backup=target.relative_to(profile).as_posix()
    from .backup_live_access import _write_json
    _write_json(marker,{'format':1,'backup':backup})
