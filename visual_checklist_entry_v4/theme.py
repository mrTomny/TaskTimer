"""Scoped Obsidian Copper theme for the standalone checklist entry preview."""
STYLE = r"""
QFrame#checklistShell {
    background: #10131B;
    border: 1px solid #86563C;
    border-radius: 10px;
}
QWidget#checklistBody { background: transparent; }
QLabel {
    background: transparent;
    border: none;
    font-family: 'Segoe UI';
    font-size: 12px;
    color: #F3F1F2;
}
QLabel#checklistHeading { font-size: 16px; font-weight: 700; color: #F3F1F2; }
QLabel#checklistSubtitle { color: #B5BAC5; font-size: 11px; }
QLabel#checklistBadge {
    color: #F4C39E;
    background: #4B3025;
    border: 1px solid #805237;
    border-radius: 6px;
    padding: 3px 6px;
    font-size: 10px;
    font-weight: 700;
}
QFrame#checklistFieldPanel {
    background: #191C25;
    border: 1px solid #3A3F4C;
    border-radius: 8px;
}
QLabel#checklistFieldLabel {
    color: #E5C7B3;
    font-size: 11px;
    font-weight: 700;
}
QLineEdit#checklistEntry {
    min-height: 32px;
    background: #121721;
    border: 1px solid #51596B;
    border-radius: 6px;
    padding: 4px 9px;
    color: #F3F1F2;
    selection-background-color: #95603F;
    selection-color: #FFF9F4;
    font-family: 'Segoe UI';
    font-size: 13px;
}
QLineEdit#checklistEntry:focus { border: 1px solid #DB9765; }
QLabel#checklistCounter { font-size: 10px; color: #AAB1C0; }
QLabel#checklistFeedback { color: #B5BAC5; font-size: 10px; }
QLabel#checklistFeedback[feedback="success"] { color: #83D8A5; }
QLabel#checklistFeedback[feedback="error"] { color: #E7AF6A; }
QPushButton#checklistCancel, QPushButton#checklistAdd {
    min-height: 29px;
    border-radius: 7px;
    padding: 3px 11px;
    font-family: 'Segoe UI';
    font-size: 12px;
    font-weight: 600;
}
QPushButton#checklistCancel {
    background: #242733;
    border: 1px solid #555966;
    color: #DFDEE4;
}
QPushButton#checklistCancel:hover { background: #303541; border-color: #888E9B; }
QPushButton#checklistAdd {
    background: #915A3B;
    border: 1px solid #D89B71;
    color: #FFF5EC;
}
QPushButton#checklistAdd:hover { background: #AA6A45; }
QPushButton#checklistAdd:disabled {
    background: #403832;
    border-color: #5D504B;
    color: #928985;
}
"""
