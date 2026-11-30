import hashlib
import json
import os
import boto3
import requests
from botocore.exceptions import BotoCoreError, ClientError
from botocore.config import Config


class YandexTaskTimerCloudError(Exception):
    def __init__(self, message, status_code=None, error_code=None, details=None):
        super().__init__(message)
        self.status_code = status_code
        self.error_code = error_code
        self.details = details


class YandexTaskTimerCloudClient:
    API_URL = "https://d5dncuc2avd488r997ro.nm0huug4.apigw.yandexcloud.net"
    BUCKET_NAME = "tasktimer-cloud-backups"
    STORAGE_ENDPOINT = "https://storage.yandexcloud.net"
    REGION = "ru-central1"
    FORMAT_VERSION = 1
    APPLICATION = "TaskTimer"
    APPLICATION_VERSION = "3.0.0"
    DATABASE_SCHEMA = 7

    PORTABLE_SETTINGS_EXCLUDED_KEYS = {
        "supabase_url",
        "supabase_key",
        "webdav_url",
        "webdav_login",
        "webdav_pass",
        "cloud_type_idx",
        "tasktimer_cloud_provider",
        "sync_id",
        "device_id",
        "device_token",
        "device_type",
    }

    def __init__(self, api_url=None, device_token="", db_file="", settings_file=""):
        self.api_url = (api_url or self.API_URL).strip().rstrip("/")
        self.device_token = (device_token or "").strip()
        self.db_file = db_file
        self.settings_file = settings_file

    def _request(self, path, payload=None, authenticated=True):
        data = dict(payload or {})

        if authenticated and self.device_token:
            data["device_token"] = self.device_token

        try:
            response = requests.post(
                f"{self.api_url}{path}",
                headers={"Content-Type": "application/json", "Accept": "application/json"},
                json=data,
                timeout=30,
            )
        except requests.RequestException as error:
            raise YandexTaskTimerCloudError(f"Ошибка сети: {error}") from error

        try:
            result = response.json()
        except ValueError as error:
            raise YandexTaskTimerCloudError(f"Сервер вернул некорректный JSON (HTTP {response.status_code}).") from error

        if not response.ok or result.get("ok") is False:
            message = result.get("error") or f"HTTP {response.status_code}"
            raise YandexTaskTimerCloudError(message,response.status_code,result.get("error"),result)

        return result

    def status(self):
        if not self.device_token:
            raise YandexTaskTimerCloudError("Не указан device token.")
        return self._request("/sync-status")

    def create_pairing(self, device_name="TaskTimer PC"):
        return self._request(
            "/pairing-create",
            {"device_name": device_name or "TaskTimer PC", "device_type": "desktop"},
            authenticated=False,
        )

    def join_pairing(self, pairing_code, device_name="TaskTimer PC"):
        result = self._request(
            "/pairing-join",
            {
                "pairing_code": pairing_code,
                "device_name": device_name or "TaskTimer PC",
                "device_type": "desktop",
            },
            authenticated=False,
        )

        if result.get("device_token"):
            self.device_token = result["device_token"]

        return result

    def create_recovery_code(self, device_name=None):
        if not self.device_token:
            raise YandexTaskTimerCloudError("Не указан device token.")

        payload = {}

        if device_name:
            payload["device_name"] = device_name

        return self._request("/recovery-create", payload)

    def restore_recovery(self, recovery_code, device_type="desktop", device_name="TaskTimer PC"):
        if not recovery_code or not recovery_code.strip():
            raise YandexTaskTimerCloudError("Не указан Recovery Code.")

        result = self._request(
            "/recovery-restore",
            {
                "recovery_code": recovery_code.strip(),
                "device_type": device_type,
                "device_name": device_name or "TaskTimer PC",
            },
            authenticated=False,
        )

        required = ("sync_id", "device_id", "device_token")

        for key in required:
            if not result.get(key):
                raise YandexTaskTimerCloudError(
                    f"recovery-restore не вернул обязательное поле: {key}"
                )

        return result

    @classmethod
    def prepare_portable_settings(cls, source_settings):
        if not isinstance(source_settings, dict):
            raise ValueError("Настройки должны быть словарём.")

        return {key: value for key, value in source_settings.items() if key not in cls.PORTABLE_SETTINGS_EXCLUDED_KEYS}

    def load_portable_settings(self):
        if not os.path.exists(self.settings_file):
            return {}

        with open(self.settings_file, "r", encoding="utf-8") as file:
            return self.prepare_portable_settings(json.load(file))

    @staticmethod
    def _sha256_bytes(data):
        return hashlib.sha256(data).hexdigest()

    @staticmethod
    def _sha256_file(path):
        digest = hashlib.sha256()

        with open(path, "rb") as file:
            while chunk := file.read(1024 * 1024):
                digest.update(chunk)

        return digest.hexdigest()

    def _build_manifest(self, device_id, device_type, backup_id, base_backup_id=None):
        if not os.path.exists(self.db_file):
            raise YandexTaskTimerCloudError(f"Файл БД не найден: {self.db_file}")

        portable_settings = self.load_portable_settings()
        settings_bytes = json.dumps(portable_settings,ensure_ascii=False,indent=2,sort_keys=True).encode("utf-8")

        return {
            "format_version": self.FORMAT_VERSION,
            "application": self.APPLICATION,
            "application_version": self.APPLICATION_VERSION,
            "database_schema": self.DATABASE_SCHEMA,
            "backup_id": backup_id,
            "created_at": __import__("datetime").datetime.now(__import__("datetime").timezone.utc).isoformat(),
            "device_id": device_id,
            "device_type": device_type,
            "database_file": "tasks.db",
            "settings_file": "settings.json",
            "db_sha256": self._sha256_file(self.db_file),
            "settings_sha256": self._sha256_bytes(settings_bytes),
            "base_backup_id": base_backup_id,
        }

    def _create_storage_client(self, result):
        access_key_id = result.get("access_key_id") or result.get("accessKeyId")
        secret = result.get("secret")
        session_token = result.get("session_token") or result.get("sessionToken")

        if not access_key_id or not secret or not session_token:
            raise YandexTaskTimerCloudError("Сервер не вернул временные Object Storage credentials.")

        return boto3.client(
            "s3",
            endpoint_url=self.STORAGE_ENDPOINT,
            region_name=self.REGION,
            aws_access_key_id=access_key_id,
            aws_secret_access_key=secret,
            aws_session_token=session_token,
            config=Config(connect_timeout=10, read_timeout=30, retries={"max_attempts": 2, "mode": "standard"}),
        )

    def _storage_error(self, error, action):
        code = getattr(error, "response", {}).get("Error", {}).get("Code")
        raise YandexTaskTimerCloudError(f"Ошибка {action} Object Storage: {code or error}") from error

    def upload(self, base_backup_id=None):
        status = self.status()

        if not status.get("has_backup"):
            base_backup_id = None
        elif base_backup_id is None:
            base_backup_id = status.get("backup_id")

        start = self._request("/sync-upload-start", {"base_backup_id": base_backup_id})
        backup_id = start["backup_id"]
        upload_id = start["upload_id"]
        prefix = start["object_prefix"]

        manifest = self._build_manifest(
            device_id=status["device_id"],
            device_type=status["device_type"],
            backup_id=backup_id,
            base_backup_id=base_backup_id,
        )

        settings_bytes = json.dumps(
            self.load_portable_settings(),
            ensure_ascii=False,
            indent=2,
            sort_keys=True,
        ).encode("utf-8")

        manifest_bytes = json.dumps(
            manifest,
            ensure_ascii=False,
            indent=2,
            sort_keys=True,
        ).encode("utf-8")

        s3 = self._create_storage_client(start)

        try:
            s3.upload_file(self.db_file,self.BUCKET_NAME,f"{prefix}/tasks.db")
            s3.put_object(Bucket=self.BUCKET_NAME,Key=f"{prefix}/settings.json",Body=settings_bytes,ContentType="application/json")
            s3.put_object(Bucket=self.BUCKET_NAME,Key=f"{prefix}/manifest.json",Body=manifest_bytes,ContentType="application/json")
        except (ClientError,BotoCoreError) as error:
            self._storage_error(error,"загрузки")

        return self._request("/sync-upload-commit", {"upload_id": upload_id, "backup_id": backup_id})

    def download(self, target_db_file=None, target_settings_file=None):
        result = self._request("/sync-download-start")

        target_db_file = target_db_file or self.db_file
        target_settings_file = target_settings_file or self.settings_file

        backup_id = result["backup_id"]
        prefix = result["object_prefix"]
        s3 = self._create_storage_client(result)

        target_db_tmp = f"{target_db_file}.cloudtmp"
        target_settings_tmp = f"{target_settings_file}.cloudtmp"

        try:
            os.makedirs(os.path.dirname(os.path.abspath(target_db_file)),exist_ok=True)
            os.makedirs(os.path.dirname(os.path.abspath(target_settings_file)),exist_ok=True)

            s3.download_file(self.BUCKET_NAME,f"{prefix}/tasks.db",target_db_tmp)
            s3.download_file(self.BUCKET_NAME,f"{prefix}/settings.json",target_settings_tmp)

            manifest_response = s3.get_object(Bucket=self.BUCKET_NAME,Key=f"{prefix}/manifest.json")
            manifest = json.loads(manifest_response["Body"].read().decode("utf-8"))

        except (ClientError,BotoCoreError) as error:
            for path in (target_db_tmp,target_settings_tmp):
                try:
                    os.remove(path)
                except OSError:
                    pass
            self._storage_error(error,"скачивания")
        except (OSError,json.JSONDecodeError) as error:
            for path in (target_db_tmp,target_settings_tmp):
                try:
                    os.remove(path)
                except OSError:
                    pass
            raise YandexTaskTimerCloudError(f"Не удалось обработать резервную копию: {error}") from error

        if manifest.get("format_version") != self.FORMAT_VERSION:
            raise YandexTaskTimerCloudError("Неподдерживаемая версия формата резервной копии.")

        if manifest.get("application") != self.APPLICATION:
            raise YandexTaskTimerCloudError("Резервная копия принадлежит другому приложению.")

        if manifest.get("backup_id") != backup_id:
            raise YandexTaskTimerCloudError("Manifest содержит другой backup_id.")


        if self._sha256_file(target_db_tmp) != manifest.get("db_sha256"):
            raise YandexTaskTimerCloudError("Контрольная сумма tasks.db не совпадает с manifest.")

        if self._sha256_file(target_settings_tmp) != manifest.get("settings_sha256"):
            raise YandexTaskTimerCloudError("Контрольная сумма settings.json не совпадает с manifest.")

        os.replace(target_db_tmp,target_db_file)
        os.replace(target_settings_tmp,target_settings_file)

        return result