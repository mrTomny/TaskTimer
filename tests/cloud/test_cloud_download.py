import os
if __name__ == '__main__':
    import sys
    from pathlib import Path
    sys.path.insert(0,str(Path(__file__).resolve().parents[2]))
    from tests.cloud.live_guard import configure_live_test
    _isolated_cloud_run = configure_live_test()

import hashlib
import json
import os
import tempfile
from pathlib import Path

import requests


SUPABASE_URL = os.environ.get("TASKTIMER_TEST_CLOUD_URL", "")
FUNCTION_URL = f"{SUPABASE_URL}/functions/v1/sync-download"

# Возьми это значение из уже работающего test_cloud_upload.py.
# В чат сам токен не отправляй.
DEVICE_TOKEN = os.environ.get("TASKTIMER_TEST_DEVICE_TOKEN", "")

DOWNLOAD_TIMEOUT = 30


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()

    with path.open("rb") as file:
        while True:
            chunk = file.read(1024 * 1024)
            if not chunk:
                break
            digest.update(chunk)

    return digest.hexdigest()


def download_file(url: str, path: Path):
    response = requests.get(url, timeout=DOWNLOAD_TIMEOUT)
    print(f"{path.name}: HTTP {response.status_code}")

    if response.status_code != 200:
        print(response.text[:1000])
        raise RuntimeError(f"Не удалось скачать {path.name}")

    path.write_bytes(response.content)


def main():
    headers = {
        "Authorization": f"Bearer {DEVICE_TOKEN}",
        "Content-Type": "application/json",
    }

    print("=== SYNC DOWNLOAD TEST ===")
    print(f"Function: {FUNCTION_URL}")

    response = requests.post(
        FUNCTION_URL,
        headers=headers,
        json={},
        timeout=DOWNLOAD_TIMEOUT,
    )

    print(f"Function HTTP: {response.status_code}")

    try:
        result = response.json()
    except Exception:
        print(response.text)
        raise RuntimeError("Ответ функции не является JSON")

    print(json.dumps(result, indent=2, ensure_ascii=False))

    if response.status_code != 200:
        raise RuntimeError("sync-download вернул ошибку")

    if not result.get("has_backup"):
        raise RuntimeError("Облако сообщает, что backup отсутствует")

    backup_id = result.get("backup_id")
    files = result.get("files")

    if not backup_id:
        raise RuntimeError("В ответе отсутствует backup_id")

    if not isinstance(files, dict):
        raise RuntimeError("В ответе отсутствует files")

    required = ("tasks_db", "settings_json", "manifest_json")

    for key in required:
        if key not in files:
            raise RuntimeError(f"В ответе отсутствует файл: {key}")

        if not files[key].get("url"):
            raise RuntimeError(f"Для {key} отсутствует signed URL")

    print()
    print(f"BACKUP ID: {backup_id}")

    with tempfile.TemporaryDirectory(prefix="tasktimer_download_test_") as temp_dir:
        temp = Path(temp_dir)

        db_path = temp / "tasks.db"
        settings_path = temp / "settings.json"
        manifest_path = temp / "manifest.json"

        download_file(files["tasks_db"]["url"], db_path)
        download_file(files["settings_json"]["url"], settings_path)
        download_file(files["manifest_json"]["url"], manifest_path)

        print()

        db_header = db_path.read_bytes()[:16]

        if db_header != b"SQLite format 3\x00":
            raise RuntimeError("tasks.db не является корректной SQLite БД")

        try:
            settings = json.loads(settings_path.read_text(encoding="utf-8"))
        except Exception as exc:
            raise RuntimeError(f"settings.json не является корректным JSON: {exc}")

        try:
            manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        except Exception as exc:
            raise RuntimeError(f"manifest.json не является корректным JSON: {exc}")

        print("SQLite: OK")
        print("settings.json: OK")
        print("manifest.json: OK")

        if manifest.get("backup_id") != backup_id:
            raise RuntimeError("backup_id в manifest.json не совпадает с ответом функции")

        db_sha256 = sha256_file(db_path)
        settings_sha256 = sha256_file(settings_path)

        if manifest.get("database_sha256") != db_sha256:
            raise RuntimeError("SHA-256 tasks.db не совпадает с manifest.json")

        if manifest.get("settings_sha256") != settings_sha256:
            raise RuntimeError("SHA-256 settings.json не совпадает с manifest.json")

        print("database_sha256: OK")
        print("settings_sha256: OK")

        print()
        print("DOWNLOAD TEST: OK")
        print(f"Backup ID: {backup_id}")


if __name__ == "__main__":
    main()