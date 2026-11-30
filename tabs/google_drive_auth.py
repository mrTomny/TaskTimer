from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Optional

from google.auth.transport.requests import Request
from google.oauth2.credentials import Credentials
from google_auth_oauthlib.flow import InstalledAppFlow
from googleapiclient.discovery import Resource, build


# ---------------------------------------------------------
# Google Drive
# ---------------------------------------------------------

SCOPES = [
    "https://www.googleapis.com/auth/drive.appdata",
]


# C:\TaskTimer\credentials.json
PROJECT_ROOT = Path(__file__).resolve().parent.parent
CREDENTIALS_FILE = PROJECT_ROOT / "credentials.json"


# Токен НЕ храним рядом с исходниками.
# Он будет лежать в пользовательском AppData.
APP_DATA_DIR = Path(
    os.environ.get(
        "APPDATA",
        PROJECT_ROOT,
    )
) / "TaskTimer"

TOKEN_FILE = APP_DATA_DIR / "google_token.json"


def _load_existing_credentials() -> Optional[Credentials]:
    """Загружает ранее сохранённый OAuth-токен."""
    if not TOKEN_FILE.exists():
        return None

    try:
        credentials = Credentials.from_authorized_user_file(
            str(TOKEN_FILE),
            SCOPES,
        )
    except Exception:
        return None

    if credentials and credentials.valid:
        return credentials

    if credentials and credentials.expired and credentials.refresh_token:
        try:
            credentials.refresh(Request())
            return credentials
        except Exception:
            return None

    return None


def authorize() -> Credentials:
    """
    Выполняет OAuth-авторизацию Google Drive.

    При первом запуске откроется браузер.
    При последующих запусках используется сохранённый refresh token.
    """
    if not CREDENTIALS_FILE.exists():
        raise FileNotFoundError(
            f"Не найден OAuth credentials:\n{CREDENTIALS_FILE}"
        )

    APP_DATA_DIR.mkdir(
        parents=True,
        exist_ok=True,
    )

    credentials = _load_existing_credentials()

    if credentials:
        return credentials

    flow = InstalledAppFlow.from_client_secrets_file(
        str(CREDENTIALS_FILE),
        SCOPES,
    )

    credentials = flow.run_local_server(
        host="localhost",
        port=0,
        access_type="offline",
        prompt="consent",
    )

    TOKEN_FILE.write_text(
        credentials.to_json(),
        encoding="utf-8",
    )

    return credentials


def create_drive_service() -> Resource:
    """Создаёт Google Drive API client."""
    credentials = authorize()

    return build(
        "drive",
        "v3",
        credentials=credentials,
        cache_discovery=False,
    )


def test_app_data_folder() -> None:
    """
    Проверяет доступ к скрытому appDataFolder.
    Файлы пользователя Google Drive здесь не затрагиваются.
    """
    service = create_drive_service()

    response = (
        service.files()
        .list(
            spaces="appDataFolder",
            fields="files(id,name,mimeType)",
            pageSize=100,
        )
        .execute()
    )

    files = response.get("files", [])

    print()
    print("========================================")
    print("Google Drive authorization: OK")
    print("Scope: drive.appdata")
    print(f"Token: {TOKEN_FILE}")
    print(f"appDataFolder files: {len(files)}")
    print("========================================")

    if files:
        print()
        print("Files:")
        for item in files:
            print(
                f"  - {item.get('name', '<без имени>')} "
                f"[{item.get('id', '')}]"
            )
    else:
        print()
        print("appDataFolder пока пуст.")


def main() -> None:
    try:
        test_app_data_folder()
    except Exception as exc:
        print()
        print("========================================")
        print("Google Drive ERROR")
        print("========================================")
        print(str(exc))
        print()

        raise


if __name__ == "__main__":
    main()