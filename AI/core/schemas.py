from __future__ import annotations

from typing import List, Optional, Any

from pydantic import BaseModel, Field


class CommandData(BaseModel):
    """
    Дополнительные данные команды Хроны.

    Этот объект содержит параметры, которые могут понадобиться
    конкретному действию.
    """

    client_name: Optional[str] = Field(default=None, description="Имя клиента / контрагента")

    task_text: Optional[str] = Field(default=None, description="Текст или описание задачи")

    date: Optional[str] = Field(default=None, description="Дата и время в ISO-формате")

    note: Optional[str] = Field(default=None, description="Текст заметки или дополнительное указание")

    artifact: Optional[str] = Field(default=None, description="Результат или путь к созданному артефакту")

    task_id: Optional[str] = Field(default=None, description="Точный ID задачи, если он известен")


class AthenaCommand(BaseModel):
    """
    Единый контракт команды Хроны.

    Любой источник команды обязан вернуть AthenaCommand:
        - rules
        - skills
        - LocalBrain
        - локальная LLM
        - Gemini
        - другие будущие провайдеры

    Executor не должен знать, откуда пришла команда.
    """

    action: str = Field(
        default="chat",
        description=(
            "Тип действия: "
            "chat, create, reschedule, add_note, merge, "
            "delete, start, success, archive, screenshot"
        )
    )

    reply_text: str = Field(
        default="",
        description="Короткий ответ Хроны пользователю"
    )

    ui_text: str = Field(
        default="",
        description="Текст для отображения в интерфейсе TaskTimer"
    )

    targets: List[str] = Field(
        default_factory=list,
        description="Список затронутых клиентов"
    )

    target_ids: List[str] = Field(
        default_factory=list,
        description="Точные ID объектов, если они известны"
    )

    data: CommandData = Field(
        default_factory=CommandData,
        description="Структурированные параметры команды"
    )

    confidence: float = Field(
        default=1.0,
        ge=0.0,
        le=1.0,
        description="Уверенность в правильности распознавания команды"
    )

    source: str = Field(
        default="local",
        description=(
            "Источник команды: "
            "rule, skill, local_brain, local_llm, gemini, system"
        )
    )

    net_status: Optional[str] = Field(
        default=None,
        description="Статус сетевого выполнения, если команда использовала сеть"
    )

    audio_path: Optional[str] = Field(
        default=None,
        description="Путь к аудиофайлу ответа, если использовался TTS"
    )

    metadata: dict[str, Any] = Field(
        default_factory=dict,
        description="Дополнительные технические данные без изменения основного контракта"
    )