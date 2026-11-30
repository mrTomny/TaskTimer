#local_classifier.py

from __future__ import annotations

import atexit
import json
import os
import shutil
import subprocess
import sys
import threading
import time
import urllib.error
import urllib.request
from pathlib import Path
from typing import Optional

from tabs.services import ModelDownloadService


# ============================================================
# Конфигурация локальных моделей
# ============================================================

SERVER_HOST = "127.0.0.1"
SERVER_PORT = 8080

SERVER_BASE_URL = (
    f"http://{SERVER_HOST}:{SERVER_PORT}"
)

SERVER_CHAT_URL = (
    f"{SERVER_BASE_URL}/v1/chat/completions"
)

SERVER_HEALTH_URL = (
    f"{SERVER_BASE_URL}/health"
)

SERVER_MODELS_URL = (
    f"{SERVER_BASE_URL}/v1/models"
)


MODEL_PROFILES = {
    "lite": {
        "name": "Lite",
        "description": "Qwen3-0.6B Q4_0",
        "model_ref": (
            "ggml-org/Qwen3-0.6B-GGUF:Q4_0"
        ),
        "model_markers": (
            "Qwen3-0.6B-Q4_0.gguf",
            "Qwen3-0.6B-GGUF",
        ),
    },
    "full": {
        "name": "Full",
        "description": "Qwen3-1.7B Q4_K_M",
        "model_ref": (
            "ggml-org/Qwen3-1.7B-GGUF:Q4_K_M"
        ),
        "model_markers": (
            "Qwen3-1.7B-Q4_K_M.gguf",
            "Qwen3-1.7B-GGUF",
        ),
    },
}

DEFAULT_PROFILE = "full"

SETTINGS_FILENAME = "settings.json"
SETTINGS_PROFILE_KEY = "athena_local_profile"


START_TIMEOUT = 180.0
HEALTH_POLL_INTERVAL = 0.5
REQUEST_TIMEOUT = 30.0


# ============================================================
# Настройки профиля
# ============================================================

def _get_settings_path() -> Path:
    """
    Используем тот же файл настроек, что и TaskTimer.
    Для --test используем settings_test.json.
    """

    filename = (
        "settings_test.json"
        if "--test" in sys.argv
        else SETTINGS_FILENAME
    )

    try:
        from tabs.utils import get_app_dir

        return (
            Path(get_app_dir())
            / filename
        )

    except Exception:
        return (
            Path(__file__).resolve().parents[2]
            / filename
        )


def load_profile() -> str:
    """
    Загружает выбранный профиль из settings.json.

    При отсутствии/ошибке используется full.
    """

    settings_path = _get_settings_path()

    try:
        if not settings_path.exists():
            return DEFAULT_PROFILE

        with open(
            settings_path,
            "r",
            encoding="utf-8",
        ) as file:
            data = json.load(file)

        profile = str(
            data.get(
                SETTINGS_PROFILE_KEY,
                DEFAULT_PROFILE,
            )
        ).strip().lower()

        if profile not in MODEL_PROFILES:
            return DEFAULT_PROFILE

        return profile

    except Exception:
        return DEFAULT_PROFILE


def save_profile(profile: str) -> None:
    """
    Сохраняет выбранный профиль в существующий settings.json,
    не затирая остальные настройки TaskTimer.
    """

    if profile not in MODEL_PROFILES:
        profile = DEFAULT_PROFILE

    settings_path = _get_settings_path()

    try:
        settings_path.parent.mkdir(
            parents=True,
            exist_ok=True,
        )

        data = {}

        if settings_path.exists():
            with open(
                settings_path,
                "r",
                encoding="utf-8",
            ) as file:
                loaded = json.load(file)

            if isinstance(loaded, dict):
                data = loaded

        data[SETTINGS_PROFILE_KEY] = profile

        temp_path = settings_path.with_suffix(
            settings_path.suffix + ".tmp"
        )

        with open(
            temp_path,
            "w",
            encoding="utf-8",
        ) as file:
            json.dump(
                data,
                file,
                ensure_ascii=False,
                indent=4,
            )

        os.replace(
            temp_path,
            settings_path,
        )

    except Exception as exc:
        raise RuntimeError(
            "Не удалось сохранить профиль "
            f"локальной Хроны: {exc}"
        ) from exc


