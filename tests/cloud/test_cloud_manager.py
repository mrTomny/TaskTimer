import os
if __name__ == '__main__':
    import sys
    from pathlib import Path
    sys.path.insert(0,str(Path(__file__).resolve().parents[2]))
    from tests.cloud.live_guard import configure_live_test
    _isolated_cloud_run = configure_live_test()

from pathlib import Path
import tempfile

from tabs.cloud_manager import TaskTimerCloudManager
from tabs.cloud_state import CloudStateManager


SYNC_ID = os.environ.get("TASKTIMER_TEST_SYNC_ID", "00000000-0000-0000-0000-000000000001")
DEVICE_ID = os.environ.get("TASKTIMER_TEST_DEVICE_ID", "00000000-0000-0000-0000-000000000001")
DEVICE_TOKEN = os.environ.get("TASKTIMER_TEST_DEVICE_TOKEN", "")


def main():
    print("=== CLOUD MANAGER TEST ===")

    with tempfile.TemporaryDirectory(
        prefix="tasktimer_cloud_manager_test_"
    ) as temp_dir:

        app_dir = Path(temp_dir)
        db_file = app_dir / "tasks.db"
        settings_file = app_dir / "settings.json"

        state = CloudStateManager(
            app_dir=str(app_dir)
        )

        state.save(
            sync_id=SYNC_ID,
            device_id=DEVICE_ID,
            device_type="desktop",
            device_name="Test PC",
            device_token=DEVICE_TOKEN,
        )

        manager = TaskTimerCloudManager(
            app_dir=str(app_dir),
            db_file=str(db_file),
            settings_file=str(settings_file),
            supabase_url="https://example.supabase.co",
        )

        if not manager.is_connected:
            raise RuntimeError(
                "Менеджер не определил существующую привязку"
            )

        identity = manager.get_identity()

        if identity["sync_id"] != SYNC_ID:
            raise RuntimeError("sync_id не совпадает")

        if identity["device_id"] != DEVICE_ID:
            raise RuntimeError("device_id не совпадает")

        if identity["device_token"] != DEVICE_TOKEN:
            raise RuntimeError("device_token не восстановлен")

        print("state loading: OK")
        print("identity: OK")
        print("is_connected: OK")

        manager.disconnect_local()

        if manager.is_connected:
            raise RuntimeError(
                "После disconnect_local менеджер всё ещё подключён"
            )

        if state.exists():
            raise RuntimeError(
                "cloud_state.json не был удалён"
            )

        print("disconnect_local: OK")

    print()
    print("CLOUD MANAGER TEST: OK")


if __name__ == "__main__":
    main()