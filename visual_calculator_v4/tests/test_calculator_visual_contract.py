"""Static and pure local math tests. Real Windows PyQt6 visual rendering separate."""
import ast
from decimal import Decimal
from pathlib import Path
import unittest
import sys

PKG = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PKG.parent))
from visual_calculator_v4.demo_model import calculate, format_result, DemoExpressionError, DEMO_HISTORY


class CalculatorVisualContract(unittest.TestCase):
    def test_python_compiles(self):
        for p in PKG.glob('*.py'):
            compile(p.read_text(encoding='utf-8'), str(p), 'exec')

    def test_preserve_four_by_four_layout(self):
        text = (PKG / 'window.py').read_text(encoding='utf-8')
        for row in ("('7', '8', '9', '÷')", "('4', '5', '6', '×')",
                    "('1', '2', '3', '−')", "('C', '0', '=', '+')"):
            self.assertIn(row, text)

    def test_one_standalone_window(self):
        tree = ast.parse((PKG / 'window.py').read_text(encoding='utf-8'))
        self.assertIn('CalculatorVisualPreview', {n.name for n in tree.body if isinstance(n, ast.ClassDef)})

    def test_approved_logo(self):
        text = (PKG / 'window.py').read_text(encoding='utf-8')
        self.assertIn('visual_prototype_v4', text)
        self.assertIn('approved_mark.png', text)

    def test_original_palette(self):
        text = (PKG / 'theme.py').read_text(encoding='utf-8')
        self.assertIn('#0B0D12', text)
        self.assertIn('#E69B64', text)

    def test_no_real_user_data(self):
        text = '\n'.join(p.read_text(encoding='utf-8') for p in PKG.glob('*.py'))
        for blocked in ('from tabs.', 'from TaskTimer', 'from unified_v4', 'sqlite3',
                        'requests', 'urllib', 'subprocess', 'open(', 'clipboard()',
                        'webbrowser', 'QSettings', 'os.environ', 'eval('):
            self.assertNotIn(blocked, text)

    def test_demo_history(self):
        self.assertEqual(len(DEMO_HISTORY), 2)
        self.assertIn(('1250 + 480', '1 730'), DEMO_HISTORY)

    def test_addition(self):
        self.assertEqual(calculate('1250+480'), Decimal(1730))

    def test_subtraction(self):
        self.assertEqual(calculate('100−70'), Decimal(30))

    def test_multiplication(self):
        self.assertEqual(calculate('60×2'), Decimal(120))

    def test_division(self):
        self.assertEqual(calculate('22÷2'), Decimal(11))

    def test_comma_decimal(self):
        self.assertEqual(calculate('1,5+2,25'), Decimal('3.75'))

    def test_negative(self):
        self.assertEqual(calculate('-(5-7)'), Decimal(2))

    def test_format_thousands(self):
        self.assertEqual(format_result(Decimal('1730.50')), '1 730,5')

    def test_divide_by_zero_rejected(self):
        with self.assertRaises(DemoExpressionError):
            calculate('8/0')

    def test_code_execution_rejected(self):
        with self.assertRaises(DemoExpressionError):
            calculate('foo(1)')

    def test_power_rejected(self):
        with self.assertRaises(DemoExpressionError):
            calculate('2**10')

    def test_reject_large_expression(self):
        with self.assertRaises(DemoExpressionError):
            calculate('1'*81)

    def test_numeric_upper_bound(self):
        with self.assertRaises(DemoExpressionError):
            calculate('999999999999*10')

    def test_pure_launcher(self):
        text = (PKG / 'launcher.py').read_text(encoding='utf-8')
        self.assertIn('CalculatorVisualPreview()', text)
        self.assertNotIn('TaskTimer.py', text)

    def test_history_no_external_links(self):
        text = (PKG / 'window.py').read_text(encoding='utf-8')
        self.assertIn('setOpenExternalLinks(False)', text)

    def test_compatibility_copy(self):
        # Keyboard input is deliberately limited to demo model; no persistent app logic changes.
        text = (PKG / 'window.py').read_text(encoding='utf-8')
        self.assertIn('self.expression.returnPressed.connect(self.evaluate)', text)


if __name__ == '__main__':
    unittest.main()
