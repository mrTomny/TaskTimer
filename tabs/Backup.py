import os
import urllib.request
import urllib.error
import shutil
from datetime import datetime, timedelta
from PyQt6.QtCore import QThread, pyqtSignal

# ==========================================
# БАЗОВЫЙ ИНТЕРФЕЙС ПРОВАЙДЕРОВ
# ==========================================
class CloudProvider:
    def upload(self):
        raise NotImplementedError
        
    def download(self):
        raise NotImplementedError

# ==========================================
# 1. ПРОВАЙДЕР SUPABASE
# ==========================================
class SupabaseProvider(CloudProvider):
    def __init__(self, db_file, settings_file, url, api_key):
        self.db_file = db_file
        self.settings_file = settings_file
        self.url = url.strip().rstrip('/') if url else ""
        self.api_key = api_key
        self.bucket_name = "tasktimer-backups"
        
        # Динамически получаем имена файлов (чтобы работало с --test)
        self.db_name = os.path.basename(self.db_file)
        self.settings_name = os.path.basename(self.settings_file)

    def upload(self):
        if not self.url or not self.api_key:
            raise ValueError("Заполните URL проекта и API ключ Supabase.")
            
        headers = {
            "apikey": self.api_key,
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/octet-stream",
            "x-upsert": "true"
        }
        
        def upload_file(file_path, file_name):
            if not os.path.exists(file_path): return
            endpoint = f"{self.url}/storage/v1/object/{self.bucket_name}/{file_name}"
            with open(file_path, 'rb') as f:
                data = f.read()
            req = urllib.request.Request(endpoint, data=data, headers=headers, method='POST')
            urllib.request.urlopen(req, timeout=15)

        try:
            upload_file(self.db_file, self.db_name)
            if os.path.exists(self.settings_file):
                upload_file(self.settings_file, self.settings_name)
            return self.bucket_name
        except urllib.error.HTTPError as e:
            error_msg = e.read().decode('utf-8')
            raise Exception(f"Ошибка Supabase (HTTP {e.code}): {error_msg}")
        except Exception as e:
            raise Exception(f"Ошибка сети: {e}")

    def download(self):
        if not self.url or not self.api_key:
            raise ValueError("Заполните URL проекта и API ключ Supabase.")
            
        headers = {
            "apikey": self.api_key,
            "Authorization": f"Bearer {self.api_key}"
        }
        
        def download_file(file_path, file_name):
            endpoint = f"{self.url}/storage/v1/object/{self.bucket_name}/{file_name}"
            req = urllib.request.Request(endpoint, headers=headers, method='GET')
            with urllib.request.urlopen(req, timeout=15) as response:
                with open(file_path, 'wb') as f:
                    f.write(response.read())

        try:
            download_file(self.db_file, self.db_name)
            try:
                download_file(self.settings_file, self.settings_name)
            except Exception as e:
                print(f"Файл настроек не найден в облаке: {e}")
        except urllib.error.HTTPError as e:
            raise Exception(f"Бэкап не найден или доступ запрещен (HTTP {e.code}).")
        except Exception as e:
            raise Exception(f"Ошибка сети: {e}")

# ==========================================
# 2. ПРОВАЙДЕР WEBDAV
# ==========================================
class WebDAVProvider(CloudProvider):
    def __init__(self, db_file, settings_file, url, login, password):
        self.db_file = db_file
        self.settings_file = settings_file
        
        # Умная обработка URL: убеждаемся, что работаем в папке TaskTimer
        clean_url = url.strip().rstrip('/') if url else ""
        if clean_url and not clean_url.lower().endswith("tasktimer"):
            clean_url += "/TaskTimer"
        self.url = clean_url
        
        self.login = login
        self.password = password
        
        # Динамические имена
        self.db_name = os.path.basename(self.db_file)
        self.settings_name = os.path.basename(self.settings_file)

    def _get_auth_headers(self):
        import base64
        auth_str = f"{self.login}:{self.password}"
        encoded_auth = base64.b64encode(auth_str.encode('utf-8')).decode('utf-8')
        return {"Authorization": f"Basic {encoded_auth}"}

    def _ensure_folder(self):
        """Создает папку в облаке (команда MKCOL), если её там еще нет."""
        if not self.url: return
        headers = self._get_auth_headers()
        req = urllib.request.Request(self.url, headers=headers, method='MKCOL')
        try:
            urllib.request.urlopen(req, timeout=30)
        except urllib.error.HTTPError as e:
            # Ошибка 405 означает, что папка уже существует. Это норма!
            if e.code != 405:
                print(f"WebDAV MKCOL info: {e.code}")
        except Exception as e:
            print(f"WebDAV folder check: {e}")

    def upload(self):
        if not self.url or not self.login or not self.password:
            raise ValueError("Заполните URL, логин и пароль приложения для WebDAV.")
            
        # 1. Проверяем и создаем папку перед загрузкой!
        self._ensure_folder()
            
        headers = self._get_auth_headers()
        
        def upload_file(file_path, file_name):
            if not os.path.exists(file_path): return
            endpoint = f"{self.url}/{file_name}"
            with open(file_path, 'rb') as f:
                data = f.read()
            req = urllib.request.Request(endpoint, data=data, headers=headers, method='PUT')
            urllib.request.urlopen(req, timeout=60)

        try:
            # 2. Грузим файлы в нашу новую папку
            upload_file(self.db_file, self.db_name)
            if os.path.exists(self.settings_file):
                upload_file(self.settings_file, self.settings_name)
            return "WebDAV"
        except urllib.error.HTTPError as e:
            raise Exception(f"Ошибка WebDAV (HTTP {e.code}). Проверьте правильность пути и пароль.")
        except Exception as e:
            raise Exception(f"Ошибка сети: {e}")

    def download(self):
        if not self.url or not self.login or not self.password:
            raise ValueError("Заполните URL, логин и пароль приложения для WebDAV.")
            
        headers = self._get_auth_headers()
        
        def download_file(file_path, file_name):
            endpoint = f"{self.url}/{file_name}"
            req = urllib.request.Request(endpoint, headers=headers, method='GET')
            with urllib.request.urlopen(req, timeout=60) as response:
                with open(file_path, 'wb') as f:
                    f.write(response.read())

        try:
            download_file(self.db_file, self.db_name)
            try:
                download_file(self.settings_file, self.settings_name)
            except Exception as e:
                print(f"Файл настроек не найден на WebDAV: {e}")
        except urllib.error.HTTPError as e:
            raise Exception(f"Файлы не найдены (HTTP {e.code}). Сначала сделайте 'Выгрузку', чтобы создать базу в облаке.")
        except Exception as e:
            raise Exception(f"Ошибка сети: {e}")

