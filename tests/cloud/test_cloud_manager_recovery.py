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
from tabs.tasktimer_cloud import TaskTimerCloudClient


SYNC_ID = os.environ.get("TASKTIMER_TEST_SYNC_ID", "00000000-0000-0000-0000-000000000001")
DEVICE_ID = os.environ.get("TASKTIMER_TEST_DEVICE_ID", "00000000-0000-0000-0000-000000000001")
DEVICE_TOKEN = os.environ.get("TASKTIMER_TEST_DEVICE_TOKEN", "")


def main():
    print("=== CLOUD MANAGER RECOVERY TEST ===")

    original_restore = TaskTimerCloudClient.restore_recovery

    def fake_restore(self, recovery_code, device_type="desktop", device_name="TaskTimer PC"):
        if recovery_code != "TEST-RECOVERY-CODE":
            raise RuntimeError("Некорректный тестовый Recovery Code")

        return {
            "success": True,
            "sync_id": SYNC_ID,
            "device_id": DEVICE_ID,
            "device_type": device_type,
            "device_name": device_name,
            "device_token": DEVICE_TOKEN,
        }

    TaskTimerCloudClient.restore_recovery = fake_restore

    try:
        with tempfile.TemporaryDirectory(
            prefix="tasktimer_cloud_manager_recovery_test_"
        ) as temp_dir:

            app_dir = Path(temp_dir)
            db_file = app_dir / "tasks.db"
            settings_file = app_dir / "settings.json"

            manager = TaskTimerCloudManager(
                app_dir=str(app_dir),
                db_file=str(db_file),
                settings_file=str(settings_file),
                supabase_url="https://example.supabase.co",
            )

            if manager.is_connected:
                raise RuntimeError(
                    "Новый менеджер неожиданно уже подключён"
                )

            result = manager.restore_recovery(
                recovery_code="TEST-RECOVERY-CODE",
                device_name="Recovery Test PC",
            )

            if result["sync_id"] != SYNC_ID:
                raise RuntimeError("sync_id не совпадает")

            if result["device_id"] != DEVICE_ID:
                raise RuntimeError("device_id не совпадает")

            print("restore_recovery: OK")

            if not manager.is_connected:
                raise RuntimeError(
                    "Менеджер не стал подключённым после restore"
                )

            print("is_connected: OK")

            identity = manager.get_identity()

            if identity["sync_id"] != SYNC_ID:
                raise RuntimeError(
                    "В identity неверный sync_id"
                )

            if identity["device_id"] != DEVICE_ID:
                raise RuntimeError(
                    "В identity неверный device_id"
                )

            if identity["device_token"] != DEVICE_TOKEN:
                raise RuntimeError(
                    "В identity неверный device_token"
                )

            print("identity: OK")

            state_file = app_dir / "cloud_state.json"

            if not state_file.exists():
                raise RuntimeError(
                    "cloud_state.json не создан"
                )

            restored_state = CloudStateManager(
                app_dir=str(app_dir)
            ).load()

            if restored_state["device_token"] != DEVICE_TOKEN:
                raise RuntimeError(
                    "device_token не сохранился в state"
                )

            print("state persistence: OK")

    finally:
        TaskTimerCloudClient.restore_recovery = original_restore

    print()
    print("CLOUD MANAGER RECOVERY TEST: OK")


if __name__ == "__main__":
    main()