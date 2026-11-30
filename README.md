<div align="center">
  <img src="assets/TaskTimer.png" alt="TaskTimer" width="96" />
  <h1>TaskTimer 4.0</h1>
  <p><strong>Твоё время. Твои задачи. Твой контроль.</strong></p>
  <p>TOMNY LABS · Windows x64</p>
  <a href="https://github.com/mrTomny/TaskTimer/releases"><img alt="Releases" src="https://img.shields.io/badge/Скачать-GitHub%20Releases-496c90" /></a>
  <a href="LICENSE"><img alt="GPL-3.0-only" src="https://img.shields.io/badge/License-GPL--3.0--only-blue" /></a>
  <p><strong>Русский</strong> · <a href="README_EN.md">English</a></p>
</div>

TaskTimer — приложение для Windows, объединяющее управление задачами, таймеры, напоминания и личные заметки. Разрабатывается TOMNY LABS.

[Релиз 4.0](https://github.com/mrTomny/TaskTimer/releases/tag/v4.0) · [Обсуждения](https://github.com/mrTomny/TaskTimer/discussions) · [Сообщить об ошибке](https://github.com/mrTomny/TaskTimer/issues)

> **Статус 4.0:** установщик размещён на странице релиза. Основная ветка `main` содержит актуальные исходники и документацию 4.0, но отличается от тега `v4.0`. Соответствие опубликованного установщика конкретной ревизии исходников и завершение лицензионной проверки требуют отдельного подтверждения. См. [порядок подготовки выпуска](docs/BUILD_LICENSING.md).

## Возможности

- Задачи, сроки, таймеры, приоритеты и чек-листы.
- Календарь, архив, аналитика, шаблоны и заметки.
- Отмена и повтор поддерживаемых действий, локальное хранение и резервное копирование.
- Crystal — компактный мини-плеер для управления рабочими задачами.
- Хрона (Chrona) — встроенная помощница, сводка задач, напоминания и диалог с локальной моделью при её настройке.

## История проекта

Первая тестовая версия TaskTimer появилась 22 июля 2026 года. Приложение создавалось для собственной повседневной работы автора: объединить задачи, напоминания, таймеры и заметки в одном инструменте. С 14 августа 2026 года TaskTimer используется автором в ежедневной работе. Из этого проекта вырос интерес к созданию самостоятельных приложений, ИИ-помощников и браузера.

## Для кого

Для специалистов сопровождения, инженеров, фрилансеров и всех, кто ведёт несколько задач одновременно. Основные функции работают локально, без обязательной облачной подписки.

## Установка

На [странице релиза 4.0](https://github.com/mrTomny/TaskTimer/releases/tag/v4.0) размещён `TaskTimer_4.0_Setup.exe`. Перед установкой проверьте статус выпуска, а при обновлении с предыдущей версии создайте резервную копию данных. Готовая программа не требует отдельной установки Python. Исходники в этой ветке не следует автоматически считать соответствующими опубликованному бинарнику.

## Запуск из исходников

Требуется Windows и Python 3.12 x64. В текущей версии имя каталога исходников **TaskTimer-4-DEV** обязательно: это часть проверок изоляции DEV/TEST. Обычный каталог GitHub `TaskTimer` или `TaskTimer-main` необходимо переименовать либо указать имя при клонировании:

```powershell
git clone --branch main https://github.com/mrTomny/TaskTimer.git TaskTimer-4-DEV
Set-Location TaskTimer-4-DEV
```

Команда получает актуальные исходники 4.0 из основной ветки `main`. Ветка `release/4.0` сохранена для совместимости со старыми ссылками; прежняя история Git доступна.

Подготовьте окружение (подставьте фактический путь к Python 3.12 x64):

```powershell
powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\prepare_environment.ps1 -PythonExe "C:\path\to\python.exe"
```

Первый ручной запуск рекомендуется выполнять с изолированным профилем `run.bat --test`. Обычный `run.bat` использует рабочий профиль `%APPDATA%\TaskTimer`; если на ПК уже установлен TaskTimer, это могут быть те же пользовательские данные. Не используйте рабочую базу для экспериментов.

## Проверка и сборка

```powershell
& .\.venv-v4\Scripts\python.exe -B tools\run_checks.py --report reports\source-tests.json
& .\.venv-v4\Scripts\python.exe -B tools\gui_smoke.py --quick
& .\.venv-v4\Scripts\python.exe -B tools\gui_smoke.py --quick --work-profile
powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\build_windows_v4.ps1
```

Для создания установщика передайте скрипту сборки `-BuildInstaller -IsccExe "C:\path\to\ISCC.exe"` (требуется Inno Setup). EXE и библиотеки находятся в `dist\v4\TaskTimer`, установщик — в `dist\v4-installer`.

## Дополнительные компоненты

Локальные модели, нативный сервер ИИ, личные настройки, OAuth-конфигурации и секреты не входят в репозиторий. Для диалога Хроны с локальной языковой моделью необходим совместимый `runtime\llama-server.exe` с библиотеками либо доступный в системе `llama-server`, а также модель. Модель можно загрузить из интерфейса после подтверждения. Сводка задач доступна без языковой модели. Сборка из исходников без нативного runtime не равнозначна готовому релизу с этим компонентом.

Для облачных функций требуется отдельная авторизация. Модули Google Drive требуют дополнительных Google Python-библиотек и собственной OAuth-конфигурации; их работа из чистого checkout не подтверждена. Не публикуйте личные токены и пользовательские базы.

## Разработка

Внутренние имена `athena_*` сохранены для совместимости с данными и настройками. Подробнее: [заметки для разработчиков](README_V4_DEV.md), [изменения версии 4.0](CHANGELOG_V4.md), [контракт Undo/Redo](UNDO_REDO_CONTRACT.md).

## Документация и помощь

[Руководство пользователя](USER_MANUAL.md) · [Поддержка](SUPPORT.md) · [История изменений](CHANGELOG.md) · [Участие в разработке](CONTRIBUTING.md) · [Безопасность](SECURITY.md)

В [Discussions](https://github.com/mrTomny/TaskTimer/discussions) можно обсудить программу, поделиться опытом и предложить улучшения. Для воспроизводимых ошибок используйте [Issues](https://github.com/mrTomny/TaskTimer/issues).

## Лицензия и поддержка проекта

Собственный код Python-версии TaskTimer 4.0 предоставляется на условиях [GNU GPL v3 only](LICENSE). Сторонние компоненты сохраняют собственные лицензии; см. [уведомления](THIRD_PARTY_NOTICES.md) и [авторские права](COPYRIGHT.md). GPL разрешает коммерческое использование и распространение. Будущие версии продукта могут иметь другие лицензии при наличии необходимых прав; это не ограничивает уже полученные GPL-права.

[Поддержать автора через ЮMoney](https://yoomoney.ru/fundraise/1J6VD9DG74P.260723) · [Платная помощь и индивидуальная настройка](SUPPORT.md)

TOMNY LABS


## Build licensing / Лицензии сборки

See [Build licensing](docs/BUILD_LICENSING.md) and [Chrona model notices](docs/CHRONA_MODELS.md). Local test builds may report `REVIEW_REQUIRED`; public distribution requires completed review and corresponding source.
