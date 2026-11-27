import os
if __name__ == '__main__':
    import sys
    from pathlib import Path
    sys.path.insert(0,str(Path(__file__).resolve().parents[2]))
    from tests.cloud.live_guard import configure_live_test
    _isolated_cloud_run = configure_live_test()

import json
import tempfile
from pathlib import Path

from tabs.cloud_state import CloudStateManager


SYNC_ID = os.environ.get("TASKTIMER_TEST_SYNC_ID", "00000000-0000-0000-0000-000000000001")
DEVICE_ID = os.environ.get("TASKTIMER_TEST_DEVICE_ID", "00000000-0000-0000-0000-000000000001")
DEVICE_TYPE = "desktop"
DEVICE_NAME = "Test PC"
DEVICE_TOKEN = os.environ.get("TASKTIMER_TEST_DEVICE_TOKEN", "")


def main():
    print("=== CLOUD STATE TEST ===")

    with tempfile.TemporaryDirectory(
        prefix="tasktimer_cloud_state_test_"
    ) as temp_dir:

        state_file = Path(temp_dir) / "cloud_state.json"

        manager = CloudStateManager(
            state_file=str(state_file)
        )

        if manager.exists():
            raise RuntimeError(
                "cloud_state.json неожиданно существует до теста"
            )

        manager.save(
            sync_id=SYNC_ID,
            device_id=DEVICE_ID,
            device_type=DEVICE_TYPE,
            device_name=DEVICE_NAME,
            device_token=DEVICE_TOKEN,
        )

        print(f"State file: {state_file}")

        if not state_file.exists():
            raise RuntimeError(
                "cloud_state.json не был создан"
            )

        raw_text = state_file.read_text(
            encoding="utf-8"
        )

        if DEVICE_TOKEN in raw_text:
            raise RuntimeError(
                "device_token записан в JSON открытым текстом"
            )

        print("device_token plaintext: NOT FOUND")

        raw_state = json.loads(raw_text)

        if raw_state.get("version") != 1:
            raise RuntimeError(
                "Некорректная version"
            )

        if raw_state.get("sync_id") != SYNC_ID:
            raise RuntimeError(
                "Некорректный sync_id"
            )

        if raw_state.get("device_id") != DEVICE_ID:
            raise RuntimeError(
                "Некорректный device_id"
            )

        if raw_state.get("device_type") != DEVICE_TYPE:
            raise RuntimeError(
                "Некорректный device_type"
            )

        if raw_state.get("device_name") != DEVICE_NAME:
            raise RuntimeError(
                "Некорректный device_name"
            )

        encrypted_token = raw_state.get("device_token")

        if not encrypted_token:
            raise RuntimeError(
                "В JSON отсутствует защищённый token"
            )

        print("DPAPI protected token: OK")

        restored = manager.load()

        if not restored:
            raise RuntimeError(
                "load() вернул None"
            )

        if restored["sync_id"] != SYNC_ID:
            raise RuntimeError(
                "sync_id после загрузки не совпадает"
            )

        if restored["device_id"] != DEVICE_ID:
            raise RuntimeError(
                "device_id после загрузки не совпадает"
            )

        if restored["device_type"] != DEVICE_TYPE:
            raise RuntimeError(
                "device_type после загрузки не совпадает"
            )

        if restored["device_name"] != DEVICE_NAME:
            raise RuntimeError(
                "device_name после загрузки не совпадает"
            )

        if restored["device_token"] != DEVICE_TOKEN:
            raise RuntimeError(
                "device_token после DPAPI расшифровки не совпадает"
            )

        print("save/load: OK")
        print("device_token restore: OK")

        manager.clear()

        if state_file.exists():
            raise RuntimeError(
                "Файл не удалился после clear()"
            )

        print("clear: OK")

    print()
    print("CLOUD STATE TEST: OK")


if __name__ == "__main__":
    main()