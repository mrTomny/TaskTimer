"""Static contracts for approved compact V4 typography. No PyQt6 required."""
import ast
from pathlib import Path
import unittest

ROOT=Path(__file__).resolve().parents[1]
PANEL=ROOT / 'panels.py'
TOKENS=ROOT / 'design_tokens.py'

class TypographyRefinementTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.panel=PANEL.read_text(encoding='utf-8')
        cls.tokens=TOKENS.read_text(encoding='utf-8')
        cls.tree=ast.parse(cls.tokens)
        typography=next(node for node in cls.tree.body if isinstance(node,ast.ClassDef) and node.name=='Typography')
        cls.typography={node.target.id:ast.literal_eval(node.value)
                        for node in typography.body
                        if isinstance(node,ast.AnnAssign) and isinstance(node.target,ast.Name)}

    def test_smaller_headings_without_tiny_labels(self):
        t=self.typography
        self.assertEqual((t['sidebar_heading'],t['section_heading'],t['inspector_heading']),(21,18,15))
        self.assertEqual((t['active_title_compact'],t['active_title_wide']),(19,23))
        self.assertEqual(t['card_title_dense'],13)
        self.assertGreaterEqual(t['metadata'],11)

    def test_legible_notes_and_athena_are_preserved(self):
        self.assertEqual(self.typography['notes_body'],15)
        self.assertEqual(self.typography['athena_compact'],21)
        self.assertIn('font-size:15px',self.panel)
        self.assertIn("txt(p,'Хрона',53,7,94,29,21,'#FFFFFF'",self.panel)
        self.assertIn('self.query.setGeometry(14,45,max(70,w-28),32)',self.panel)

    def test_component_sizes_use_tokens(self):
        for name in ('sidebar_heading','section_heading','inspector_heading','active_title_compact',
                     'active_title_wide','card_title_compact','card_title_wide','action_compact','action_wide'):
            with self.subTest(name=name):self.assertIn('T.'+name,self.panel)

    def test_composition_geometry_unchanged(self):
        workspace=(ROOT/'workspace.py').read_text(encoding='utf-8')
        self.assertIn('self.resize(1100,720)',workspace)
        self.assertIn('self.resize(1672,941)',workspace)
        self.assertIn('self.athena.setFixedHeight(151 if w>=1450 else 87)',workspace)
        self.assertIn('self.text.setGeometry(13,52,max(1,self.width()-26),max(1,self.height()-65))',self.panel)

    def test_independent_visual_demo(self):
        for s in (self.panel,self.tokens):
            for forbidden in ('ClassicWorkspace','Classic4Preview','sqlite3.connect','TaskRepository'):
                self.assertNotIn(forbidden,s)
        ast.parse(self.panel)

    def test_previous_athena_effects_untouched(self):
        for line in ("gradient(p,1,1,w-2,h-2,'#42274F','#1A1424'",
                     "'AI-ПОМОЩНИК · VISUAL DEMO'",
                     'border:2px solid #D3A6FF'):
            self.assertIn(line,self.panel)

if __name__=='__main__':unittest.main()
