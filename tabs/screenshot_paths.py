"""Explicit screenshot-folder choice without access to the working profile."""
import os
from pathlib import Path


def validate_screenshot_folder(folder,profile):
    if not isinstance(folder,str) or not folder.strip():raise ValueError('Выбери существующую папку')
    candidate=Path(folder).resolve();profile=Path(profile).resolve()
    if not candidate.is_dir():raise ValueError('Папка не существует')
    # A profile root/ancestor is not a suitable attachment directory.
    if candidate==profile or candidate in profile.parents:raise ValueError('Выбери отдельную папку скриншотов')
    appdata=os.environ.get('APPDATA')
    if appdata:
        production=(Path(appdata)/'TaskTimer').resolve()
        if profile!=production and (candidate==production or production in candidate.parents):raise ValueError('Рабочий профиль TaskTimer выбирать нельзя')
    return str(candidate)