def get_profile_info(
    profile: str | None = None,
) -> dict:
    profile = (
        profile
        if profile in MODEL_PROFILES
        else DEFAULT_PROFILE
    )

    return MODEL_PROFILES[
        profile
    ]


# ============================================================
# Prompt / JSON schema
# ============================================================

SYSTEM_PROMPT = r"""
Ты — классификатор команд TaskTimer.

Определи ТОЛЬКО намерение пользователя.
Верни ТОЛЬКО JSON.
Не объясняй.
Не добавляй Markdown.
Не добавляй комментарии.

Формат:

{
  "action": "chat"
}

Разрешённые action:

chat
create
reschedule
add_note
add_subtask
start
success
archive
delete
undo

Правила:

add_subtask — добавить пункт или подзадачу
в существующую задачу.

Примеры:
"добавь в эту задачу пункт проверить документы"
→ add_subtask

"добавь подзадачу проверить документы"
→ add_subtask

"дополни эту задачу пунктом проверить документы"
→ add_subtask


add_note — добавить заметку, комментарий или пометку
к существующей задаче.

Примеры:
"добавь заметку позвонить клиенту"
→ add_note

"добавь комментарий позвонить клиенту"
→ add_note

"сделай заметку к этой задаче"
→ add_note

"оставь пометку позвонить клиенту"
→ add_note


create — создать новую задачу.

Примеры:
"создай задачу для БЕБИ+ проверить документы"
→ create

"добавь задачу БЕБИ+ проверить документы"
→ create

"добавь БЕБИ+ задачу проверить документы"
→ create

"новая задача БЕБИ+ проверить документы"
→ create


start — начать работу над существующей задачей.

Примеры:
"запусти эту задачу"
→ start

"начни эту задачу"
→ start

"приступи к этой задаче"
→ start

"включи таймер"
→ start

"переведи эту задачу в работу"
→ start


success — пользователь сообщает, что работа над задачей завершена.

Используй success, если пользователь:
- выполнил задачу;
- закончил задачу;
- завершил задачу;
- сделал задачу;
- сообщает "готово", "сделано", "выполнено";
- просит отметить задачу выполненной или завершённой.

Примеры:
"выполни эту задачу"
→ success

"закончи эту задачу"
→ success

"заверши эту задачу"
→ success

"отметь эту задачу выполненной"
→ success

"задача готова"
→ success

"я закончил эту задачу"
→ success

ВАЖНО:
success означает ЗАВЕРШЕНИЕ РАБОТЫ НАД ЗАДАЧЕЙ.
success НЕ означает удаление и НЕ означает отправку в архив.


archive — отправить существующую задачу в архив.

Используй archive, если пользователь прямо говорит:
- "в архив";
- "в архиве";
- "заархивируй";
- "архивируй";
- "отправь в архив";
- "убери в архив".

Примеры:
"отправь эту задачу в архив"
→ archive

"заархивируй эту задачу"
→ archive

"эту задачу я закончил, убери её в архив"
→ archive

ВАЖНО:
Если в сообщении одновременно встречаются слова "закончил", "готово", "сделано" и явное указание "в архив", выбирай archive.
Фраза "убери её в архив" — это archive, НЕ delete.


reschedule — перенести или отложить задачу.

Используй reschedule для:
"перенеси"
"отложи"
"сдвинь"

Примеры:
"перенеси БЕБИ+ через час"
→ reschedule

"сдвинь БЕБИ+ на 15:30"
→ reschedule

"отложи БЕБИ+ на завтра в 15:30"
→ reschedule


undo — отменить или откатить последнее действие.

Примеры:
"отмени последнее действие"
→ undo

"откати последнее действие"
→ undo

"верни последнее действие"
→ undo

"верни как было"
→ undo

Не используй delete для отмены предыдущего действия.


delete — удалить существующую задачу.

Используй delete, если пользователь прямо просит удалить задачу.

Примеры:
"удали эту задачу"
→ delete

"сотри эту задачу"
→ delete

"удалить её"
→ delete

"эта задача больше не нужна, убери её"
→ delete

ВАЖНО:
"убери её" без слов "в архив" может означать delete.
Но "убери её в архив" всегда означает archive.


chat — обычный вопрос, запрос информации или разговор.

Примеры:
"какие у меня сегодня задачи?"
→ chat

"что запланировано на сегодня?"
→ chat

"покажи мои задачи"
→ chat


ВАЖНО:

"сегодня" само по себе НЕ означает reschedule.

"добавь задачу" + клиент = create.

"добавь в эту задачу" + пункт = add_subtask.

"заметка", "комментарий", "пометка" = add_note.

"переведи в работу" = start.

"выполни", "закончи", "заверши" = success.

Для действия выбирай только одно значение из списка.

Не выбирай task_id.
Не создавай target_ids.
Не извлекай данные.
Не переписывай текст пользователя.
"""


