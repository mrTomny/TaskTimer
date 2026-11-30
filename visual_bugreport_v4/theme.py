"""Scoped colors and control styles for the isolated preview window."""
OBSIDIAN = '#0B0D12'
COPPER = '#E69B64'
AMETHYST = '#A775DB'

STYLE = '''
QFrame#shell {background:#0E1017; border:1px solid #A26C4A; border-radius:12px;}
QWidget#content {background:transparent;}
QFrame#surface {background:#191C25; border:1px solid #3C3E4B; border-radius:9px;}
QFrame#side {background:#191C25; border:1px solid #4C4148; border-radius:9px;}
QFrame#sysRow {background:#141821; border:1px solid #3B3C47; border-radius:6px;}
QLabel {background:transparent; border:0; color:#F3F1F2; font:12px 'Segoe UI';}
QLabel#headline {font:bold 20px 'Segoe UI';}
QLabel#title {font:bold 15px 'Segoe UI';}
QLabel#section {font:bold 12px 'Segoe UI'; color:#EAB086;}
QLabel#meta {font:11px 'Segoe UI'; color:#B5BAC5;}
QLabel#hint {font:11px 'Segoe UI'; color:#AEB3C0;}
QLabel#sysValue {font:bold 12px 'Segoe UI'; color:#F3F1F2;}
QLabel#demoBadge {background:#553720; border:1px solid #976443; border-radius:7px;
    color:#FFD6AB; padding:4px 9px; font:bold 10px 'Segoe UI';}
QLabel#safety {color:#C1B3BD; font:11px 'Segoe UI';}
QTextEdit#description,QPlainTextEdit#report {background:#10141E; color:#F3F1F2;
    border:1px solid #59505A; border-radius:8px; padding:10px;
    selection-background-color:#9B5735; font:13px 'Segoe UI';}
QTextEdit#description:focus {border:1px solid #E69B64;}
QPlainTextEdit#report {font:12px 'Consolas';}
QScrollBar:vertical {background:#131620; width:11px; margin:2px; border:0;}
QScrollBar::handle:vertical {background:#705447; border-radius:4px; min-height:30px;}
QScrollBar::handle:vertical:hover {background:#C2885F;}
QScrollBar::add-line:vertical,QScrollBar::sub-line:vertical {height:0;}
QScrollBar::add-page:vertical,QScrollBar::sub-page:vertical {background:transparent;}
QPushButton {background:#252630; color:#F3F1F2; border:1px solid #59525B;
    border-radius:7px; font:bold 12px 'Segoe UI'; padding:5px 12px; min-height:29px;}
QPushButton:hover {background:#34303A; border-color:#D29A70;}
QPushButton:disabled {color:#777A87; background:#1C1D24; border-color:#34343E;}
QPushButton#primary {background:#895231; border:1px solid #E9A16F; color:#FFF0E2;}
QPushButton#primary:hover {background:#A96B40;}
'''
