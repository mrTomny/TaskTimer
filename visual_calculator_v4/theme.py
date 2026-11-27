"""Scoped visual styling — Obsidian Copper, no styles leak into Unified V4."""
OBSIDIAN = '#0B0D12'
COPPER = '#E69B64'

STYLE = '''
QFrame#shell {background:#0E1017; border:1px solid #996744; border-radius:10px;}
QWidget#content {background:transparent;}
QFrame#surface {background:#191C25; border:1px solid #3C3E4B; border-radius:8px;}
QFrame#displayCard {background:#131821; border:1px solid #775342; border-radius:8px;}
QFrame#historyCard {background:#191C25; border:1px solid #3B3E49; border-radius:8px;}
QLabel {background:transparent; color:#F3F1F2; border:0; font:11px 'Segoe UI';}
QLabel#headline {font:bold 16px 'Segoe UI';}
QLabel#section {color:#EAB086; font:bold 10px 'Segoe UI';}
QLabel#hint {color:#B5BAC5; font:10px 'Segoe UI';}
QLabel#answer {color:#F7BE8B; font:bold 24px 'Segoe UI';}
QLabel#demoBadge {background:#553720; color:#FFD6AB; border:1px solid #976443;
    border-radius:6px; padding:3px 6px; font:bold 9px 'Segoe UI';}
QLineEdit#expression {background:transparent; color:#F3F1F2; border:0;
    selection-background-color:#9B5735; font:15px 'Segoe UI'; padding:2px;}
QLineEdit#expression:focus {border:0;}
QPushButton#calcKey, QPushButton#actionKey, QPushButton#equalsKey {
    background:#232833; border:1px solid #424652; border-radius:7px;
    font:bold 16px 'Segoe UI'; color:#F3F1F2; min-height:40px; padding:0;
}
QPushButton#calcKey:hover {background:#363C48; border-color:#8E7A70;}
QPushButton#actionKey {color:#F5B17D; background:#2D2C35; border-color:#5B4A45;}
QPushButton#actionKey:hover {background:#48372F; border-color:#D29A70;}
QPushButton#equalsKey {color:#FFF0E2; background:#925637; border-color:#DEA16F;}
QPushButton#equalsKey:hover {background:#B37043;}
QPushButton#calcKey:pressed, QPushButton#actionKey:pressed, QPushButton#equalsKey:pressed {
    background:#5B4035;
}
QTextBrowser#history {background:#10141D; border:0; color:#C7C9D2;
    padding:3px 5px; font:11px 'Segoe UI'; selection-background-color:#9B5735;}
QScrollBar:vertical {background:#141720; width:10px; margin:1px; border:0;}
QScrollBar::handle:vertical {background:#745548; border-radius:4px; min-height:24px;}
QScrollBar::add-line:vertical,QScrollBar::sub-line:vertical {height:0;}
QScrollBar::add-page:vertical,QScrollBar::sub-page:vertical {background:transparent;}
'''
