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
import sys
import urllib.error
import urllib.parse
import urllib.request
import uuid
from datetime import datetime, timezone


SUPABASE_URL = os.environ.get("TASKTIMER_TEST_CLOUD_URL", "")
DEVICE_TOKEN = os.environ.get("TASKTIMER_TEST_DEVICE_TOKEN", "")

DB_FILE = os.path.join(os.environ.get("TASKTIMER_TEST_PROFILE", ""), "tasks_test.db")
SETTINGS_FILE = os.path.join(os.environ.get("TASKTIMER_TEST_PROFILE", ""), "settings_test.json")

FUNCTION_URL = f"{SUPABASE_URL.rstrip('/')}/functions/v1/sync-upload-start"


def sha256_file(path):
    h = hashlib.sha256()

    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)

    return h.hexdigest()


def http_json(url, method="GET", headers=None, body=None):
    data = None

    if body is not None:
        data = json.dumps(body).encode("utf-8")

    request = urllib.request.Request(
        url,
        data=data,
        headers=headers or {},
        method=method,
    )

    try:
        with urllib.request.urlopen(request, timeout=30) as response:
            raw = response.read().decode("utf-8")
            return response.status, json.loads(raw) if raw else {}
    except urllib.error.HTTPError as e:
        raw = e.read().decode("utf-8", errors="replace")

        try:
            payload = json.loads(raw)
        except json.JSONDecodeError:
            payload = {"raw": raw}

        return e.code, payload


def upload_signed_file(path, token, local_file, content_type):
    bucket_name = "tasktimer-backups"

    encoded_path = urllib.parse.quote(path, safe="/")

    url = (
        f"{SUPABASE_URL.rstrip('/')}"
        f"/storage/v1/object/upload/sign/"
        f"{bucket_name}/"
        f"{encoded_path}"
        f"?token={urllib.parse.quote(token)}"
    )

    with open(local_file, "rb") as f:
        data = f.read()

    request = urllib.request.Request(
        url,
        data=data,
        headers={
            "cache-control": "max-age=3600",
            "content-type": content_type,
            "x-upsert": "false",
        },
        method="PUT",
    )

    try:
        with urllib.request.urlopen(request, timeout=60) as response:
            response.read()
            return response.status
    except urllib.error.HTTPError as e:
        error_text = e.read().decode("utf-8", errors="replace")
        raise RuntimeError(
            f"Upload failed for {local_file}\n"
            f"HTTP {e.code}\n"
            f"{error_text}"
        )


def main():
    if "ВСТАВЬ_" in SUPABASE_URL:
        print("ERROR: SUPABASE_URL не заполнен.")
        return 1

    if "ВСТАВЬ_" in DEVICE_TOKEN:
        print("ERROR: DEVICE_TOKEN не заполнен.")
        return 1

    if not os.path.exists(DB_FILE):
        print(f"ERROR: файл не найден: {DB_FILE}")
        return 1

    if not os.path.exists(SETTINGS_FILE):
        print(f"ERROR: файл не найден: {SETTINGS_FILE}")
        return 1

    print("=" * 60)
    print("TaskTimer Cloud upload test")
    print("=" * 60)

    print("\n1. Получаем upload session...")

    status, result = http_json(
        FUNCTION_URL,
        method="POST",
        headers={
            "Authorization": f"Bearer {DEVICE_TOKEN}",
            "Content-Type": "application/json",
        },
        body={
            "base_backup_id": None,
        },
    )

    print(f"HTTP: {status}")

    if status != 200:
        print(json.dumps(result, ensure_ascii=False, indent=2))
        return 1

    upload_id = result["upload_id"]
    sync_id = result["sync_id"]

    print(f"upload_id: {upload_id}")
    print(f"sync_id:   {sync_id}")

    files = result["files"]

    manifest = {
        "format_version": 1,
        "application": "TaskTimer",
        "application_version": "3.0.0",
        "database_schema": 7,
        "backup_id": str(uuid.uuid4()),
        "created_at": datetime.now(timezone.utc).isoformat(),
        "device_id": result["device_id"],
        "device_type": "desktop",
        "database_file": "tasks.db",
        "settings_file": "settings.json",
        "database_sha256": sha256_file(DB_FILE),
        "settings_sha256": sha256_file(SETTINGS_FILE),
    }

    manifest_file = os.path.join(
        os.path.dirname(SETTINGS_FILE),
        "_tasktimer_test_manifest.json",
    )

    with open(
        manifest_file,
        "w",
        encoding="utf-8",
    ) as f:
        json.dump(
            manifest,
            f,
            ensure_ascii=False,
            indent=4,
        )

    print("\n2. Загружаем tasks.db...")

    status = upload_signed_file(
        files["tasks_db"]["path"],
        files["tasks_db"]["token"],
        DB_FILE,
        "application/octet-stream",
    )

    print(f"tasks.db: HTTP {status}")

    print("\n3. Загружаем settings.json...")

    status = upload_signed_file(
        files["settings"]["path"],
        files["settings"]["token"],
        SETTINGS_FILE,
        "application/json",
    )

    print(f"settings.json: HTTP {status}")

    print("\n4. Загружаем manifest.json...")

    status = upload_signed_file(
        files["manifest"]["path"],
        files["manifest"]["token"],
        manifest_file,
        "application/json",
    )

    print(f"manifest.json: HTTP {status}")

    try:
        os.remove(manifest_file)
    except OSError:
        pass

    print("\n" + "=" * 60)
    print("UPLOAD TEST: OK")
    print("=" * 60)
    print(f"Upload ID: {upload_id}")
    print(f"Backup ID: {manifest['backup_id']}")
    print("Commit пока НЕ выполнялся.")

    return 0


if __name__ == "__main__":
    sys.exit(main())