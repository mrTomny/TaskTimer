"""Actionable local-model errors; never expose response bodies or prompts."""
from urllib.error import HTTPError,URLError

def describe_model_error(exc):
    if isinstance(exc,HTTPError):
        reason={400:'Сервер отклонил параметры запроса.',401:'Сервер требует авторизацию.',403:'Сервер запретил доступ.',404:'Не найден API или выбранная модель.',429:'Сервер занят, повторите запрос позже.',500:'Ошибка локального сервера модели.',503:'Модель ещё загружается или сервер не готов.'}.get(exc.code,'Ошибка локального сервера.')
        return f'HTTP {exc.code}: {reason} Проверьте состояние модели в диалоге Хроны и повторите запрос.'
    if isinstance(exc,(URLError,ConnectionError)):return 'Нет соединения с локальным сервером. Проверьте запуск и состояние модели в диалоге Хроны.'
    if isinstance(exc,TimeoutError):return 'Модель не ответила вовремя. Повторите запрос после завершения загрузки модели.'
    if isinstance(exc,RuntimeError):return str(exc)[:500]
    return 'Не удалось получить ответ ('+type(exc).__name__+'). Проверьте состояние модели в диалоге Хроны.'
