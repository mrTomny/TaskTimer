"""Locally scoped Obsidian Copper styles. No global QApplication stylesheet."""
STYLE = r"""
QFrame#systemMessageShell {
    background: #10131B;
    border: 1px solid #85573F;
    border-radius: 11px;
}
QWidget#systemMessageBody { background: transparent; }
QLabel {
    font-family: 'Segoe UI';
    font-size: 12px;
    color: #EDECF1;
    background: transparent;
    border: none;
}
QLabel#messageHeading { font-size: 16px; font-weight: 700; }
QLabel#messageSubheading { font-size: 11px; color: #A9ADBA; }
QLabel#messageBadge {
    font-size: 10px; font-weight: 700;
    color: #EAC19F; background: #452C25;
    border: 1px solid #83583E; border-radius: 6px;
    padding: 3px 7px;
}
QFrame#messagePanel {
    background: #191C25; border: 1px solid #373D49; border-radius: 8px;
}
QLabel#messageSymbol {
    font-size: 15px; font-weight: 700;
    border: 1px solid #86573F; border-radius: 15px;
    background: #352923; color: #F0C199;
}
QLabel#messageTitle { font-size: 13px; font-weight: 700; color: #F5F0F0; }
QLabel#messageText { font-size: 12px; color: #D8D8E0; }
QLabel#messageStatus { font-size: 10px; color: #959CAA; }
QPushButton#messageTab, QPushButton#messageClose, QPushButton#messageDetail, QPushButton#messageCopy {
    font-family: 'Segoe UI'; font-size: 11px; font-weight: 600;
    border-radius: 6px; padding: 4px 10px; min-height: 24px;
    color: #DADBE3; border: 1px solid #484F5B; background: #242733;
}
QPushButton#messageTab:hover, QPushButton#messageClose:hover,
QPushButton#messageDetail:hover, QPushButton#messageCopy:hover {
    border-color: #9A775E; background: #303440;
}
QPushButton#messageTab:checked {
    background: #6B422F; border-color: #C58A61; color: #FFF4EA;
}
QPushButton#messageClose {
    background: #92583A; border-color: #C88E66; color: #FFF5EB;
}
QPushButton#messageClose:hover { background: #AA6743; }
QPlainTextEdit#messageDetails {
    background: #111720; color: #CAD0DC;
    border: 1px solid #394252; border-radius: 6px;
    font-family: 'Consolas'; font-size: 11px; padding: 7px;
    selection-background-color: #79523B;
}
QScrollArea#messageTextScroll { background: transparent; border: none; }
QScrollArea#messageTextScroll > QWidget > QWidget { background: transparent; }
QScrollBar:vertical {
    width: 7px; background: #161B24; border: none;
}
QScrollBar::handle:vertical { background: #59483E; border-radius: 3px; min-height: 22px; }
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical { height: 0px; }
"""
