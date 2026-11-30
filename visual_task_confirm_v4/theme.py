"""Scoped TOMNY LABS Obsidian Copper stylesheet; only preview widgets."""
STYLE = r"""
QFrame#taskConfirmShell {
    background: #10131B;
    border: 1px solid #86563C;
    border-radius: 11px;
}
QWidget#taskConfirmBody { background: transparent; }
QFrame#taskConfirmInfo {
    background: #191C25;
    border: 1px solid #3A3F4C;
    border-radius: 8px;
}
QFrame#taskConfirmNotice {
    background: #292328;
    border: 1px solid #735441;
    border-radius: 7px;
}
QLabel {
    background: transparent;
    border: none;
    font-family: 'Segoe UI';
    color: #F3F1F2;
    font-size: 12px;
}
QLabel#taskConfirmHeading { font-size: 16px; font-weight: 700; }
QLabel#taskConfirmBadge {
    color: #F4C39E;
    background: #4B3025;
    border: 1px solid #805237;
    border-radius: 6px;
    padding: 3px 6px;
    font-size: 10px;
    font-weight: 700;
}
QLabel#taskConfirmQuestion { font-size: 13px; font-weight: 700; color: #F0EBEC; }
QLabel#taskConfirmTask { font-size: 12px; font-weight: 600; color: #F3F1F2; }
QLabel#taskConfirmClient { font-size: 11px; color: #B5BAC5; }
QLabel#taskConfirmExplain { font-size: 11px; color: #D7C6BD; }
QLabel#taskConfirmHint { font-size: 11px; color: #AEB4C1; }
QLabel#taskConfirmStatus { font-size: 10px; color: #B5BAC5; }
QPushButton#taskConfirmCancel,
QPushButton#taskConfirmConfirm {
    border-radius: 7px;
    min-height: 28px;
    padding: 3px 10px;
    font-family: 'Segoe UI';
    font-size: 12px;
    font-weight: 600;
}
QPushButton#taskConfirmCancel {
    background: #242733;
    border: 1px solid #555966;
    color: #DFDEE4;
}
QPushButton#taskConfirmCancel:hover { background: #303541; border-color: #888E9B; }
QPushButton#taskConfirmConfirm {
    background: #915A3B;
    border: 1px solid #D89B71;
    color: #FFF5EC;
}
QPushButton#taskConfirmConfirm:hover { background: #AA6A45; }
"""
