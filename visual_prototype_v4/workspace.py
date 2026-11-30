"""TaskTimer 4.0 Visual First — independently created Qt workspace.

No dependencies on TaskTimer.py, Classic, DB modules, timers, notification
schedulers, cloud services or assistant runtimes. All information is DEMO.
"""
from pathlib import Path
from PyQt6.QtCore import Qt
from PyQt6.QtGui import QIcon, QKeySequence, QShortcut, QPainter
from PyQt6.QtWidgets import (QWidget, QApplication, QVBoxLayout, QHBoxLayout,
                             QSizeGrip)
from .panels import (TopBar,NavigationRail,TaskSidebar,TaskHeader,
                     NotesPanel,InspectorPanel,AthenaPanel,ActionsBar,ASSETS)
from .design_tokens import C
from .paintkit import rect, color

class NewVisualWorkspaceV4(QWidget):
    def __init__(self,screen_size='compact'):
        super().__init__()
        self.setWindowTitle('TaskTimer 4.0 — VISUAL DEMO')
        self.setWindowIcon(QIcon(str(ASSETS/'approved_mark.png')))
        self.setWindowFlags(Qt.WindowType.Window | Qt.WindowType.FramelessWindowHint)
        self.setMinimumSize(880,620)
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground,False)
        self.setStyleSheet('background: transparent;')
        self.current_task=0
        self.inspector_requested=True
        self.top=TopBar(self)
        self.rail=NavigationRail(self)
        self.sidebar=TaskSidebar(self)
        self.header=TaskHeader(self)
        self.notes=NotesPanel(self)
        self.inspector=InspectorPanel(self)
        self.athena=AthenaPanel(self)
        self.actions=ActionsBar(self)
        self.layout_root=QVBoxLayout(self)
        self.layout_root.setContentsMargins(5,5,5,5)
        self.layout_root.setSpacing(6)
        self.layout_root.addWidget(self.top)
        self.layout_main=QHBoxLayout()
        self.layout_main.setContentsMargins(6,0,6,0)
        self.layout_main.setSpacing(8)
        self.layout_main.addWidget(self.rail)
        self.layout_main.addWidget(self.sidebar)
        self.layout_right=QVBoxLayout()
        self.layout_right.setContentsMargins(0,0,0,0)
        self.layout_right.setSpacing(8)
        self.layout_right.addWidget(self.header)
        self.body=QHBoxLayout()
        self.body.setContentsMargins(0,0,0,0)
        self.body.setSpacing(8)
        self.body.addWidget(self.notes,5)
        self.body.addWidget(self.inspector,4)
        self.layout_right.addLayout(self.body,1)
        self.layout_right.addWidget(self.athena)
        self.layout_right.addWidget(self.actions)
        self.layout_main.addLayout(self.layout_right,1)
        self.layout_root.addLayout(self.layout_main,1)
        self.resize_grip=QSizeGrip(self)
        self.resize_grip.setStyleSheet('background:transparent;')
        self.resize_grip.setFixedSize(18,18)
        self._setup_shortcuts()
        if screen_size=='wide':self.resize(1672,941)
        else:self.resize(1100,720)
        self.select_task(0)
        self.adjust_geometry()

    def _setup_shortcuts(self):
        for key,callback in [('Ctrl+1',lambda:self.set_mode('compact')),
                             ('Ctrl+2',lambda:self.set_mode('wide')),
                             ('Ctrl+I',self.toggle_inspector),
                             ('F11',self.toggle_maximize)]:
            shortcut=QShortcut(QKeySequence(key),self)
            shortcut.activated.connect(callback)

    def set_mode(self,mode):
        self.showNormal()
        if mode=='wide':self.resize(1672,941)
        else:self.resize(1100,720)
        self.adjust_geometry()

    def toggle_maximize(self):
        self.showNormal() if self.isMaximized() else self.showMaximized()

    def select_task(self,index):
        self.current_task=index
        self.sidebar.current=index;self.sidebar.update()
        self.header.current=index;self.header.update()
        self.inspector.set_task(index)
        self.notes.set_task(index)

    def toggle_inspector(self):
        self.inspector_requested=not self.inspector_requested
        self.adjust_geometry()

    def resizeEvent(self,event):
        super().resizeEvent(event)
        if hasattr(self,'inspector'):
            self.adjust_geometry()
        if hasattr(self,'resize_grip'):
            self.resize_grip.move(self.width()-21,self.height()-21)
            self.resize_grip.raise_()

    def adjust_geometry(self):
        w=self.width();h=self.height()
        rail=76 if w>=1400 else 60 if w>=1040 else 53
        side=406 if w>=1450 else 292 if w>=1180 else 264 if w>=1000 else 216
        self.rail.setFixedWidth(rail)
        self.sidebar.setFixedWidth(side)
        available=w-2*5-12-rail-side-24
        if available<525:
            # Narrow windows: preserve notes, task list can be displayed via keyboard.
            self.sidebar.setVisible(False)
            available+=side+8
        else:self.sidebar.setVisible(True)
        self.header.setFixedHeight(164 if w>=1320 else 140)
        self.athena.setFixedHeight(151 if w>=1450 else 87)
        self.actions.setFixedHeight(66 if w>=1450 else 54)
        # In standard mode the inspector remains usable; below this threshold
        # we prioritise the notes editor and expose an Inspector toggle.
        should_show=self.inspector_requested and available>=670
        self.inspector.setVisible(should_show)
        if should_show:
            self.inspector.setFixedWidth(min(530,max(255,int(available*.46))))
        self.update()

    def paintEvent(self,event):
        p=QPainter(self);p.setRenderHint(QPainter.RenderHint.Antialiasing)
        rect(p,0,0,self.width(),self.height(),C.app,14,stroke='#845A42')
        p.end()
