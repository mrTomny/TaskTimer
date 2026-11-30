from __future__ import annotations

import io
import json
from datetime import datetime, timezone
from typing import Any

from googleapiclient.http import MediaIoBaseDownload, MediaIoBaseUpload

from tabs.google_drive_auth import create_drive_service


SYNC_FILE_NAME = "tasktimer_sync_v1.json"


class GoogleDriveStorage:
    """
    Низкоуровневое хранилище TaskTimer в Google Drive appDataFolder.

    Здесь пока нет логики объединения задач.
    Модуль умеет только:
        - найти sync-файл;
        - создать его;
        - заменить его содержимое;
        - прочитать его.
    """

    def __init__(self) -> None:
        self.service = create_drive_service()

    # ---------------------------------------------------------
    # Поиск файла
    # ---------------------------------------------------------

    def find_sync_file(self) -> str | None:
        response = (
            self.service.files()
            .list(
                spaces="appDataFolder",
                q=(
                    f"name='{SYNC_FILE_NAME}' "
                    "and trashed=false"
                ),
                fields="files(id,name,mimeType,size)",
                pageSize=10,
            )
            .execute()
        )

        files = response.get("files", [])

        if not files:
            return None

        return files[0]["id"]

    # ---------------------------------------------------------
    # Запись
    # ---------------------------------------------------------

    def write_sync_data(self, data: dict[str, Any]) -> str:
        payload = json.dumps(
            data,
            ensure_ascii=False,
            indent=2,
        ).encode("utf-8")

        file_id = self.find_sync_file()

        media = MediaIoBaseUpload(
            io.BytesIO(payload),
            mimetype="application/json",
            resumable=False,
        )

        if file_id:
            result = (
                self.service.files()
                .update(
                    fileId=file_id,
                    media_body=media,
                    fields="id,name,mimeType,size",
                )
                .execute()
            )
        else:
            metadata = {
                "name": SYNC_FILE_NAME,
                "parents": ["appDataFolder"],
                "mimeType": "application/json",
            }

            result = (
                self.service.files()
                .create(
                    body=metadata,
                    media_body=media,
                    fields="id,name,mimeType,size",
                )
                .execute()
            )

        return result["id"]

    # ---------------------------------------------------------
    # Чтение
    # ---------------------------------------------------------

    def read_sync_data(self) -> dict[str, Any] | None:
        file_id = self.find_sync_file()

        if not file_id:
            return None

        request = (
            self.service.files()
            .get_media(
                fileId=file_id
            )
        )

        buffer = io.BytesIO()
        downloader = MediaIoBaseDownload(
            buffer,
            request,
        )

        done = False

        while not done:
            _, done = downloader.next_chunk()

        raw = buffer.getvalue()

        if not raw:
            raise ValueError(
                "Google Drive вернул пустой sync-файл."
            )

        try:
            return json.loads(
                raw.decode("utf-8")
            )
        except json.JSONDecodeError as exc:
            raise ValueError(
                "Google Drive вернул некорректный JSON."
            ) from exc


# -------------------------------------------------------------
# Отдельный тест
# -------------------------------------------------------------

def main() -> None:
    storage = GoogleDriveStorage()

    test_data = {
        "schema_version": 1,
        "application": "TaskTimer",
        "file_version": 1,
        "updated_at": datetime.now(timezone.utc).isoformat(),
        "device": "desktop-test",
        "tasks": [],
        "notes": [],
    }

    print()
    print("========================================")
    print("Google Drive storage test")
    print("========================================")

    print()
    print("Записываем sync-файл...")

    file_id = storage.write_sync_data(test_data)

    print(f"OK")
    print(f"File ID: {file_id}")

    print()
    print("Читаем sync-файл обратно...")

    loaded = storage.read_sync_data()

    if loaded is None:
        raise RuntimeError(
            "Sync-файл не найден после записи."
        )

    print("OK")
    print()
    print(json.dumps(
        loaded,
        ensure_ascii=False,
        indent=2,
    ))

    print()
    print("========================================")
    print("Google Drive storage: OK")
    print("========================================")


if __name__ == "__main__":
    main()