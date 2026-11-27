"""Local-only TaskTimer 4.0 visual tokens (no global QSS)."""
COLORS = {
    'app':'#0B0D12', 'surface':'#191C25', 'raised':'#242630',
    'editor':'#151922','border':'#343943', 'text':'#F3F1F2',
    'muted':'#B5BAC5', 'copper':'#E69B64', 'copper_deep':'#8C4C2D',
    'amethyst':'#A775DB'
}

def stylesheet():
    return """
    QWidget#historyRoot { background:#0B0D12; color:#F3F1F2; border:1px solid #4A3430; border-radius:9px; }
    QFrame#titleBar { background:#14151D; border:0px; border-top-left-radius:9px; border-top-right-radius:9px; }
    QLabel { color:#F3F1F2; background:transparent; border:0px; }
    QLabel#subtle { color:#B5BAC5; }
    QLabel#heading { font-size:15px; font-weight:700; }
    QLabel#pill { color:#E69B64; background:#37271F; padding:4px 8px; border-radius:6px; font-weight:600; }
    QFrame#notice { background:#241D29; border:1px solid #4B344F; border-radius:7px; }
    QFrame#messageYou { background:#242630; border:1px solid #343943; border-radius:8px; }
    QFrame#messageAthena { background:#211C2B; border:1px solid #43334D; border-radius:8px; }
    QFrame#messageYou QLabel#author { color:#E69B64; font-weight:700; }
    QFrame#messageAthena QLabel#author { color:#B58CE6; font-weight:700; }
    QLabel#messageBody { font-size:12px; color:#F3F1F2; }
    QLineEdit { background:#151922; color:#F3F1F2; border:1px solid #41434B; border-radius:7px; padding:8px 10px; selection-background-color:#9B5735; }
    QLineEdit:focus { border:1px solid #E69B64; }
    QPushButton#filterButton { color:#BDC1CB; background:#242630; border:1px solid #343943; border-radius:6px; padding:6px 10px; }
    QPushButton#filterButton:checked { color:#15121A; background:#E69B64; border-color:#E69B64; font-weight:700; }
    QPushButton#filterButton:hover { border-color:#E69B64; }
    QPushButton#dismiss { background:#242630; color:#F3F1F2; border:1px solid #3A3E49; border-radius:6px; padding:7px 12px; }
    QPushButton#dismiss:hover { border-color:#E69B64; }
    QScrollArea { background:transparent; border:0px; }
    QWidget#messageContainer { background:#0B0D12; }
    QScrollBar:vertical { background:#12151C; width:8px; margin:2px 0; border:0px; }
    QScrollBar::handle:vertical { background:#55505B; min-height:25px; border-radius:4px; }
    QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {height:0px;}
    """
