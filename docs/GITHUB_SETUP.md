# Настройки официального репозитория

Репозиторий: `mrTomny/TaskTimer`. Ветка подготовки: `release/4.0`. Основная ветка: `main`.

## About

Описание (предложение):

> TaskTimer — local-first Windows workspace for tasks, deadlines, reminders and productivity. By TOMNY LABS.

Topics: `windows`, `productivity`, `task-manager`, `time-management`, `desktop-app`, `python`, `pyqt6`, `local-first`, `reminders`, `open-source`.

Website: оставить пустым до появления отдельной страницы продукта. Не указывать несуществующие ссылки.

## Оформление и настройки (выполняются владельцем в GitHub)

- About: описание и topics.
- Settings → General → Features: Issues; Discussions при готовности модерировать.
- Settings → Security: private vulnerability reporting, если доступно; при наличии прав включить доступные проверки секретов.
- Settings → General → Social preview: актуальное фирменное изображение, только при подтверждённых правах на него.
- После проверки ветки открыть pull request `release/4.0` → `main`. Не делать force push и не менять историю.
- При наличии прежних полезных публичных документов сохранить их отдельно или актуализировать. Git-история предыдущих версий остаётся доступной.
- Releases: создать черновик релиза после проверки `RELEASE_CHECKLIST.md`, приложить фактический установщик, соответствующие исходники и уведомления, SHA-256. Не назначать Latest заранее.

## Будущая C#-версия

Создавать закрытый репозиторий для нового поколения продукта после выбора стека и проверки лицензий. Не переносить чужие GPL-вклады в закрытую версию без отдельного разрешения. Не заменять ранее опубликованные GPL-условия задним числом.
