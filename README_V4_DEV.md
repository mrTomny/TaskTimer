# TaskTimer 4.0 DEV — самостоятельный интерфейс

Статус исходной рабочей сборки: 23 группы автоматических тестов, GUI TEST и WORK успешно пройдены на Windows. Повторная сборка из публичного checkout и независимая проверка чистой Windows не подтверждены.

Единственная штатная точка входа: `run_tasktimer_v4.py` (`run.bat`), или `python -m unified_v4.launcher`. Исходный корень по действующему контракту называется `TaskTimer-4-DEV`. Рабочий профиль по умолчанию `%APPDATA%/TaskTimer`; `--test` выбирает `%APPDATA%/TaskTimer_TestSandbox`. Для проверки используйте синтетический APPDATA, не рабочие данные.

`unified_v4/host.py` содержит перенесённый хост сервисов и жизненного цикла; `unified_v4/resources.py` — разрешение путей. Classic, Modern, Dashboard и ранний workspace исключены. `tabs` и `AI` сохраняются как действующие сервисы и компоненты. Исторические документы и отчёты не являются подтверждением актуальной сборки.

Проверка: `.venv-v4/Scripts/python.exe -B tools/run_checks.py --report reports/test_results.json`, затем `tools/gui_smoke.py --quick` и `tools/gui_smoke.py --quick --work-profile` тем же интерпретатором. Подготовка окружения: `prepare_environment.ps1`, сборка: `build_windows_v4.ps1`, `build.bat`. Чистая Windows VM обязательна для заявления о переносимости.

Не включайте личные данные и секреты в Git; локальные runtime, зависимости и настройки не входят в патч очистки.

## Имя ассистента

Хрона (Chrona) — актуальное имя встроенного ассистента TaskTimer 4.0. Старые имена принимаются в локальных командах напоминаний, справки и отмены. Внутренние роли `athena`, ключи настроек, каталоги истории и схема БД сохраняются; миграция данных не требуется. Исходные утверждённые PNG остаются неизменными, подписи мини-плеера отрисовываются поверх них.


## Build licensing / Лицензии сборки

See [Build licensing](docs/BUILD_LICENSING.md) and [Chrona model notices](docs/CHRONA_MODELS.md). Local test builds may report `REVIEW_REQUIRED`; public distribution requires completed review and corresponding source.
