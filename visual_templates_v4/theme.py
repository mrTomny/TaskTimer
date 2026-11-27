"""Scoped TOMNY LABS Obsidian Copper presentation for the template preview."""
OBSIDIAN = '#0B0D12'
COPPER = '#E69B64'
AMETHYST = '#A775DB'

STYLE = '''
QFrame#shell {background:#0E1017; border:1px solid #AC744F; border-radius:13px;}
QWidget#content, QWidget#footer {background:transparent;}
QFrame#surface {background:#191C25; border:1px solid #3B3C47; border-radius:10px;}
QFrame#raised {background:#23242E; border:1px solid #51464A; border-radius:9px;}
QFrame#details {background:#191C25; border:1px solid #4C424B; border-radius:10px;}
QLabel {background:transparent; border:0; color:#F3F1F2; font:12px 'Segoe UI';}
QLabel#headline {font:bold 19px 'Segoe UI'; color:#F4F1F2;}
QLabel#title {font:bold 15px 'Segoe UI'; color:#F4F1F2;}
QLabel#section {font:bold 12px 'Segoe UI'; color:#EAB086;}
QLabel#meta {font:11px 'Segoe UI'; color:#B6BAC6;}
QLabel#hint {font:11px 'Segoe UI'; color:#AEB3C0;}
QLabel#value {font:bold 13px 'Segoe UI'; color:#F2F1F3;}
QLabel#copperValue {font:bold 15px 'Segoe UI'; color:#EFB37D;}
QLabel#demoBadge {background:#553720; border:1px solid #976443; border-radius:8px;
    color:#FFD6AB; padding:4px 8px; font:bold 10px 'Segoe UI';}
QLabel#statusLine {font:10px 'Segoe UI'; color:#AEB3C0;}
QLineEdit,QDoubleSpinBox,QComboBox {background:#11151E; color:#F3F1F2;
    border:1px solid #56505C; border-radius:7px; padding:5px 9px;
    selection-background-color:#9B5735; font:12px 'Segoe UI'; min-height:24px;}
QLineEdit:focus,QDoubleSpinBox:focus,QComboBox:focus {border-color:#E69B64;}
QComboBox::drop-down {border:0px; width:26px;}
QComboBox QAbstractItemView {background:#1B1D28; color:#F3F1F2;
    selection-background-color:#81503A; border:1px solid #70503F;}
QListWidget#templateList {background:#11151E; border:1px solid #403E49;
    border-radius:8px; outline:0; padding:3px;}
QListWidget#templateList::item {padding:3px 6px; border-radius:7px; margin:2px 0px;
    border:1px solid transparent;}
QListWidget#templateList::item:selected {background:#493126; border:1px solid #D5905D;}
QListWidget#templateList::item:hover:!selected {background:#252630;}
QScrollBar:vertical {background:#141721; width:10px; margin:2px 2px 2px 2px; border:0px;}
QScrollBar::handle:vertical {background:#6E5547; min-height:28px; border-radius:4px;}
QScrollBar::handle:vertical:hover {background:#C2885F;}
QScrollBar::add-line:vertical,QScrollBar::sub-line:vertical {height:0px;}
QScrollBar::add-page:vertical,QScrollBar::sub-page:vertical {background:transparent;}
QPushButton {background:#252630; color:#F3F1F2; border:1px solid #59525B;
    border-radius:8px; font:bold 12px 'Segoe UI'; padding:5px 12px; min-height:27px;}
QPushButton:hover {background:#34303A; border-color:#D29A70;}
QPushButton:disabled {color:#767987; background:#1C1D24; border-color:#34343E;}
QPushButton#primary {background:#895231; border:1px solid #E9A16F; color:#FFF0E2;}
QPushButton#primary:hover {background:#A96B40;}
QPushButton#danger {color:#EFABAC; border-color:#73484C;}
QPushButton#danger:hover {background:#543033;}
'''
