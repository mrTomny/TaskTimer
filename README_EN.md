# TaskTimer 4.0 — TOMNY LABS

![TaskTimer](assets/TaskTimer.png)

[Русский](README.md) · **English** · [Downloads](https://github.com/mrTomny/TaskTimer/releases)

TaskTimer is a local-first Windows desktop application for tasks, timers, reminders and personal notes. It is designed for engineers, support specialists and freelancers.

- Tasks, deadlines, priorities, checklists and timers.
- Calendar, archive, analytics, templates and notes.
- Undo/redo for supported operations, local storage and backups.
- Crystal compact task mini-player.
- Chrona assistant: task summaries, reminders and optional local language model conversation.

> **4.0 status:** the installer is listed on the [4.0 release page](https://github.com/mrTomny/TaskTimer/releases/tag/v4.0). The default `main` branch contains the current 4.0 source and differs from the `v4.0` tag. The exact corresponding source revision and completion of the licensing review require separate confirmation. See [build licensing](docs/BUILD_LICENSING.md).

## Install

The [4.0 release page](https://github.com/mrTomny/TaskTimer/releases/tag/v4.0) lists `TaskTimer_4.0_Setup.exe`. Check the release status and back up existing data before updating. The installed program does not require a separate Python installation. Do not assume the current branch is the exact corresponding source for the published binary.

## Build from source

Windows and Python 3.12 x64 are required. Clone into the **TaskTimer-4-DEV** directory; the current DEV/TEST isolation checks require that name. Use `git clone --branch main https://github.com/mrTomny/TaskTimer.git TaskTimer-4-DEV` to obtain the current 4.0 source. The `release/4.0` branch is retained for existing links; previous Git history remains accessible. See the [Russian README](README.md#запуск-из-исходников) for environment setup, test commands and build instructions. Start with `run.bat --test` to isolate test data; regular mode uses `%APPDATA%\TaskTimer` and may access an existing installation's data.

Native AI runtime, model files, OAuth credentials and user data are excluded. Cloud features need separate configuration. The source-only build is not necessarily identical to the official installer.

## License

TaskTimer 4.0 Python project code: [GPL-3.0-only](LICENSE). Third-party components retain their licenses. See [third-party notices](THIRD_PARTY_NOTICES.md), [copyright](COPYRIGHT.md) and [contributing](CONTRIBUTING.md).

[Community discussions](https://github.com/mrTomny/TaskTimer/discussions) · [Report an issue](https://github.com/mrTomny/TaskTimer/issues) · [Support](SUPPORT.md) · [Changelog](CHANGELOG.md)

If TaskTimer is useful to you, you can star the repository or [support development via YuMoney](https://yoomoney.ru/fundraise/1J6VD9DG74P.260723).


## Build licensing / Лицензии сборки

See [Build licensing](docs/BUILD_LICENSING.md) and [Chrona model notices](docs/CHRONA_MODELS.md). Local test builds may report `REVIEW_REQUIRED`; public distribution requires completed review and corresponding source.
