import os
from tabs.utils import get_app_dir

class AthenaConfig:
    """Централизованное управление путями для Хроны"""
    
    @staticmethod
    def get_athena_dir():
        return get_app_dir()
    
    @staticmethod
    def get_brain_paths():
        athena_dir = AthenaConfig.get_athena_dir()
        return {
            "training_data": os.path.join(athena_dir, "athena_training.json"),
            "model": os.path.join(athena_dir, "athena_brain.pkl")
        }
    
    @staticmethod
    def get_chat_paths():
        athena_dir = AthenaConfig.get_athena_dir()
        return {
            "history": os.path.join(athena_dir, "athena_chat.json"),
            "config": os.path.join(athena_dir, "athena_config.json")
        }