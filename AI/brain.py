import os
import json
import pickle
import threading

from AI.config import AthenaConfig

class LocalBrain:
    def __init__(self):
            paths = AthenaConfig.get_brain_paths()
            self.data_file = paths["training_data"]
            self.model_file = paths["model"]
            
            self.model = None
            self.is_trained = False
            self.dataset = {}
            
            # Защита от параллельного запуска нескольких переобучений
            self._training_lock = threading.Lock() 
            
            # === ИСПРАВЛЕНИЕ: Запускаем загрузку/обучение в фоне! ===
            threading.Thread(target=self.load_brain, daemon=True).start()

    def _get_sklearn(self):
        """Ленивый импорт для ускорения запуска интерфейса"""
        from sklearn.feature_extraction.text import TfidfVectorizer
        from sklearn.neural_network import MLPClassifier
        from sklearn.pipeline import make_pipeline
        return TfidfVectorizer, MLPClassifier, make_pipeline

    def load_brain(self):
        if os.path.exists(self.model_file):
            try:
                with open(self.model_file, 'rb') as f:
                    self.model = pickle.load(f)
                self.is_trained = True
                if os.path.exists(self.data_file):
                    with open(self.data_file, 'r', encoding='utf-8') as f:
                        self.dataset = json.load(f)
                return
            except Exception as e:
                print(f"Сбой загрузки кэша мозга: {e}. Запуск обучения с нуля.")
        
        # Если кэша нет, запускаем обучение блокирующе (синхронно), 
        # потому что без модели мы не сможем отвечать на команды при старте
        self._train_task()

    def train_from_scratch(self):
        """Вызывает обучение в фоновом потоке (используется при переобучении на лету)"""
        # Если переобучение уже идет, просто выходим
        if self._training_lock.locked():
            print("[LocalBrain] Обучение уже идет, ждем завершения...")
            return
            
        # Запускаем как daemon, чтобы поток умирал при закрытии программы
        thread = threading.Thread(target=self._train_task, daemon=True)
        thread.start()

    def _train_task(self):
        """Сама тяжелая логика обучения, скрытая от интерфейса"""
        with self._training_lock:
            try:
                TfidfVectorizer, MLPClassifier, make_pipeline = self._get_sklearn()
                
                # Создаем НОВУЮ модель, чтобы старая продолжала работать, пока идет обучение
                new_model = make_pipeline(
                    TfidfVectorizer(ngram_range=(1, 2)), 
                    MLPClassifier(hidden_layer_sizes=(15,), max_iter=3000, solver='lbfgs')
                )
                
                if not os.path.exists(self.data_file):
                    self.dataset = {
                        "удали задачу": "delete",
                        "перенеси время": "reschedule",
                        "связаться с клиентом": "create",
                        "начни работу": "start",
                        "запусти таймер": "start",
                        "готово": "success",
                        "отправь в архив": "archive",
                        "сделай скриншот": "screenshot"
                    }
                    self.save_dataset()
                else:
                    with open(self.data_file, 'r', encoding='utf-8') as f:
                        self.dataset = json.load(f)

                texts = list(self.dataset.keys())
                labels = list(self.dataset.values())
                
                if len(texts) >= 3:
                    new_model.fit(texts, labels)
                    # АТОМАРНАЯ ПОДМЕНА: мгновенно заменяем старую модель на умную новую
                    self.model = new_model
                    self.is_trained = True
                    self.save_model()
                    print("[LocalBrain] Переобучение в фоне успешно завершено!")
            except Exception as e:
                print(f"[LocalBrain] Ошибка фонового обучения: {e}")

    def predict_intent(self, text):
        if not self.is_trained or self.model is None:
            return "create"
        return self.model.predict([text])[0]

    def teach(self, text, correct_intent):
        self.dataset[text] = correct_intent
        self.save_dataset()
        # Теперь интерфейс не зависнет ни на миллисекунду
        self.train_from_scratch() 

    def save_dataset(self):
        with open(self.data_file, 'w', encoding='utf-8') as f:
            json.dump(self.dataset, f, ensure_ascii=False, indent=4)
            
    def save_model(self):
        with open(self.model_file, 'wb') as f:
            pickle.dump(self.model, f)