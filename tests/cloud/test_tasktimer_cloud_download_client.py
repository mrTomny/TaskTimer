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

from tabs.tasktimer_cloud import TaskTimerCloudClient


SUPABASE_URL = os.environ.get("TASKTIMER_TEST_CLOUD_URL", "")

# Тот же device token, который используется в остальных тестах.
# Сам token сюда можешь вставить локально, но в чат его не отправляй.
DEVICE_TOKEN = os.environ.get("TASKTIMER_TEST_DEVICE_TOKEN", "")

DB_FILE = os.path.join(os.environ.get("TASKTIMER_TEST_PROFILE", ""), "tasks_test.db")
SETTINGS_FILE = os.path.join(os.environ.get("TASKTIMER_TEST_PROFILE", ""), "settings_test.json")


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
    print("=== TASKTIMER CLOUD CLIENT DOWNLOAD TEST ===")

    client = TaskTimerCloudClient(
        supabase_url=SUPABASE_URL,
        device_token=DEVICE_TOKEN,
        db_file=DB_FILE,
        settings_file=SETTINGS_FILE,
    )

    print()
    print("--- current status ---")

    status = client.status()

    print(json.dumps(status, indent=2, ensure_ascii=False))

    if not status.get("has_backup"):
        raise RuntimeError("В облаке отсутствует backup")

    backup_id = status["backup_id"]
    manifest = status["manifest"]

    expected_db_sha256 = manifest["database_sha256"]
    expected_settings_sha256 = manifest["settings_sha256"]

    print()
    print(f"CURRENT BACKUP ID: {backup_id}")

    with tempfile.TemporaryDirectory(prefix="tasktimer_cloud_download_") as temp_dir:
        temp = Path(temp_dir)

        downloaded_db = temp / "tasks.db"
        downloaded_settings = temp / "settings.json"

        print()
        print("--- download ---")

        result = client.download(
            target_db_file=str(downloaded_db),
            target_settings_file=str(downloaded_settings),
        )

        print(f"Downloaded backup ID: {result['backup_id']}")
        print(f"Temporary directory: {temp}")

        if not downloaded_db.exists():
            raise RuntimeError("tasks.db не был скачан")

        if not downloaded_settings.exists():
            raise RuntimeError("settings.json не был скачан")

        print()
        print("--- validation ---")

        db_header = downloaded_db.read_bytes()[:16]

        if db_header != b"SQLite format 3\x00":
            raise RuntimeError("Скачанный tasks.db не является SQLite")

        print("SQLite: OK")

        try:
            settings = json.loads(
                downloaded_settings.read_text(encoding="utf-8")
            )
        except Exception as exc:
            raise RuntimeError(
                f"Скачанный settings.json некорректен: {exc}"
            )

        if not isinstance(settings, dict):
            raise RuntimeError("settings.json должен содержать JSON object")

        print("settings.json: OK")

        actual_db_sha256 = sha256_file(downloaded_db)
        actual_settings_sha256 = sha256_file(downloaded_settings)

        print(f"Expected DB SHA-256:       {expected_db_sha256}")
        print(f"Downloaded DB SHA-256:     {actual_db_sha256}")

        print(f"Expected settings SHA-256: {expected_settings_sha256}")
        print(f"Downloaded settings SHA-256:{actual_settings_sha256}")

        if actual_db_sha256 != expected_db_sha256:
            raise RuntimeError(
                "SHA-256 скачанной tasks.db не совпадает с manifest"
            )

        if actual_settings_sha256 != expected_settings_sha256:
            raise RuntimeError(
                "SHA-256 скачанного settings.json не совпадает с manifest"
            )

        print()
        print("database_sha256: OK")
        print("settings_sha256: OK")

    print()
    print("DOWNLOAD CLIENT TEST: OK")
    print(f"Backup ID: {backup_id}")


if __name__ == "__main__":
    main()