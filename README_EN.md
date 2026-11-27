# TaskTimer 4.0 — TOMNY LABS

![TaskTimer](assets/TaskTimer.png)

[Русский](README.md) · **English** · [Downloads](https://github.com/mrTomny/TaskTimer/releases)

TaskTimer is a local-first Windows desktop application for tasks, timers, reminders and personal notes. It is designed for engineers, support specialists and freelancers.

- Tasks, deadlines, priorities, checklists and timers.
- Calendar, archive, analytics, templates and notes.
- Undo/redo for supported operations, local storage and backups.
- Crystal compact task mini-player.
- Chrona assistant: task summaries, reminders and optional local language model conversation.

> **4.0 status:** public release preparation. Until the 4.0 installer is published, Releases may contain the previous version.

## Install

Use the official installer from GitHub Releases once 4.0 is published. The installed program does not require a separate Python installation. Check the release version before downloading.

## Build from source

Windows and Python 3.12 x64 are required. Clone into the **TaskTimer-4-DEV** directory; the current DEV/TEST isolation checks require that name. On the release preparation branch, use `git clone --branch release/4.0 https://github.com/mrTomny/TaskTimer.git TaskTimer-4-DEV` (after the branch is uploaded). Once 4.0 is merged into main, omit `--branch release/4.0`. See the [Russian README](README.md#запуск-из-исходников) for environment setup, test commands and build instructions. Start with `run.bat --test` to isolate test data; regular mode uses `%APPDATA%\TaskTimer` and may access an existing installation's data.

Native AI runtime, model files, OAuth credentials and user data are excluded. Cloud features need separate configuration. The source-only build is not necessarily identical to the official installer.

## License

TaskTimer 4.0 Python project code: [GPL-3.0-only](LICENSE). Third-party components retain their licenses. See [third-party notices](THIRD_PARTY_NOTICES.md), [copyright](COPYRIGHT.md) and [contributing](CONTRIBUTING.md).

[Report an issue](https://github.com/mrTomny/TaskTimer/issues) · [Support](SUPPORT.md) · [Changelog](CHANGELOG.md)


## Build licensing / Лицензии сборки

See [Build licensing](docs/BUILD_LICENSING.md) and [Chrona model notices](docs/CHRONA_MODELS.md). Local test builds may report `REVIEW_REQUIRED`; public distribution requires completed review and corresponding source.
