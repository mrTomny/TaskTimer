#tasktimer_cloud.py

import hashlib
import json
import os
import requests
import urllib.error
import urllib.parse
import urllib.request
import uuid
from datetime import datetime, timezone


class TaskTimerCloudError(Exception):
    def __init__(self, message, status_code=None, error_code=None, details=None):
        super().__init__(message)
        self.status_code = status_code
        self.error_code = error_code
        self.details = details


class TaskTimerCloudClient:
    BUCKET_NAME = "tasktimer-backups"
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
        "sync_id",
        "device_id",
        "device_token",
        "device_type",
    }

    def __init__(self, supabase_url, device_token, db_file, settings_file):
        self.supabase_url = (supabase_url or "").strip().rstrip("/")
        self.device_token = (device_token or "").strip()
        self.db_file = db_file
        self.settings_file = settings_file

    def _function_url(self, function_name):
        return f"{self.supabase_url}/functions/v1/{function_name}"

    def _request(self, function_name, payload=None):
        if not self.supabase_url:
            raise TaskTimerCloudError("Не указан URL Supabase.")

        headers = {
            "Content-Type": "application/json",
            "Accept": "application/json",
        }

        if self.device_token:
            headers["Authorization"] = f"Bearer {self.device_token}"

        try:
            response = requests.post(
                self._function_url(function_name),
                headers=headers,
                json=payload or {},
                timeout=30,
            )
        except requests.RequestException as error:
            raise TaskTimerCloudError(f"Ошибка сети: {error}") from error

        try:
            result = response.json()
        except ValueError as error:
            raise TaskTimerCloudError(
                f"Сервер вернул некорректный JSON (HTTP {response.status_code})."
            ) from error

        if not response.ok:
            message = result.get("message") or result.get("error") or f"HTTP {response.status_code}"

            raise TaskTimerCloudError(
                message,
                status_code=response.status_code,
                error_code=result.get("error"),
                details=result,
            )

        return result

    def status(self):
        if not self.device_token:
            raise TaskTimerCloudError("Не указан device token.")

        return self._request("sync-status")

    def create_pairing(self, device_name):
        original_token = self.device_token
        self.device_token = ""

        try:
            return self._request(
                "pairing-create",
                {
                    "device_type": "desktop",
                    "device_name": device_name or "TaskTimer PC",
                },
            )
        finally:
            self.device_token = original_token

    def join_pairing(self, pairing_code, device_name):
        original_token = self.device_token
        self.device_token = ""

        try:
            result = self._request(
                "pairing-join",
                {
                    "pairing_code": pairing_code,
                    "device_type": "desktop",
                    "device_name": device_name or "TaskTimer PC",
                },
            )

            if result.get("device_token"):
                self.device_token = result["device_token"]

            return result
        finally:
            if not self.device_token:
                self.device_token = original_token

    @classmethod
    def prepare_portable_settings(cls, source_settings):
        if not isinstance(source_settings, dict):
            raise ValueError("Настройки должны быть словарём.")

        return {
            key: value
            for key, value in source_settings.items()
            if key not in cls.PORTABLE_SETTINGS_EXCLUDED_KEYS
        }

    def load_portable_settings(self):
        if not os.path.exists(self.settings_file):
            return {}

        with open(self.settings_file, "r", encoding="utf-8") as file:
            settings = json.load(file)

        return self.prepare_portable_settings(settings)

    @staticmethod
    def _sha256_bytes(data):
        return hashlib.sha256(data).hexdigest()

    @staticmethod
    def _sha256_file(path):
        digest = hashlib.sha256()

        with open(path, "rb") as file:
            while True:
                chunk = file.read(1024 * 1024)

                if not chunk:
                    break

                digest.update(chunk)

        return digest.hexdigest()

    def build_manifest(self, device_id, device_type, base_backup_id=None):
        if not os.path.exists(self.db_file):
            raise TaskTimerCloudError(f"Файл БД не найден: {self.db_file}")

        database_sha256 = self._sha256_file(self.db_file)

        portable_settings = self.load_portable_settings()
        settings_bytes = json.dumps(
            portable_settings,
            ensure_ascii=False,
            indent=2,
            sort_keys=True,
        ).encode("utf-8")

        settings_sha256 = self._sha256_bytes(settings_bytes)

        return {
            "format_version": self.FORMAT_VERSION,
            "application": self.APPLICATION,
            "application_version": self.APPLICATION_VERSION,
            "database_schema": self.DATABASE_SCHEMA,
            "backup_id": str(uuid.uuid4()),
            "created_at": datetime.now(timezone.utc).isoformat(),
            "device_id": device_id,
            "device_type": device_type,
            "database_file": "tasks.db",
            "settings_file": "settings.json",
            "database_sha256": database_sha256,
            "settings_sha256": settings_sha256,
            "base_backup_id": base_backup_id,
        }

    def _upload_signed_file(self, path, token, data, content_type):
        encoded_path = urllib.parse.quote(path, safe="/")
        encoded_token = urllib.parse.quote(token, safe="")

        url = (
            f"{self.supabase_url}/storage/v1/object/upload/sign/"
            f"{self.BUCKET_NAME}/{encoded_path}?token={encoded_token}"
        )

        request = urllib.request.Request(
            url,
            data=data,
            headers={
                "Content-Type": content_type,
                "x-upsert": "true",
            },
            method="PUT",
        )

        try:
            with urllib.request.urlopen(request, timeout=60) as response:
                response.read()

        except urllib.error.HTTPError as error:
            error_body = error.read().decode("utf-8", errors="replace")

            raise TaskTimerCloudError(
                f"Ошибка загрузки файла (HTTP {error.code}): {error_body}",
                status_code=error.code,
            ) from error

        except urllib.error.URLError as error:
            raise TaskTimerCloudError(f"Ошибка сети при загрузке: {error.reason}") from error

    def upload(self, base_backup_id=None):
        status = self.status()

        if not status.get("has_backup"):
            base_backup_id = None
        elif base_backup_id is None:
            base_backup_id = status.get("backup_id")

        manifest = self.build_manifest(
            device_id=status["device_id"],
            device_type=status["device_type"],
            base_backup_id=base_backup_id,
        )

        portable_settings = self.load_portable_settings()

        settings_bytes = json.dumps(
            portable_settings,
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

        start_result = self._request(
            "sync-upload-start",
            {
                "base_backup_id": base_backup_id,
            },
        )

        upload_id = start_result["upload_id"]
        files = start_result["files"]

        with open(self.db_file, "rb") as file:
            database_bytes = file.read()

        self._upload_signed_file(
            files["tasks_db"]["path"],
            files["tasks_db"]["token"],
            database_bytes,
            "application/octet-stream",
        )

        self._upload_signed_file(
            files["settings"]["path"],
            files["settings"]["token"],
            settings_bytes,
            "application/json",
        )

        self._upload_signed_file(
            files["manifest"]["path"],
            files["manifest"]["token"],
            manifest_bytes,
            "application/json",
        )

        commit_result = self._request(
            "sync-upload-commit",
            {
                "upload_id": upload_id,
            },
        )

        return commit_result
        
    def create_recovery_code(self, device_name=None):
        if not self.device_token:
            raise TaskTimerCloudError("Не указан device token.")

        payload = {}

        if device_name:
            payload["device_name"] = device_name

        return self._request("recovery-create", payload)

    def restore_recovery(self, recovery_code, device_type="desktop", device_name="TaskTimer PC"):
        if not recovery_code or not recovery_code.strip():
            raise TaskTimerCloudError("Не указан Recovery Code.")

        result = self._request(
            "recovery-restore",
            {
                "recovery_code": recovery_code.strip(),
                "device_type": device_type,
                "device_name": device_name or "TaskTimer PC",
            },
        )

        required = (
            "sync_id",
            "device_id",
            "device_token",
        )

        for key in required:
            if not result.get(key):
                raise TaskTimerCloudError(
                    f"recovery-restore не вернул обязательное поле: {key}"
                )

        return result

    def download(self, target_db_file=None, target_settings_file=None):
        result = self._request("sync-download")

        if not result.get("has_backup"):
            raise TaskTimerCloudError("В облаке пока нет резервной копии.")

        target_db_file = target_db_file or self.db_file
        target_settings_file = target_settings_file or self.settings_file

        files = result["files"]

        database_url = files["tasks_db"]["url"]
        settings_url = files["settings_json"]["url"]

        self._download_file(database_url, target_db_file)
        self._download_file(settings_url, target_settings_file)

        return result

    @staticmethod
    def _download_file(url, target_path):
        target_dir = os.path.dirname(os.path.abspath(target_path))

        if target_dir:
            os.makedirs(target_dir, exist_ok=True)

        request = urllib.request.Request(
            url,
            headers={
                "Accept": "application/octet-stream",
            },
            method="GET",
        )

        try:
            with urllib.request.urlopen(request, timeout=60) as response:
                data = response.read()

        except urllib.error.HTTPError as error:
            raise TaskTimerCloudError(
                f"Ошибка скачивания файла (HTTP {error.code}).",
                status_code=error.code,
            ) from error

        except urllib.error.URLError as error:
            raise TaskTimerCloudError(
                f"Ошибка сети при скачивании: {error.reason}"
            ) from error

        temporary_path = f"{target_path}.cloudtmp"

        with open(temporary_path, "wb") as file:
            file.write(data)

        os.replace(temporary_path, target_path)