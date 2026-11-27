#cloud_manager.py

import json
from tabs.cloud_state import CloudStateError, CloudStateManager
from tabs.tasktimer_cloud import TaskTimerCloudClient, TaskTimerCloudError
from tabs.yandex_tasktimer_cloud import YandexTaskTimerCloudClient,YandexTaskTimerCloudError


TASKTIMER_CLOUD_URL = "https://shtxepvopzqpqkukyfxb.supabase.co"


class TaskTimerCloudManager:
    def __init__(
        self,
        app_dir,
        db_file,
        settings_file,
        supabase_url=TASKTIMER_CLOUD_URL,
    ):
        self.app_dir = app_dir
        self.db_file = db_file
        self.settings_file = settings_file
        self.supabase_url = (supabase_url or "").strip().rstrip("/")

        self.state = CloudStateManager(app_dir,provider=self.provider)
        self.identity = None
        self._load_identity()

    def _load_identity(self):
        try:
            self.identity = self.state.load()
        except CloudStateError:
            self.identity = None
            raise

    @property
    def is_connected(self):
        self._sync_provider_state()
        return bool(self.identity and self.identity.get("sync_id") and self.identity.get("device_id") and self.identity.get("device_token"))

    def get_identity(self):
        if not self.is_connected:
            return None

        return dict(self.identity)
        
    @property
    def provider(self):
        try:
            with open(self.settings_file,"r",encoding="utf-8") as file:
                return json.load(file).get("tasktimer_cloud_provider","supabase")
        except (OSError,json.JSONDecodeError):
            return "supabase"

    def _sync_provider_state(self):
        provider=self.provider
        if self.state.provider!=provider:
            self.state=CloudStateManager(self.app_dir,provider=provider)
            self._load_identity()


    def _create_client(self):
        self._sync_provider_state()

        if not (self.identity and self.identity.get("sync_id") and self.identity.get("device_id") and self.identity.get("device_token")):
            raise TaskTimerCloudError("TaskTimer Cloud не подключён. Сначала выполните привязку устройства.")

        if self.provider=="yandex":
            return YandexTaskTimerCloudClient(
                device_token=self.identity["device_token"],
                db_file=self.db_file,
                settings_file=self.settings_file,
            )

        return TaskTimerCloudClient(
            supabase_url=self.supabase_url,
            device_token=self.identity["device_token"],
            db_file=self.db_file,
            settings_file=self.settings_file,
        )

    def create_pairing(self, device_name="TaskTimer PC"):
        self._sync_provider_state()
        client = (
            YandexTaskTimerCloudClient(device_token="",db_file=self.db_file,settings_file=self.settings_file)
            if self.provider == "yandex"
            else TaskTimerCloudClient(supabase_url=self.supabase_url,device_token="",db_file=self.db_file,settings_file=self.settings_file)
        )

        result = client.create_pairing(device_name)

        required = (
            "sync_id",
            "device_id",
            "device_token",
        )

        for key in required:
            if not result.get(key):
                raise TaskTimerCloudError(
                    f"pairing-create не вернул обязательное поле: {key}"
                )

        self.state.save(
            sync_id=result["sync_id"],
            device_id=result["device_id"],
            device_type=result.get("device_type", "desktop"),
            device_name=result.get("device_name", device_name),
            device_token=result["device_token"],
        )

        self._load_identity()

        return result

    def join_pairing(self, pairing_code, device_name="TaskTimer PC"):
        self._sync_provider_state()
        client = (
            YandexTaskTimerCloudClient(device_token="",db_file=self.db_file,settings_file=self.settings_file)
            if self.provider == "yandex"
            else TaskTimerCloudClient(supabase_url=self.supabase_url,device_token="",db_file=self.db_file,settings_file=self.settings_file)
        )

        result = client.join_pairing(
            pairing_code=pairing_code,
            device_name=device_name,
        )

        required = (
            "sync_id",
            "device_id",
            "device_token",
        )

        for key in required:
            if not result.get(key):
                raise TaskTimerCloudError(
                    f"pairing-join не вернул обязательное поле: {key}"
                )

        self.state.save(
            sync_id=result["sync_id"],
            device_id=result["device_id"],
            device_type=result.get("device_type", "desktop"),
            device_name=result.get("device_name", device_name),
            device_token=result["device_token"],
        )

        self._load_identity()

        return result

    def status(self):
        return self._create_client().status()

    def create_recovery_code(self, device_name=None):
        return self._create_client().create_recovery_code(
            device_name=device_name)

    def restore_recovery(self, recovery_code, device_name="TaskTimer PC"):
        self._sync_provider_state()

        client = (
            YandexTaskTimerCloudClient(device_token="",db_file=self.db_file,settings_file=self.settings_file)
            if self.provider == "yandex"
            else TaskTimerCloudClient(supabase_url=self.supabase_url,device_token="",db_file=self.db_file,settings_file=self.settings_file)
        )

        result = client.restore_recovery(
            recovery_code=recovery_code,
            device_type="desktop",
            device_name=device_name,
        )

        self.state.save(
            sync_id=result["sync_id"],
            device_id=result["device_id"],
            device_type=result.get("device_type", "desktop"),
            device_name=result.get("device_name", device_name),
            device_token=result["device_token"],
        )

        self._load_identity()

        return result

    def upload(self):
        return self._create_client().upload()

        return client.upload(
            base_backup_id=base_backup_id
        )

    def download_to(self, target_db_file, target_settings_file):
        return self._create_client().download(
            target_db_file=target_db_file,
            target_settings_file=target_settings_file,
        )

    def disconnect_local(self):
        self.state.clear()
        self.identity = None

    def require_connected(self):
        if not self.is_connected:
            raise TaskTimerCloudError(
                "TaskTimer Cloud не подключён."
            )

        return self.identity