import os
if __name__ == '__main__':
    import sys
    from pathlib import Path
    sys.path.insert(0,str(Path(__file__).resolve().parents[2]))
    from tests.cloud.live_guard import configure_live_test
    _isolated_cloud_run = configure_live_test()

import json
import requests


SUPABASE_URL = os.environ.get("TASKTIMER_TEST_CLOUD_URL", "")
FUNCTION_URL = f"{SUPABASE_URL}/functions/v1/sync-upload-start"

# Используй тот же локальный device token, что и в test_cloud_upload.py.
# Сам токен сюда можешь вставить, но мне его не отправляй.
DEVICE_TOKEN = os.environ.get("TASKTIMER_TEST_DEVICE_TOKEN", "")

# Специально неправильный / устаревший backup_id.
BASE_BACKUP_ID = "00000000-0000-0000-0000-000000000000"


def main():
    headers = {
        "Authorization": f"Bearer {DEVICE_TOKEN}",
        "Content-Type": "application/json",
    }

    payload = {
        "base_backup_id": BASE_BACKUP_ID
    }

    print("=== SYNC CONFLICT TEST ===")

    response = requests.post(
        FUNCTION_URL,
        headers=headers,
        json=payload,
        timeout=30,
    )

    print(f"HTTP: {response.status_code}")

    try:
        result = response.json()
    except Exception:
        print(response.text)
        raise RuntimeError("Ответ не является JSON")

    print(json.dumps(result, indent=2, ensure_ascii=False))

    if response.status_code != 409:
        raise RuntimeError(
            f"Ожидался HTTP 409, получен HTTP {response.status_code}"
        )

    if result.get("error") != "backup_conflict":
        raise RuntimeError(
            f"Ожидалась ошибка backup_conflict, получено: {result.get('error')}"
        )

    print()
    print("CONFLICT TEST: OK")
    print("Старый base_backup_id корректно отклонён сервером.")


if __name__ == "__main__":
    main()