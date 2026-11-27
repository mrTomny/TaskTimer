#cloud_state.py

import base64
import ctypes
import json
import os
import tempfile
from ctypes import wintypes


class CloudStateError(Exception):
    pass


class DATA_BLOB(ctypes.Structure):
    _fields_ = [
        ("cbData", wintypes.DWORD),
        ("pbData", ctypes.POINTER(ctypes.c_byte)),
    ]


if os.name == "nt":
    crypt32 = ctypes.WinDLL("crypt32", use_last_error=True)
    
    crypt32.CryptProtectData.argtypes = [
        ctypes.POINTER(DATA_BLOB),
        wintypes.LPCWSTR,
        ctypes.POINTER(DATA_BLOB),
        wintypes.LPVOID,
        wintypes.LPVOID,
        wintypes.DWORD,
        ctypes.POINTER(DATA_BLOB),
    ]
    
    crypt32.CryptProtectData.restype = wintypes.BOOL
    
    crypt32.CryptUnprotectData.argtypes = [
        ctypes.POINTER(DATA_BLOB),
        ctypes.POINTER(wintypes.LPWSTR),
        ctypes.POINTER(DATA_BLOB),
        wintypes.LPVOID,
        wintypes.LPVOID,
        wintypes.DWORD,
        ctypes.POINTER(DATA_BLOB),
    ]
    
    crypt32.CryptUnprotectData.restype = wintypes.BOOL
    
    kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
    kernel32.LocalFree.argtypes = [wintypes.HLOCAL]
    kernel32.LocalFree.restype = wintypes.HLOCAL
    
else:
    crypt32 = kernel32 = None


def _protect(data: bytes) -> bytes:
    if crypt32 is None:
        raise CloudStateError("Device tokens require Windows DPAPI; plaintext storage is forbidden")
    if not isinstance(data, bytes):
        raise TypeError("DPAPI input должен быть bytes")

    input_buffer = ctypes.create_string_buffer(data)

    input_blob = DATA_BLOB(
        len(data),
        ctypes.cast(input_buffer, ctypes.POINTER(ctypes.c_byte)),
    )

    output_blob = DATA_BLOB()

    description = "TaskTimer Cloud device token"

    result = crypt32.CryptProtectData(
        ctypes.byref(input_blob),
        description,
        None,
        None,
        None,
        0,
        ctypes.byref(output_blob),
    )

    if not result:
        error_code = ctypes.get_last_error()
        raise CloudStateError(
            f"Не удалось защитить device token через Windows DPAPI: {error_code}"
        )

    try:
        return ctypes.string_at(
            output_blob.pbData,
            output_blob.cbData,
        )
    finally:
        if output_blob.pbData:
            kernel32.LocalFree(output_blob.pbData)


def _unprotect(data: bytes) -> bytes:
    if crypt32 is None:
        raise CloudStateError("Device tokens require Windows DPAPI")
    if not isinstance(data, bytes):
        raise TypeError("DPAPI input должен быть bytes")

    input_buffer = ctypes.create_string_buffer(data)

    input_blob = DATA_BLOB(
        len(data),
        ctypes.cast(input_buffer, ctypes.POINTER(ctypes.c_byte)),
    )

    output_blob = DATA_BLOB()
    description = wintypes.LPWSTR()

    result = crypt32.CryptUnprotectData(
        ctypes.byref(input_blob),
        ctypes.byref(description),
        None,
        None,
        None,
        0,
        ctypes.byref(output_blob),
    )

    if not result:
        error_code = ctypes.get_last_error()
        raise CloudStateError(
            f"Не удалось расшифровать device token через Windows DPAPI: {error_code}"
        )

    try:
        return ctypes.string_at(
            output_blob.pbData,
            output_blob.cbData,
        )
    finally:
        if output_blob.pbData:
            kernel32.LocalFree(output_blob.pbData)

        if description:
            kernel32.LocalFree(description)