# ==========================================
# ЛОКАЛЬНЫЙ МЕНЕДЖЕР РЕЗЕРВНОГО КОПИРОВАНИЯ
# ==========================================
class LocalBackupManager:
    def __init__(self, app_dir, db_file, settings_file):
        self.app_dir = app_dir
        self.db_file = db_file
        self.settings_file = settings_file
        self.backup_dir = os.path.join(app_dir, "Backups")
        
        if not os.path.exists(self.backup_dir):
            os.makedirs(self.backup_dir)

    def create_shadow_copy(self):
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        
        # Получаем чистое имя файла без расширения (tasks или test_tasks)
        db_base = os.path.splitext(os.path.basename(self.db_file))[0]
        set_base = os.path.splitext(os.path.basename(self.settings_file))[0]
        
        try:
            if os.path.exists(self.db_file):
                shutil.copy2(self.db_file, os.path.join(self.backup_dir, f"{db_base}_{timestamp}.db"))
            if os.path.exists(self.settings_file):
                shutil.copy2(self.settings_file, os.path.join(self.backup_dir, f"{set_base}_{timestamp}.json"))
            
            self._rotate_backups()
            return True
        except Exception as e:
            print(f"Ошибка создания локального бэкапа: {e}")
            return False

    def _rotate_backups(self, max_days=14):
        cutoff_date = datetime.now() - timedelta(days=max_days)
        for filename in os.listdir(self.backup_dir):
            file_path = os.path.join(self.backup_dir, filename)
            if os.path.isfile(file_path):
                file_time = datetime.fromtimestamp(os.path.getmtime(file_path))
                if file_time < cutoff_date:
                    try:
                        os.remove(file_path)
                    except:
                        pass
                        
class CloudBackupWorker(QThread):
    success_signal = pyqtSignal()
    error_signal = pyqtSignal(str)

    def __init__(self, provider):
        super().__init__()
        self.provider = provider # Сюда передаем твой WebDAVProvider или SupabaseProvider

    def run(self):
        try:
            self.provider.upload() # Этот тяжелый процесс теперь идет в фоне
            self.success_signal.emit()
        except Exception as e:
            self.error_signal.emit(str(e))

class CloudSyncWorker(QThread):
    success_signal = pyqtSignal()
    error_signal = pyqtSignal(str)
    finished_signal = pyqtSignal()

    def __init__(self, cloud_service, task_repo, db_file, settings_file, temp_db_file, temp_settings):
        super().__init__()
        self.cloud_service = cloud_service
        self.task_repo = task_repo
        self.db_file = db_file
        self.settings_file = settings_file
        self.temp_db_file = temp_db_file
        self.temp_settings = temp_settings

    def run(self):
        try:
            # 1. Скачиваем актуальные файлы из облака во временные
            self.cloud_service.db_file = self.temp_db_file
            self.cloud_service.settings_file = self.temp_settings
            self.cloud_service.download()

            # 2. ПОЛНАЯ ЗАМЕНА (Зеркалирование): просто подменяем локальные файлы облачными
            if os.path.exists(self.temp_db_file):
                # Закрываем текущее соединение репозитория перед заменой файла
                if hasattr(self.task_repo, 'db') and hasattr(self.task_repo.db, 'close'):
                    try:
                        self.task_repo.db.close()
                    except:
                        pass
                
                # Переносим скачанный файл на место боевой базы
                shutil.copy2(self.temp_db_file, self.db_file)

            if os.path.exists(self.temp_settings):
                shutil.copy2(self.temp_settings, self.settings_file)

            # Возвращаем оригинальный путь в сервис
            self.cloud_service.db_file = self.db_file
            self.cloud_service.settings_file = self.settings_file

            self.success_signal.emit()
        except Exception as e: 
            self.error_signal.emit(str(e))
        finally:
            # Уборка временных файлов
            for f in [self.temp_db_file, self.temp_settings]:
                if os.path.exists(f):
                    try: os.remove(f)
                    except: pass
            
            self.finished_signal.emit()