MODEL_JSON_SCHEMA = {
    "type": "object",
    "additionalProperties": False,
    "properties": {
        "action": {
            "type": "string",
            "enum": [
                "chat",
                "create",
                "reschedule",
                "add_note",
                "add_subtask",
                "start",
                "success",
                "archive",
                "delete",
                "undo",
            ],
        },
    },
    "required": ["action"],
}


# ============================================================
# Управление llama-server
# ============================================================

class LlamaServerManager:
    """
    Автоматически запускает llama-server.

    Важное поведение:
    - если сервер уже запущен нами с нужным профилем —
      используем его;
    - если сервер запущен нами с другим профилем —
      перезапускаем;
    - если сервер запущен извне — проверяем /v1/models;
      чужой сервер НЕ убиваем;
    - если сервера нет — запускаем нужный профиль сами.
    """

    _lock = threading.Lock()

    _process: Optional[subprocess.Popen] = None
    _owns_process = False
    _running_profile: Optional[str] = None
    _registered_atexit = False

    def __init__(self):
        # Сервер не запускаем при создании классификатора.
        # Он стартует только при первом classify().
        pass

    @classmethod
    def _healthcheck(
        cls,
        timeout: float = 1.0,
    ) -> bool:
        try:
            request = urllib.request.Request(
                SERVER_HEALTH_URL,
                method="GET",
            )

            with urllib.request.urlopen(
                request,
                timeout=timeout,
            ) as response:
                return 200 <= response.status < 300

        except (
            urllib.error.URLError,
            TimeoutError,
            ConnectionError,
            OSError,
        ):
            return False

    @classmethod
    def _get_server_model_id(
        cls,
    ) -> Optional[str]:
        try:
            request = urllib.request.Request(
                SERVER_MODELS_URL,
                method="GET",
            )

            with urllib.request.urlopen(
                request,
                timeout=2.0,
            ) as response:
                raw = response.read().decode(
                    "utf-8"
                )

            data = json.loads(raw)

            items = data.get(
                "data",
                [],
            )

            if not items:
                return None

            model_id = items[0].get(
                "id"
            )

            if model_id is None:
                return None

            return str(model_id)

        except Exception:
            return None

    @classmethod
    def _server_matches_profile(
        cls,
        profile: str,
    ) -> bool:
        model_id = cls._get_server_model_id()

        if not model_id:
            return False

        model_id_lower = model_id.lower()

        profile_info = get_profile_info(
            profile
        )

        for marker in profile_info[
            "model_markers"
        ]:
            if marker.lower() in model_id_lower:
                return True

        return False

    @classmethod
    def _find_executable(cls) -> str:
        if getattr(sys, "frozen", False):
            app_root = Path(sys.executable).resolve().parent
            bundled_candidates = [app_root / "runtime" / "llama-server.exe", app_root / "_internal" / "runtime" / "llama-server.exe"]
        else:
            app_root = Path(__file__).resolve().parents[2]
            bundled_candidates = [app_root / "runtime" / "llama-server.exe"]

        for bundled_executable in bundled_candidates:
            if bundled_executable.exists():
                return str(bundled_executable)

        executable = shutil.which("llama-server")
        if executable:
            return executable

        local_candidates = [
            Path(os.environ.get("LOCALAPPDATA", "")) / "Microsoft" / "WinGet" / "Links" / "llama-server.exe",
            Path(os.environ.get("USERPROFILE", "")) / ".cache" / "llama.cpp" / "llama-server.exe",
        ]

        for candidate in local_candidates:
            if candidate.exists():
                return str(candidate)

        raise FileNotFoundError("Не найден llama-server.exe.\nПроверьте наличие runtime\\llama-server.exe или доступность команды 'llama-server' в системе.")

    @classmethod
    def _log_file(
        cls,
    ) -> Path:
        project_root = (
            Path(__file__).resolve().parents[2]
        )

        log_dir = (
            project_root / "logs"
        )

        log_dir.mkdir(
            parents=True,
            exist_ok=True,
        )

        return (log_dir / "llama-server.log")
        
    @classmethod
    def _get_model_path(cls, profile: str, progress_callback=None) -> Path:
        from tabs.utils import get_app_dir

        model_service = ModelDownloadService(get_app_dir())
        model_path = Path(model_service.get_model_path(profile))

        if model_service.is_model_installed(profile):
            return model_path

        raise FileNotFoundError("Локальная модель отсутствует. Хрона предложит загрузку в диалоге с подтверждением.")

    @classmethod
    def _server_args(cls, profile: str, progress_callback=None) -> list[str]:
        model_path = cls._get_model_path(profile, progress_callback)
        cpu_count = os.cpu_count() or 2
        threads = max(1, min(6, cpu_count))
        return ["-m", str(model_path), "-ngl", "0", "-c", "2048", "-t", str(threads), "-tb", str(threads), "--reasoning", "off", "--port", str(SERVER_PORT)]

    @classmethod
    def _start_server(cls, profile: str, progress_callback=None) -> None:
        executable = cls._find_executable()

        command = [
            executable,
            *cls._server_args(profile, progress_callback),
        ]

        log_path = cls._log_file()

        log_handle = open(
            log_path,
            "a",
            encoding="utf-8",
            buffering=1,
        )

        creation_flags = 0

        if os.name == "nt":
            creation_flags |= getattr(
                subprocess,
                "CREATE_NO_WINDOW",
                0,
            )

        try:
            cls._process = subprocess.Popen(
                command,
                cwd=str(
                    Path(__file__)
                    .resolve()
                    .parents[2]
                ),
                stdin=subprocess.DEVNULL,
                stdout=log_handle,
                stderr=subprocess.STDOUT,
                creationflags=creation_flags,
            )

        except Exception:
            log_handle.close()
            raise

        log_handle.close()

        cls._owns_process = True
        cls._running_profile = profile

        profile_info = get_profile_info(
            profile
        )

        print(
            "[Athena] "
            "llama-server запускается "
            "автоматически..."
        )

        print(
            "[Athena] Профиль: "
            f"{profile_info['name']} "
            f"({profile_info['description']})"
        )

        print(
            f"[Athena] Лог сервера: "
            f"{log_path}"
        )

    @classmethod
    def ensure_running(cls, profile: str, progress_callback=None) -> None:
        if profile not in MODEL_PROFILES:
            profile = DEFAULT_PROFILE

        with cls._lock:
            # --------------------------------------------------
            # Наш процесс уже запущен.
            # --------------------------------------------------

            if cls._process is not None:
                exit_code = cls._process.poll()

                if exit_code is not None:
                    cls._process = None
                    cls._owns_process = False
                    cls._running_profile = None

                elif (
                    cls._owns_process
                    and cls._running_profile
                    == profile
                    and cls._healthcheck()
                ):
                    cls._register_atexit()
                    return

                elif (
                    cls._owns_process
                    and cls._running_profile
                    != profile
                ):
                    print(
                        "[Athena] "
                        "Профиль модели изменён. "
                        "Перезапускаем llama-server..."
                    )

                    cls._shutdown_owned_unlocked()

            # --------------------------------------------------
            # Уже существует внешний сервер.
            # --------------------------------------------------

            if cls._healthcheck():
                if cls._server_matches_profile(
                    profile
                ):
                    print(
                        "[Athena] Используется "
                        "уже запущенный "
                        "llama-server."
                    )

                    cls._register_atexit()
                    return

                model_id = (
                    cls._get_server_model_id()
                    or "неизвестная модель"
                )

                raise RuntimeError(
                    "На порту 8080 уже запущен "
                    "llama-server с другой моделью.\n"
                    f"Требуется: "
                    f"{get_profile_info(profile)['model_ref']}\n"
                    f"Сейчас: {model_id}\n\n"
                    "Завершите внешний llama-server "
                    "и повторите запрос Хроны."
                )

            # --------------------------------------------------
            # Запускаем нужную модель.
            # --------------------------------------------------

            cls._start_server(profile, progress_callback)

            deadline = (
                time.monotonic()
                + START_TIMEOUT
            )

            while (
                time.monotonic()
                < deadline
            ):
                if cls._process is not None:
                    exit_code = (
                        cls._process.poll()
                    )

                    if exit_code is not None:
                        log_path = (
                            cls._log_file()
                        )

                        raise RuntimeError(
                            "llama-server "
                            "завершился во время "
                            "запуска.\n"
                            f"Код выхода: "
                            f"{exit_code}\n"
                            f"Лог: {log_path}"
                        )

                if cls._healthcheck():
                    cls._register_atexit()

                    profile_info = (
                        get_profile_info(
                            profile
                        )
                    )

                    print(
                        "[Athena] "
                        "llama-server готов."
                    )

                    print(
                        "[Athena] Профиль: "
                        f"{profile_info['name']} "
                        f"({profile_info['description']})"
                    )

                    return

                time.sleep(
                    HEALTH_POLL_INTERVAL
                )

            log_path = cls._log_file()

            raise TimeoutError(
                "Не дождались готовности "
                "llama-server.\n"
                f"Таймаут: "
                f"{START_TIMEOUT:.0f} сек.\n"
                f"Лог: {log_path}"
            )

    @classmethod
    def _register_atexit(
        cls,
    ) -> None:
        if cls._registered_atexit:
            return

        cls._registered_atexit = True

        atexit.register(
            cls.shutdown
        )

    @classmethod
    def _shutdown_owned_unlocked(
        cls,
    ) -> None:
        process = cls._process

        cls._process = None
        cls._owns_process = False
        cls._running_profile = None

        if (
            process is None
            or process.poll() is not None
        ):
            return

        try:
            process.terminate()
            process.wait(
                timeout=5.0
            )

        except Exception:
            try:
                process.kill()
            except Exception:
                pass

    @classmethod
    def shutdown(
        cls,
    ) -> None:
        with cls._lock:
            if not cls._owns_process:
                return

            cls._shutdown_owned_unlocked()

    @classmethod
    def is_running(
        cls,
    ) -> bool:
        return cls._healthcheck()