class CloudStateManager:
    VERSION = 1
    PROVIDERS={"supabase","yandex"}

    def __init__(self, app_dir=None, state_file=None, provider="supabase"):
        provider=(provider or "supabase").strip().lower()
        if provider not in self.PROVIDERS:
            raise CloudStateError(f"Недопустимый provider: {provider}")

        self.provider=provider

        if state_file:
            self.state_file=os.path.abspath(state_file)
            self.legacy_state_file=None
        else:
            if app_dir is None:
                app_dir=self._get_default_app_dir()

            os.makedirs(app_dir,exist_ok=True)
            self.state_file=os.path.join(app_dir,f"cloud_state_{provider}.json")
            self.legacy_state_file=os.path.join(app_dir,"cloud_state.json") if provider=="supabase" else None

    @staticmethod
    def _get_default_app_dir():
        appdata=os.getenv("APPDATA")

        if not appdata:
            raise CloudStateError("Переменная окружения APPDATA не определена.")

        app_dir=os.path.join(appdata,"TaskTimer")
        os.makedirs(app_dir,exist_ok=True)

        return app_dir

    def exists(self):
        return os.path.exists(self.state_file) or bool(self.legacy_state_file and os.path.exists(self.legacy_state_file))

    def clear(self):
        for path in (self.state_file,self.legacy_state_file):
            if path and os.path.exists(path):
                os.remove(path)

    def save(self,sync_id,device_id,device_type,device_name,device_token):
        if not sync_id:
            raise CloudStateError("sync_id не указан.")

        if not device_id:
            raise CloudStateError("device_id не указан.")

        if device_type not in {"desktop","mobile"}:
            raise CloudStateError(f"Недопустимый device_type: {device_type}")

        if not device_token:
            raise CloudStateError("device_token не указан.")

        encrypted_token=base64.b64encode(_protect(device_token.encode("utf-8"))).decode("ascii")

        state={
            "version":self.VERSION,
            "provider":self.provider,
            "sync_id":sync_id,
            "device_id":device_id,
            "device_type":device_type,
            "device_name":device_name or "",
            "device_token":encrypted_token,
        }

        self._atomic_write(state)

    def load(self):
        state_path=self.state_file

        if not os.path.exists(state_path):
            if self.legacy_state_file and os.path.exists(self.legacy_state_file):
                state_path=self.legacy_state_file
            else:
                return None

        try:
            with open(state_path,"r",encoding="utf-8") as file:
                state=json.load(file)
        except (OSError,json.JSONDecodeError) as error:
            raise CloudStateError(f"Не удалось прочитать cloud_state: {error}") from error

        if not isinstance(state,dict):
            raise CloudStateError("cloud_state.json должен содержать JSON object.")

        if state.get("version")!=self.VERSION:
            raise CloudStateError(f"Неподдерживаемая версия cloud_state: {state.get('version')}")

        state_provider=state.get("provider","supabase")
        if state_provider!=self.provider:
            raise CloudStateError(f"cloud_state принадлежит provider '{state_provider}', ожидается '{self.provider}'.")

        encrypted_token=state.get("device_token")

        if not encrypted_token:
            raise CloudStateError("В cloud_state отсутствует device_token.")

        try:
            encrypted_bytes=base64.b64decode(encrypted_token,validate=True)
            token=_unprotect(encrypted_bytes).decode("utf-8")
        except Exception as error:
            if isinstance(error,CloudStateError):
                raise
            raise CloudStateError(f"Не удалось восстановить device_token: {error}") from error

        return {
            "version":state["version"],
            "provider":self.provider,
            "sync_id":state.get("sync_id"),
            "device_id":state.get("device_id"),
            "device_type":state.get("device_type"),
            "device_name":state.get("device_name",""),
            "device_token":token,
        }

    def _atomic_write(self,state):
        target_dir=os.path.dirname(self.state_file)

        if target_dir:
            os.makedirs(target_dir,exist_ok=True)

        fd,temp_path=tempfile.mkstemp(
            prefix=".cloud_state_",
            suffix=".tmp",
            dir=target_dir or None,
            text=True,
        )

        try:
            with os.fdopen(fd,"w",encoding="utf-8") as file:
                json.dump(state,file,ensure_ascii=False,indent=2)
                file.flush()
                os.fsync(file.fileno())

            os.replace(temp_path,self.state_file)

        except Exception:
            try:
                os.remove(temp_path)
            except OSError:
                pass

            raise