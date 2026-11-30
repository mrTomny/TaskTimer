import pyttsx3
import re
import queue
from PyQt6.QtCore import QThread

class TTSManager(QThread):
    """Глобальный менеджер озвучки (Singleton). Работает в одном защищенном потоке."""
    _instance = None

    @classmethod
    def get_instance(cls):
        if cls._instance is None:
            cls._instance = cls()
            cls._instance.start() # Запускаем фоновый поток при первом обращении
        return cls._instance

    def __init__(self):
        super().__init__()
        self.q = queue.Queue()

    def run(self):
        # Регистрируем поток для работы со звуком (COM-объекты Windows)
        try:
            import pythoncom
            pythoncom.CoInitialize()
        except ImportError:
            pass 

        while True:
            text = self.q.get()
            if text is None: 
                break 
                
            try:
                # 1. Инициализируем движок ЗАНОВО для каждой фразы
                engine = pyttsx3.init()
                engine.setProperty('rate', 200) # Бодрая скорость речи
                
                # 2. Озвучиваем
                engine.say(text)
                engine.runAndWait()
                
                # 3. ПРИНУДИТЕЛЬНО удаляем объект, чтобы освободить аудиоканал Windows
                del engine
                
            except Exception as e:
                print(f"[Голос] Ошибка воспроизведения: {e}")
            
            self.q.task_done()
            
        try:
            import pythoncom
            pythoncom.CoUninitialize()
        except:
            pass

    def say(self, text):
        """Функция принимает текст, чистит его от мусора и кидает в очередь"""
        # Очищаем от HTML (цветов) и системных меток (типа [СОЗДАНИЕ])
        clean_text = re.sub(r'<[^>]+>', '', text)
        clean_text = re.sub(r'\[.*?\]:', '', clean_text)
        clean_text = clean_text.replace("Афина:", "").replace("Эйра:", "").replace("Хрона:", "").strip()
        
        if clean_text:
            self.q.put(clean_text)

def speak_text(text):
    """Удобная функция-обертка для вызова из других файлов"""
    TTSManager.get_instance().say(text)