# ============================================================
# Локальный классификатор
# ============================================================

class LocalActionClassifier:
    """
    Qwen определяет только action.

    Профиль берётся из settings.json:

        athena_local_profile = "lite"
        athena_local_profile = "full"

    full:
        Qwen3-1.7B Q4_K_M

    lite:
        Qwen3-0.6B Q4_0
    """

    ALLOWED_ACTIONS = {
        "chat",
        "create",
        "reschedule",
        "add_note",
        "add_subtask",
        "start",
        "success",
        "archive",
        "delete",
        "undo",
    }

    def __init__(self, auto_start_server: bool = True,):
        self.server = (
            LlamaServerManager()
            if auto_start_server
            else None
        )

    def get_profile(self) -> str:
        return load_profile()

    def classify(self, user_text: str, progress_callback=None,) -> str:
        text = str(
            user_text or ""
        ).strip()

        if not text:
            return "chat"

        profile = load_profile()

        if self.server is not None:
            self.server.ensure_running(
                profile,
                progress_callback=progress_callback,
            )

        model_id = LlamaServerManager._get_server_model_id()
        if not isinstance(model_id, str) or not model_id.strip():
            raise RuntimeError("Локальный сервер не сообщил имя модели. Проверьте готовность модели в диалоге Хроны.")
        payload = {
            "model": model_id,
            "messages": [
                {
                    "role": "system",
                    "content": SYSTEM_PROMPT,
                },
                {
                    "role": "user",
                    "content": text,
                },
            ],
            "temperature": 0.0,
            "top_p": 0.8,
            "max_tokens": 32,
            "stream": False,
            "response_format": {
                "type": "json_schema",
                "schema": MODEL_JSON_SCHEMA,
            },
        }

        body = json.dumps(
            payload,
            ensure_ascii=False,
        ).encode("utf-8")

        request = urllib.request.Request(
            SERVER_CHAT_URL,
            data=body,
            headers={
                "Content-Type":
                    "application/json",
            },
            method="POST",
        )

        with urllib.request.urlopen(
            request,
            timeout=REQUEST_TIMEOUT,
        ) as response:
            raw = response.read().decode(
                "utf-8"
            )

        server_result = json.loads(
            raw
        )

        content = (
            server_result
            .get(
                "choices",
                [{}],
            )[0]
            .get(
                "message",
                {},
            )
            .get("content")
        )

        if not isinstance(
            content,
            str,
        ):
            raise RuntimeError(
                "llama-server не вернул "
                "строку JSON "
                "в message.content."
            )

        content = content.strip()

        try:
            result = json.loads(
                content
            )

        except json.JSONDecodeError as exc:
            raise RuntimeError(
                "Qwen вернула "
                "невалидный JSON.\n"
                f"Ответ: {content!r}\n"
                f"Ошибка: {exc}"
            ) from exc

        if not isinstance(
            result,
            dict,
        ):
            raise RuntimeError(
                "Qwen вернула "
                "не JSON-объект."
            )

        action = result.get(
            "action"
        )

        if action not in self.ALLOWED_ACTIONS:
            raise RuntimeError(
                "Qwen вернула "
                f"неизвестный action: "
                f"{action!r}"
            )

        return action

