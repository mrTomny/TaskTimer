import os
if __name__ == '__main__':
    import sys
    from pathlib import Path
    sys.path.insert(0,str(Path(__file__).resolve().parents[2]))
    from tests.cloud.live_guard import configure_live_test
    _isolated_cloud_run = configure_live_test()

import re
import requests

from tests.cloud.test_tasktimer_cloud_client import (
    SUPABASE_URL,
    DEVICE_TOKEN,
)


FUNCTION_URL = f"{SUPABASE_URL}/functions/v1/recovery-create"

RECOVERY_PATTERN = re.compile(
    r"^TT-[A-HJ-NP-Z2-9]{4}-[A-HJ-NP-Z2-9]{4}-[A-HJ-NP-Z2-9]{4}-[A-HJ-NP-Z2-9]{4}$"
)


def main():
    print("=== RECOVERY CREATE TEST ===")

    response = requests.post(
        FUNCTION_URL,
        headers={
            "Authorization": f"Bearer {DEVICE_TOKEN}",
            "Content-Type": "application/json",
            "Accept": "application/json",
        },
        json={},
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
            f"recovery-create вернул HTTP {response.status_code}"
        )

    if result.get("success") is not True:
        raise RuntimeError(
            f"success != true: {result}"
        )

    sync_id = result.get("sync_id")
    recovery_code = result.get("recovery_code")

    if not sync_id:
        raise RuntimeError("В ответе отсутствует sync_id")

    if not recovery_code:
        raise RuntimeError("В ответе отсутствует recovery_code")

    if not RECOVERY_PATTERN.fullmatch(recovery_code):
        raise RuntimeError(
            f"Некорректный формат Recovery Code: {recovery_code}"
        )

    print(f"sync_id: {sync_id}")
    print(f"recovery_code: {recovery_code}")
    print("Recovery Code format: OK")
    print()
    print("RECOVERY CREATE TEST: OK")


if __name__ == "__main__":
    main()