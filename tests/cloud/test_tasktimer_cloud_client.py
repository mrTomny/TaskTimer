import os
if __name__ == '__main__':
    import sys
    from pathlib import Path
    sys.path.insert(0,str(Path(__file__).resolve().parents[2]))
    from tests.cloud.live_guard import configure_live_test
    _isolated_cloud_run = configure_live_test()

import json

from tabs.tasktimer_cloud import TaskTimerCloudClient


SUPABASE_URL = os.environ.get("TASKTIMER_TEST_CLOUD_URL", "")

# Используй тот же device token, что и в test_cloud_upload.py.
# Сам токен сюда можно вставить локально, но в чат его не отправляй.
DEVICE_TOKEN = os.environ.get("TASKTIMER_TEST_DEVICE_TOKEN", "")

DB_FILE = os.path.join(os.environ.get("TASKTIMER_TEST_PROFILE", ""), "tasks_test.db")
SETTINGS_FILE = os.path.join(os.environ.get("TASKTIMER_TEST_PROFILE", ""), "settings_test.json")


def main():
    print("=== TASKTIMER CLOUD CLIENT TEST ===")

    client = TaskTimerCloudClient(
        supabase_url=SUPABASE_URL,
        device_token=DEVICE_TOKEN,
        db_file=DB_FILE,
        settings_file=SETTINGS_FILE,
    )

    print()
    print("--- sync-status ---")

    status = client.status()

    print(json.dumps(status, indent=2, ensure_ascii=False))

    if not status.get("sync_id"):
        raise RuntimeError("В status отсутствует sync_id")

    if not status.get("device_id"):
        raise RuntimeError("В status отсутствует device_id")

    if status.get("device_type") != "desktop":
        raise RuntimeError(
            f"Ожидался device_type=desktop, получено: {status.get('device_type')}"
        )

    if not status.get("has_backup"):
        raise RuntimeError("Ожидался существующий облачный backup")

    if not status.get("backup_id"):
        raise RuntimeError("В status отсутствует backup_id")

    print()
    print("--- portable settings ---")

    portable = client.load_portable_settings()

    print(json.dumps(portable, indent=2, ensure_ascii=False))

    forbidden_keys = {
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

    leaked = forbidden_keys.intersection(portable.keys())

    if leaked:
        raise RuntimeError(
            f"В portable settings остались запрещённые ключи: {sorted(leaked)}"
        )

    print()
    print("STATUS TEST: OK")
    print(f"sync_id: {status['sync_id']}")
    print(f"device_id: {status['device_id']}")
    print(f"backup_id: {status['backup_id']}")
    print(f"portable settings keys: {len(portable)}")
    print("secrets/cloud identifiers: FILTERED")


if __name__ == "__main__":
    main()