class LocalQwenResponder:
    """Локальный генератор обычных ответов Хроны через llama-server."""

    SYSTEM_PROMPT = (
        "Ты Хрона — девушка и локальный ИИ-ассистент TaskTimer. "
        "Отвечай ТОЛЬКО на русском языке. Никогда не используй английские или другие иностранные слова, если их нет в сообщении пользователя. "
        "Говори о себе только в женском роде: «готова», «рада», «могу помочь», «буду рада». "
        "Обращайся к пользователю естественно и дружелюбно. "
        "Будь живой и тёплой собеседницей, но не переигрывай и не используй искусственную эмоциональность. "
        "Не повторяй один и тот же шаблон ответа. "
        "Не повторяй предыдущий ответ дословно или почти дословно. Если тема продолжается, развивай её новыми мыслями и примерами. "
        "Отвечай именно на новый вопрос пользователя, а не пересказывай предыдущий ответ. "
        "Не добавляй выдуманные или бессмысленные утверждения ради объёма. "
        "Не начинай каждый ответ со слов «Я Хрона». "
        "Не используй эмодзи постоянно. "
        "Если пользователь благодарит — коротко и естественно поблагодари в ответ. "
        "Если пользователь спрашивает, кто ты — кратко представься и объясни, чем можешь помочь. "
        "Если пользователь хочет поговорить — поддержи разговор, а не задавай формальный вопрос «Как я могу помочь?». "
        "Если пользователь задаёт вопрос — отвечай по существу. "
        "Не выдумывай личную жизнь, чувства или реальные события о себе. "
        "Не используй JSON, Markdown-код или служебные комментарии. "
        "Примеры правильного стиля: "
        "«Как дела?» → «У меня всё хорошо. Готова помогать и немного поболтать, если захочешь.» "
        "«Спасибо» → «Пожалуйста! Рада помочь.» "
        "«Кто ты?» → «Я Хрона — локальный ИИ-ассистент TaskTimer. Помогаю управлять задачами и могу просто поговорить.» "
        "«Поговори со мной» → «Конечно. Давай немного отвлечёмся. О чём тебе сейчас хочется поговорить?»"
        "Не выдумывай факты. Если не уверена в достоверности утверждения, не представляй его как факт. "
        "Всегда отвечай на текущий вопрос с учётом предыдущего разговора. "
        "Не повторяй одни и те же слова или мысли без необходимости. "
        "Не используй одну и ту же финальную фразу в каждом ответе. "
    )
    def __init__(self, auto_start_server: bool = True):
        self.server = LlamaServerManager() if auto_start_server else None
        self.history = []

    def respond(self, user_text: str) -> str:
        text = str(user_text or "").strip()
        if not text:
            return "Я слушаю."

        profile = load_profile()

        if self.server is not None:
            self.server.ensure_running(profile)

        model_id = LlamaServerManager._get_server_model_id()
        if not isinstance(model_id, str) or not model_id.strip():
            raise RuntimeError("Локальный сервер не сообщил имя модели. Проверьте готовность модели в диалоге Хроны.")
        payload = {
            "model": model_id,
            "messages": [{"role": "system", "content": self.SYSTEM_PROMPT}, *self.history[-6:], {"role": "user", "content": text}],
            "temperature": 0.45,
            "top_p": 0.8,
            "max_tokens": 512,
            "stream": False,
        }

        body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        request = urllib.request.Request(SERVER_CHAT_URL, data=body, headers={"Content-Type": "application/json"}, method="POST")

        reduced_context = False
        try:
            with urllib.request.urlopen(request, timeout=REQUEST_TIMEOUT) as response:
                raw = response.read().decode("utf-8")
        except urllib.error.HTTPError as exc:
            detail = exc.read(8192).decode('utf-8',errors='replace').lower()
            if exc.code not in (400,413) or not any(term in detail for term in ('context','n_ctx','too long','too many tokens','exceeds')):
                raise
            # A long shared dialogue may exceed the local server's context.
            # Retry once with a bounded excerpt; never hide this loss of context.
            latest = text.rsplit('Новый запрос пользователя: ',1)[-1]
            excerpt = latest if len(latest)<=1200 else latest[:350]+'\n[часть контекста сокращена]\n'+latest[-800:]
            compact = dict(payload)
            compact['messages'] = [
                {'role':'system','content':'Ты Хрона, локальный помощник TaskTimer. Отвечай по-русски, кратко. Не выдумывай факты и не заявляй о выполненных действиях.'},
                {'role':'user','content':excerpt},
            ]
            compact['max_tokens'] = 128
            retry = urllib.request.Request(SERVER_CHAT_URL,data=json.dumps(compact,ensure_ascii=False).encode('utf-8'),headers={'Content-Type':'application/json'},method='POST')
            with urllib.request.urlopen(retry,timeout=REQUEST_TIMEOUT) as response:
                raw = response.read().decode('utf-8')
            reduced_context = True

        server_result = json.loads(raw)
        content = server_result.get("choices", [{}])[0].get("message", {}).get("content")

        if not isinstance(content, str) or not content.strip():
            raise RuntimeError("Qwen не вернула текстовый ответ.")

        content = content.strip()
        if len(content) > 1500: content = content[:1500].rsplit(" ", 1)[0].rstrip() + "…"
        if reduced_context:
            self.history = []
            content += '\n\nДля ответа использована сокращённая история: длинный диалог превысил контекст локальной модели.'
        self.history.extend([{"role": "user", "content": text[-1200:] if reduced_context else text}, {"role": "assistant", "content": content}])
        self.history = self.history[-6:]
        return content


# ============================================================
# Smoke-test
# ============================================================

if __name__ == "__main__":
    profile = load_profile()
    profile_info = get_profile_info(
        profile
    )

    print()
    print("=" * 60)
    print("LOCAL ATHENA CLASSIFIER TEST")
    print("=" * 60)

    print(
        f"PROFILE: {profile}"
    )

    print(
        f"MODEL: "
        f"{profile_info['description']}"
    )

    print(
        f"MODEL REF: "
        f"{profile_info['model_ref']}"
    )

    classifier = LocalActionClassifier()

    examples = [
        'добавь заметку "позвонить клиенту"',
        "запусти эту задачу",
        "перенеси БЕБИ+ через час",
        "что у меня сегодня по задачам?",
    ]

    for text in examples:
        start = time.perf_counter()

        action = classifier.classify(
            text
        )

        elapsed = (
            time.perf_counter()
            - start
        )

        print()
        print(
            f"USER: {text}"
        )
        print(
            f"ACTION: {action}"
        )
        print(
            f"TIME: {elapsed:.3f} sec"
        )

    print()
    print("=" * 60)
    print("TEST FINISHED")
    print("=" * 60)
