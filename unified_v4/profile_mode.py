"""One immutable launch profile, shared by GUI and background workers."""
from contextlib import contextmanager
from dataclasses import dataclass
from pathlib import Path
import os,sys


@dataclass(frozen=True)
class Profile:
    appdata: Path
    test: bool
    @property
    def directory(self):return self.appdata/('TaskTimer_TestSandbox' if self.test else 'TaskTimer')
    @property
    def database(self):return 'tasks_test.db' if self.test else 'tasks.db'
    @property
    def settings(self):return 'settings_test.json' if self.test else 'settings.json'
    @property
    def kind(self):return 'TEST' if self.test else 'WORK'
    def verify(self):
        if not os.getenv('APPDATA') or Path(os.environ['APPDATA']).resolve()!=self.appdata or ('--test' in sys.argv)!=self.test:
            raise RuntimeError('Профиль запуска изменился; доступ к данным остановлен.')
        p=self.directory
        for node in (p,self.appdata):
            if node.is_symlink() or (hasattr(node,'is_junction') and node.is_junction()):raise RuntimeError('Профиль перенаправлен ссылкой.')
        if p.exists() and not p.is_dir():raise RuntimeError('Профиль не является папкой.')
        for name in (self.database,self.settings,'tasks_test.json' if self.test else 'tasks.json'):
            target=p/name
            if target.is_symlink() or target.resolve().parent!=p.resolve():raise RuntimeError('Файл профиля перенаправлен.')
        return p


_session=None


def session_active():return _session is not None
def working():return _session is not None and not _session.test
def selected():
    if _session is not None:_session.verify();return _session
    if not os.getenv('APPDATA'):raise RuntimeError('APPDATA не задана.')
    return Profile(Path(os.environ['APPDATA']).resolve(),'--test' in sys.argv)
def kind():return 'WORK' if working() else 'TEST'
def live_name(name):
    return {'tasks_test.db':'tasks.db','settings_test.json':'settings.json'}.get(name,name) if working() else name
def check_directory(path):
    spec=selected();expected=spec.verify()
    raw=Path(path)
    if raw.is_symlink() or raw.resolve()!=expected.resolve():raise RuntimeError('Профиль не соответствует режиму запуска.')
    return expected.resolve()
def check_host(host,settings=False,repo=None):
    spec=selected();profile=check_directory(getattr(host,'app_dir',''))
    if getattr(host,'is_test_mode',None)!=spec.test:raise RuntimeError('Режим окна не соответствует профилю.')
    if Path(getattr(host,'db_file','')).resolve()!=profile/spec.database:raise RuntimeError('Неверная база профиля.')
    if settings:
        path=profile/spec.settings
        if Path(getattr(host,'settings_file','')).resolve()!=path or Path(getattr(getattr(host,'settings_service',None),'settings_file','')).resolve()!=path:raise RuntimeError('Неверный файл настроек профиля.')
    if repo is not None:
        if repo is not getattr(host,'task_repo',None) or Path(getattr(getattr(repo,'db',None),'db_file','')).resolve()!=profile/spec.database:raise RuntimeError('Чужой репозиторий профиля.')
    return profile


@contextmanager
def launch_session():
    global _session
    if _session is not None:raise RuntimeError('Профиль уже выбран.')
    spec=selected();spec.verify();_session=spec
    try:yield spec
    finally:_session=None


def ui_text(text):
    if not working():return text
    # Apply only to application-owned captions, never to task/note contents.
    for old,new in [('TEST-профиле','рабочем профиле'),('TEST-настроек','рабочих настроек'),('TEST-базы','рабочей базы'),('TEST MODE','РАБОЧИЙ РЕЖИМ'),('TEST-профиль','рабочий профиль'),('TEST-профиля','рабочего профиля'),('TEST-настройки','настройки'),('тестового профиля','рабочего профиля'),('тестовый профиль','рабочий профиль'),('тестовом профиле','рабочем профиле'),('изолированного профиля','рабочего профиля'),('изолированный профиль','рабочий профиль'),('ТЕСТОВЫЙ ПРОФИЛЬ','РАБОЧИЙ ПРОФИЛЬ'),('тестовой базы','рабочей базы'),('тестовой базе','рабочей базе'),('тестовая база','рабочая база'),('тестовый TaskTimer','TaskTimer'),('тестовом TaskTimer','TaskTimer'),('TaskTimer TEST','TaskTimer'),('TaskTimer_TestSandbox','TaskTimer'),('обработчики TEST','обработчики TaskTimer'),('обработчики TEST','обработчики TaskTimer'),('тестовые задачи','рабочие задачи'),('тестовой задачей','задачей'),('TEST-задачи','Задачи'),('помощник TEST','помощник'),(' · TEST',' · WORK')]:text=text.replace(old,new)
    return text
