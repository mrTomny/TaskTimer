import os
if __name__ == '__main__':
    import sys
    from pathlib import Path
    sys.path.insert(0,str(Path(__file__).resolve().parents[2]))
    from tests.cloud.live_guard import configure_live_test
    _isolated_cloud_run = configure_live_test()

import hashlib
import json
import tempfile
from pathlib import Path

import requests

from tabs.tasktimer_cloud import TaskTimerCloudClient
from tests.cloud.test_tasktimer_cloud_client import SUPABASE_URL


FUNCTION_URL = f"{SUPABASE_URL}/functions/v1/recovery-restore"


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()

    with path.open("rb") as file:
        while True:
            chunk = file.read(1024 * 1024)

            if not chunk:
                break

            digest.update(chunk)

    return digest.hexdigest()


def main():
    print("=== RECOVERY RESTORE TEST ===")
    print()
    print("Введите НОВЫЙ Recovery Code, полученный через recovery-create.")
    print()

    recovery_code = input("Recovery Code: ").strip()

    if not recovery_code:
        raise RuntimeError("Recovery Code не введён")

    print()
    print("--- recovery-restore ---")

    response = requests.post(
        FUNCTION_URL,
        headers={
            "Content-Type": "application/json",
            "Accept": "application/json",
        },
        json={
            "recovery_code": recovery_code,
            "device_type": "desktop",
            "device_name": "Recovery Test PC",
        },
        timeout=30,
    )

    print(f"HTTP: {response.status_code}")

    try:
        result = response.json()
    except ValueError:
        print(response.text)
        raise RuntimeError("Ответ функции не является JSON")

    if response.status_code != 200:
        print(result)
        raise RuntimeError(
            f"recovery-restore вернул HTTP {response.status_code}"
        )

    if result.get("success") is not True:
        raise RuntimeError(
            f"success != true: {result}"
        )

    sync_id = result.get("sync_id")
    device_id = result.get("device_id")
    device_token = result.get("device_token")

    for name, value in (
        ("sync_id", sync_id),
        ("device_id", device_id),
        ("device_token", device_token),
    ):
        if not value:
            raise RuntimeError(
                f"В ответе отсутствует {name}"
            )

    print(f"sync_id: {sync_id}")
    print(f"device_id: {device_id}")
    print(f"device_type: {result.get('device_type')}")
    print(f"device_name: {result.get('device_name')}")
    print("device_token: received")

    print()
    print("--- sync-status новым device_token ---")

    status_response = requests.post(
        f"{SUPABASE_URL}/functions/v1/sync-status",
        headers={
            "Authorization": f"Bearer {device_token}",
            "Content-Type": "application/json",
            "Accept": "application/json",
        },
        json={},
        timeout=30,
    )

    print(f"sync-status HTTP: {status_response.status_code}")

    try:
        status = status_response.json()
    except ValueError:
        print(status_response.text)
        raise RuntimeError(
            "sync-status вернул не JSON"
        )

    if status_response.status_code != 200:
        print(status)
        raise RuntimeError(
            "Новый device_token не прошёл sync-status"
        )

    if status.get("sync_id") != sync_id:
        raise RuntimeError(
            "sync_id не совпадает"
        )

    if status.get("device_id") != device_id:
        raise RuntimeError(
            "device_id не совпадает"
        )

    if not status.get("has_backup"):
        raise RuntimeError(
            "После восстановления cloud backup недоступен"
        )

    print("new device token: OK")
    print("sync-status authorization: OK")
    print("cloud backup accessible: OK")

    backup_id = status["backup_id"]
    manifest = status["manifest"]

    print(f"backup_id: {backup_id}")

    print()
    print("--- sync-download ---")

    client = TaskTimerCloudClient(
        supabase_url=SUPABASE_URL,
        device_token=device_token,
        db_file="",
        settings_file="",
    )

    with tempfile.TemporaryDirectory(
        prefix="tasktimer_recovery_download_"
    ) as temp_dir:

        temp = Path(temp_dir)

        downloaded_db = temp / "tasks.db"
        downloaded_settings = temp / "settings.json"

        download_result = client.download(
            target_db_file=str(downloaded_db),
            target_settings_file=str(downloaded_settings),
        )

        if download_result.get("backup_id") != backup_id:
            raise RuntimeError(
                "backup_id download не совпадает с sync-status"
            )

        if not downloaded_db.exists():
            raise RuntimeError(
                "tasks.db не был скачан"
            )

        if not downloaded_settings.exists():
            raise RuntimeError(
                "settings.json не был скачан"
            )

        db_header = downloaded_db.read_bytes()[:16]

        if db_header != b"SQLite format 3\x00":
            raise RuntimeError(
                "Скачанный tasks.db не является SQLite"
            )

        print("SQLite: OK")

        try:
            settings = json.loads(
                downloaded_settings.read_text(
                    encoding="utf-8"
                )
            )
        except Exception as exc:
            raise RuntimeError(
                f"settings.json некорректен: {exc}"
            )

        if not isinstance(settings, dict):
            raise RuntimeError(
                "settings.json должен содержать object"
            )

        print("settings.json: OK")

        expected_db_sha256 = manifest["database_sha256"]
        expected_settings_sha256 = manifest["settings_sha256"]

        actual_db_sha256 = sha256_file(downloaded_db)
        actual_settings_sha256 = sha256_file(
            downloaded_settings
        )

        if actual_db_sha256 != expected_db_sha256:
            raise RuntimeError(
                "SHA-256 tasks.db не совпадает с manifest"
            )

        if actual_settings_sha256 != expected_settings_sha256:
            raise RuntimeError(
                "SHA-256 settings.json не совпадает с manifest"
            )

        print("database_sha256: OK")
        print("settings_sha256: OK")

    print()
    print("--- повторное использование Recovery Code ---")

    reuse_response = requests.post(
        FUNCTION_URL,
        headers={
            "Content-Type": "application/json",
            "Accept": "application/json",
        },
        json={
            "recovery_code": recovery_code,
            "device_type": "desktop",
            "device_name": "Recovery Reuse Test PC",
        },
        timeout=30,
    )

    print(f"reuse HTTP: {reuse_response.status_code}")

    try:
        reuse_result = reuse_response.json()
    except ValueError:
        print(reuse_response.text)
        raise RuntimeError(
            "Ответ повторного запроса не является JSON"
        )

    if reuse_response.status_code != 401:
        print(reuse_result)
        raise RuntimeError(
            "Recovery Code можно использовать повторно"
        )

    if reuse_result.get("error") != "invalid_or_used_recovery_code":
        print(reuse_result)
        raise RuntimeError(
            "Сервер вернул неожиданную ошибку для повторного использования"
        )

    print("one-time recovery: OK")

    print()
    print("RECOVERY RESTORE TEST: OK")
    print(f"Recovered sync_id: {sync_id}")
    print(f"Recovered device_id: {device_id}")
    print(f"Recovered backup_id: {backup_id}")


if __name__ == "__main__":
    main()