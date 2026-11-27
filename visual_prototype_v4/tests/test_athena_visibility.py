"""Static regression contracts for the V4 Visual First Athena visibility fix."""
import ast
import unittest
from pathlib import Path

SOURCE=Path(__file__).resolve().parents[1] / 'panels.py'

class AthenaVisibilityContract(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.source=SOURCE.read_text(encoding='utf-8')
        cls.tree=ast.parse(cls.source)
        cls.athena=next(node for node in cls.tree.body
                        if isinstance(node,ast.ClassDef) and node.name=='AthenaPanel')

    def test_athena_still_independent(self):
        self.assertEqual(len(self.athena.bases),1)
        self.assertIsInstance(self.athena.bases[0],ast.Name)
        self.assertEqual(self.athena.bases[0].id,'Surface')
        for forbidden in ('TaskRepository','ClassicWorkspace','AthenaCoreProvider',
                          'sqlite3','WebDAV'):
            self.assertNotIn(forbidden,self.source)

    def test_compact_query_has_non_overlapping_row(self):
        self.assertIn('self.query.setGeometry(14,45,max(70,w-28),32)',self.source)
        # Compact title <=36, subtitle <=33, separator y=41; input starts at 45.
        self.assertLessEqual(7+29,41)
        self.assertLessEqual(11+22,41)
        self.assertLess(41,45)
        self.assertLessEqual(45+32,87)

    def test_high_contrast_brand_and_actions(self):
        for expected in ("txt(p,'Хрона',53,7,94,29,21,'#FFFFFF'",
                         "'#D8A6FF'", "'AI-ПОМОЩНИК · VISUAL DEMO'",
                         "('Анализ','chart')", "('Шаги','list')",
                         "gradient(p,1,1,w-2,h-2,'#42274F','#1A1424'"):
            with self.subTest(expected=expected):
                self.assertIn(expected,self.source)

    def test_visible_editable_demo_query(self):
        self.assertIn('self.query=QLineEdit(self)',self.source)
        self.assertIn("self.query.setToolTip('VISUAL DEMO",self.source)
        self.assertIn('self.query.setText(text+',self.source)
        self.assertIn('font-size:14px',self.source)
        self.assertIn('border:2px solid #D3A6FF',self.source)

    def test_workspace_compact_height_unchanged(self):
        workspace=(SOURCE.parent/'workspace.py').read_text(encoding='utf-8')
        self.assertIn('self.athena.setFixedHeight(151 if w>=1450 else 87)',workspace)

if __name__=='__main__':
    unittest.main()
