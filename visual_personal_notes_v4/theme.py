"""Scoped V4 Obsidian Copper theme for isolated personal notes preview."""
STYLE = r'''
QWidget#notesPreviewRoot {background:#0B0D12;color:#F3F1F2;font-family:"Segoe UI";font-size:13px;}
QFrame#notesShell {background:#0E1118;border:1px solid #644636;border-radius:12px;}
QWidget#notesBody {background:#0B0D12;}
QFrame#notesSidebar {background:#141821;border:1px solid #333744;border-radius:10px;}
QFrame#notesEditorPanel {background:#171A23;border:1px solid #3E3B47;border-radius:10px;}
QFrame#notesHero {background:qlineargradient(x1:0,y1:0,x2:1,y2:0,stop:0 #2B2326,stop:0.7 #1D1C26,stop:1 #422A22);border:1px solid #664A3D;border-radius:10px;}
QFrame#notesStatusBar {background:#11141B;border:1px solid #2C323D;border-radius:7px;}
QFrame#notesWarning {background:#382622;border:1px solid #A46F50;border-radius:8px;}
QLabel#notesEyebrow {color:#E7A274;font-size:11px;font-weight:700;}
QLabel#notesHeadline {color:#F5F1F2;font-size:21px;font-weight:700;}
QLabel#notesSection {color:#F0E9ED;font-size:14px;font-weight:700;}
QLabel#notesSub {color:#B6BBC7;font-size:12px;}
QLabel#notesMuted {color:#9FA7B8;font-size:11px;}
QLabel#notesBadge {background:#472B23;color:#F3BE96;border:1px solid #8C5B41;border-radius:8px;padding:4px 8px;font-size:11px;font-weight:700;}
QLabel#notesWarnText {color:#F4D8C7;font-size:12px;}
QLineEdit#notesSearch,QLineEdit#notesTitle {background:#10141C;color:#F5F1F1;border:1px solid #49444D;border-radius:7px;padding:5px 9px;selection-background-color:#915C3F;}
QLineEdit#notesSearch:focus,QLineEdit#notesTitle:focus {border:1px solid #E69B64;}
QLineEdit#notesSearch {min-height:29px;font-size:12px;}
QLineEdit#notesTitle {min-height:32px;font-size:17px;font-weight:700;}
QPushButton#notesCopper {background:#92542F;color:#FFF3EA;border:1px solid #D28B56;border-radius:7px;padding:6px 12px;font-weight:700;min-height:25px;}
QPushButton#notesCopper:hover {background:#AB6740;}
QPushButton#notesCopper:pressed {background:#824422;}
QPushButton#notesPlain {background:#282B35;color:#F2EFF0;border:1px solid #4D4A55;border-radius:7px;padding:6px 10px;min-height:25px;}
QPushButton#notesPlain:hover {border:1px solid #D39A70;}
QPushButton#notesDanger {background:#37262C;color:#F1B0B2;border:1px solid #684651;border-radius:7px;padding:6px 10px;min-height:25px;}
QPushButton#notesDanger:hover {border:1px solid #E17D83;}
QListWidget#notesList {background:transparent;border:0;color:#ECEBF1;outline:none;font-size:12px;}
QListWidget#notesList::item {border:1px solid transparent;border-radius:8px;margin:2px 0;padding:8px 9px;}
QListWidget#notesList::item:hover {background:#24252F;border-color:#3D3942;}
QListWidget#notesList::item:selected {background:#493026;border:1px solid #BA7851;color:#FFF1E4;}
QTextEdit#notesText {background:#11151D;border:1px solid #333844;border-radius:8px;color:#F1EEF1;padding:12px;selection-background-color:#6B4337;font-size:14px;}
QTextEdit#notesText:focus {border:1px solid #6B554E;}
QTabBar#notesTabs {background:transparent;}
QTabBar#notesTabs::tab {background:#222530;color:#ACB2BF;border:1px solid #3C404B;border-bottom:1px solid #3C404B;border-top-left-radius:7px;border-top-right-radius:7px;padding:7px 18px;margin-right:4px;min-width:76px;max-width:180px;font-size:12px;}
QTabBar#notesTabs::tab:selected {background:#3A2A29;color:#FFE0C5;border-color:#B27E5F;border-bottom-color:#3A2A29;}
QTabBar#notesTabs::tab:hover {color:#F5DBD0;}
QScrollBar:vertical {background:#141820;width:8px;border:0;}
QScrollBar::handle:vertical {background:#6A5961;border-radius:4px;min-height:30px;}
QScrollBar::add-line:vertical,QScrollBar::sub-line:vertical {height:0;}
QScrollBar:horizontal {background:#141820;height:7px;border:0;}
QScrollBar::handle:horizontal {background:#6A5961;border-radius:4px;min-width:30px;}
QScrollBar::add-line:horizontal,QScrollBar::sub-line:horizontal {width:0;}
'''
