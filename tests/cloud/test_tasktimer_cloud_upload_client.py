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

# Тот же token, который уже используется в test_tasktimer_cloud_client.py.
# Сам token в чат не отправляй.
DEVICE_TOKEN = os.environ.get("TASKTIMER_TEST_DEVICE_TOKEN", "")

DB_FILE = os.path.join(os.environ.get("TASKTIMER_TEST_PROFILE", ""), "tasks_test.db")
SETTINGS_FILE = os.path.join(os.environ.get("TASKTIMER_TEST_PROFILE", ""), "settings_test.json")


def main():
    print("=== TASKTIMER CLOUD CLIENT UPLOAD TEST ===")

    client = TaskTimerCloudClient(
        supabase_url=SUPABASE_URL,
        device_token=DEVICE_TOKEN,
        db_file=DB_FILE,
        settings_file=SETTINGS_FILE,
    )

    print()
    print("--- current status ---")

    before = client.status()

    print(json.dumps(before, indent=2, ensure_ascii=False))

    if not before.get("has_backup"):
        raise RuntimeError("Перед upload должен существовать текущий backup")

    old_backup_id = before["backup_id"]

    print()
    print(f"OLD BACKUP ID: {old_backup_id}")

    print()
    print("--- upload ---")

    result = client.upload(base_backup_id=old_backup_id)

    print(json.dumps(result, indent=2, ensure_ascii=False))

    print()
    print("--- status after upload ---")

    after = client.status()

    print(json.dumps(after, indent=2, ensure_ascii=False))

    if not after.get("has_backup"):
        raise RuntimeError("После upload backup должен существовать")

    new_backup_id = after.get("backup_id")

    if not new_backup_id:
        raise RuntimeError("После upload отсутствует backup_id")

    if new_backup_id == old_backup_id:
        raise RuntimeError(
            "backup_id не изменился. Ожидался новый snapshot."
        )

    print()
    print("UPLOAD CLIENT TEST: OK")
    print(f"OLD BACKUP ID: {old_backup_id}")
    print(f"NEW BACKUP ID: {new_backup_id}")


if __name__ == "__main__":
    main()