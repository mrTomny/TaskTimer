"""Obsidian Copper QSS isolated to the preview window and its QMenu.

Menu QSS is applied on the QMenu itself and is reusable in the later approved
integration. No QApplication-level stylesheet changes and no native tray tweaks.
"""

WINDOW_STYLE = r"""
QFrame#trayPreviewShell {
    background: #10131B;
    border: 1px solid #86573F;
    border-radius: 11px;
}
QWidget#trayPreviewBody { background: transparent; }
QLabel { font-family: 'Segoe UI'; color: #EDECF1; font-size: 12px; background: transparent; border: none; }
QLabel#trayHeading { font-size: 16px; font-weight: 700; }
QLabel#traySubheading { font-size: 11px; color: #A6AAB6; }
QLabel#trayBadge { font-size: 10px; font-weight: 700; color: #EAC19F; background: #452C25; border: 1px solid #85583E; border-radius: 6px; padding: 4px 7px; }
QFrame#trayCard { background: #1A1D26; border: 1px solid #3C404C; border-radius: 8px; }
QLabel#trayApp { font-size: 13px; font-weight: 700; }
QLabel#trayMeta { font-size: 11px; color: #AEB3BF; }
QLabel#trayStatus { font-size: 10px; color: #B6ADAA; }
QPushButton#trayShowMenu, QPushButton#trayToggleIcon {
    min-height: 27px; padding: 5px 11px;
    font-family: 'Segoe UI'; font-size: 11px; font-weight: 600;
    background: #272B35; color: #E9E4E5; border: 1px solid #4D5360;
    border-radius: 6px;
}
QPushButton#trayShowMenu { background: #865037; color: #FFF5EE; border-color: #C58B61; }
QPushButton#trayShowMenu:hover { background: #A46243; }
QPushButton#trayToggleIcon:hover { background: #343845; border-color: #AB7A5D; }
"""

TRAY_MENU_STYLE = r"""
QMenu#trayV4Menu {
    background-color: #171B24;
    color: #EEEAF0;
    border: 1px solid #8A5C42;
    border-radius: 7px;
    padding: 5px 4px;
    font-family: 'Segoe UI';
    font-size: 12px;
}
QMenu#trayV4Menu::item {
    background: transparent;
    border-radius: 4px;
    padding: 7px 21px 7px 17px;
    margin: 1px 3px;
    min-width: 160px;
}
QMenu#trayV4Menu::item:selected {
    background: #704630;
    color: #FFF3EA;
}
QMenu#trayV4Menu::item:disabled { color: #7B7F8B; }
QMenu#trayV4Menu::separator {
    height: 1px; background: #41414C; margin: 4px 10px;
}
"""
