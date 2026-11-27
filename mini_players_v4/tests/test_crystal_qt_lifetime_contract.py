"""Qt lifetime regression, including a dependency-free object-lifetime simulation."""
import gc
import importlib.util
import sys
import types
import unittest
import weakref
from pathlib import Path
from unittest.mock import patch

HERE = Path(__file__).resolve().parent


class QApplicationLifetimeContract(unittest.TestCase):
    def test_one_strong_keeper_for_multiple_qt_smoke_modules(self):
        helper = (HERE / '_qt_app_session.py').read_text(encoding='utf-8')
        self.assertIn('_APP_KEEPALIVE = None', helper)
        self.assertIn('global _APP_KEEPALIVE', helper)
        self.assertIn('return _APP_KEEPALIVE', helper)
        for filename in ('test_crystal_live_gui.py', 'test_crystal_background_gui.py'):
            with self.subTest(filename=filename):
                source = (HERE / filename).read_text(encoding='utf-8')
                self.assertIn('ensure_qt_test_application()', source)
                self.assertNotIn('QApplication.instance() or QApplication([])', source)

    def test_keeper_survives_local_reference_cleanup(self):
        # Simulate the ownership failure even on machines without Qt installed.
        class FakeApp:
            last_ref = None

            def __init__(self, _args):
                type(self).last_ref = weakref.ref(self)

            @classmethod
            def instance(cls):
                return cls.last_ref() if cls.last_ref else None

        pkg = types.ModuleType('PyQt6')
        pkg.__path__ = []
        widgets = types.ModuleType('PyQt6.QtWidgets')
        widgets.QApplication = FakeApp
        spec = importlib.util.spec_from_file_location(
            '_crystal_qt_keeper_isolated_test', HERE / '_qt_app_session.py')
        keeper = importlib.util.module_from_spec(spec)
        with patch.dict(sys.modules, {'PyQt6': pkg, 'PyQt6.QtWidgets': widgets}):
            spec.loader.exec_module(keeper)
            first = keeper.ensure_qt_test_application()
            ref = weakref.ref(first)
            del first
            gc.collect()
            self.assertIsNotNone(ref(), 'QApplication must survive between test methods')
            self.assertIs(keeper.ensure_qt_test_application(), ref())

if __name__ == '__main__':
    unittest.main()
