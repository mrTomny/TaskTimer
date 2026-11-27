"""Explicit model installation offered and confirmed inside Athena's shared chat."""

OFFER='Скачать локальную модель'
CONFIRM='Подтверждаю загрузку модели'
DECLINE='Не скачивать модель'
CANCEL='Отменить загрузку модели'
COMMANDS={OFFER,CONFIRM,DECLINE,CANCEL}


class ModelDialogueSetup:
    def __init__(self,bridge):
        from .settings_jobs import settings_jobs
        from tabs.services import ModelDownloadService
        self.service_class=ModelDownloadService
        self.bridge=bridge;self.pending=None;self.jobs=settings_jobs(bridge.host)
        self.jobs.changed.connect(self.changed);self.active=False
    def selected(self):
        from .settings_live_access import read_test_settings
        profile=read_test_settings(self.bridge.host).get('athena_local_profile','full')
        if profile not in self.service_class.MODELS:raise ValueError('Unknown model')
        return profile
    def hint(self):
        profile=self.selected();service=self.service_class(self.bridge.host.app_dir)
        if 'athena_model' in self.jobs.workers:
            return self.jobs.status['athena_model'],[CANCEL]
        if self.pending:
            return ('Предлагаю скачать '+self.service_class.MODELS[self.pending]['filename']+
                    ' с Hugging Face. Файл занимает сотни мегабайт или больше гигабайта. '
                    'Проверю контрольную сумму. Начать загрузку?'),[CONFIRM,DECLINE]
        if not service.is_model_installed(profile):
            return ('Модель для диалога ещё не установлена. Предлагаю скачать её. '
                    'Сводка задач доступна без модели.'),[OFFER]
        from AI.core.local_classifier import LlamaServerManager
        try:LlamaServerManager._find_executable()
        except FileNotFoundError:return 'Файл модели найден. Для ответов ещё нужен runtime/llama-server.exe.',[]
        return '',[]
    def handle(self,value):
        bridge=self.bridge;profile=self.selected();service=self.service_class(bridge.host.app_dir)
        bridge._append('user',value)
        if value==CANCEL:
            self.jobs.cancel('athena_model');message='Отменяю загрузку. Дождись завершения текущего сетевого чтения.'
        elif value==DECLINE:
            self.pending=None;message='Хорошо, скачивать не буду. Сводка задач доступна без модели.'
        elif value==OFFER:
            if service.is_model_installed(profile):message='Файл выбранной модели уже есть. Можно продолжить диалог.'
            else:self.pending=profile;message=self.hint()[0]
        elif self.pending is None:
            message='Сначала выбери «Скачать локальную модель», чтобы увидеть предложение и подтвердить его.'
        elif profile!=self.pending:
            self.pending=None;message='Выбранная модель изменилась. Покажу новое предложение перед загрузкой.'
        else:
            self.pending=None
            def operation(worker):
                worker.check_cancel()
                def progress(done,total):
                    worker.check_cancel()
                    worker.progress.emit(f'Загружено {done//1048576} МБ'+(f' из {total//1048576} МБ' if total else ''))
                path=service.download_model(profile,progress_callback=progress)
                from .model_setup_ui import verify_model
                verify_model(path,service.MODELS[profile]['sha256'],worker)
                from AI.core.local_classifier import LlamaServerManager
                try:LlamaServerManager._find_executable()
                except FileNotFoundError:return 'Модель загружена и проверена. Для ответов ещё нужен runtime/llama-server.exe.'
                return 'Модель загружена и проверена. Теперь можешь задать мне вопрос.'
            self.active=True
            self.jobs.start('athena_model',operation)
            bridge.busy=True;bridge.busy_changed.emit()
            message='Начинаю подтверждённую загрузку. Здесь появится прогресс; загрузку можно отменить.'
        bridge._append('athena',message)
        return True
    def changed(self):
        if self.active and 'athena_model' not in self.jobs.workers:
            self.active=False;self.bridge.busy=False
            message=str(self.jobs.results.get('athena_model',self.jobs.status.get('athena_model','Загрузка завершена.')))
            try:self.bridge._append('athena',message)
            except (OSError,ValueError,RuntimeError):self.bridge.last_error='Не удалось записать результат загрузки в историю.'
        self.bridge.history_changed.emit();self.bridge.busy_changed.emit()
