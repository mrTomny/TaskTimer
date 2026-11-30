"""Host-owned background settings operations survive category changes."""
from PyQt6.QtCore import QObject,QThread,QEvent,pyqtSignal


class CancelledOperation(RuntimeError):pass


class SettingsWorker(QThread):
    done=pyqtSignal(object)
    failed=pyqtSignal(str)
    progress=pyqtSignal(str)
    def __init__(self,host,operation):
        super().__init__(host);self.operation=operation
    def check_cancel(self):
        if self.isInterruptionRequested():raise CancelledOperation()
    def run(self):
        try:self.done.emit(self.operation(self))
        except CancelledOperation:self.failed.emit('Операция отменена.')
        except Exception as exc:self.failed.emit('Операция не выполнена ('+type(exc).__name__+').')


class SettingsJobs(QObject):
    changed=pyqtSignal()
    def __init__(self,host):
        super().__init__(host);self.host=host;self.workers={};self.status={};self.results={}
        host.installEventFilter(self)
    def start(self,key,operation):
        if key in self.workers:return False
        worker=SettingsWorker(self.host,operation);self.workers[key]=worker
        self.status[key]='Выполняется…';self.results.pop(key,None)
        def progress(text):self.status[key]=text;self.changed.emit()
        def done(value):self.results[key]=value;self.status[key]='Готово';self.changed.emit()
        worker.progress.connect(progress);worker.done.connect(done);worker.failed.connect(progress)
        def release():self.workers.pop(key,None);worker.deleteLater();self.changed.emit()
        worker.finished.connect(release);worker.start();self.changed.emit();return True
    def cancel(self,key):
        worker=self.workers.get(key)
        if worker:worker.requestInterruption();self.status[key]='Отмена запрошена; ожидается завершение операции.';self.changed.emit()
    def eventFilter(self,obj,event):
        if obj is self.host and event.type()==QEvent.Type.Close and self.workers:
            for key in list(self.workers):self.cancel(key)
            event.ignore();return True
        return False


def settings_jobs(host):
    value=getattr(host,'_v4_settings_jobs',None)
    if value is None:value=SettingsJobs(host);host._v4_settings_jobs=value
    return value
