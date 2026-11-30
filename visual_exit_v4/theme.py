"""Scoped Obsidian Copper styling; styles apply only to the preview shell."""

STYLE = r'''
QFrame#exitShell {
    background: #10131B;
    border: 1px solid #8B583B;
    border-radius: 11px;
}
QWidget#exitContent { background: transparent; }
QFrame#exitDecision {
    background: #191C25;
    border: 1px solid #3E414E;
    border-radius: 9px;
}
QFrame#exitWarning {
    background: #2B2224;
    border: 1px solid #735342;
    border-radius: 8px;
}
QFrame#exitInfo {
    background: #171B24;
    border: 1px solid #353C48;
    border-radius: 7px;
}
QLabel {
    color: #F3F1F2;
    background: transparent;
    border: 0;
    font-family: 'Segoe UI';
    font-size: 12px;
}
QLabel#exitHeading { font-size: 16px; font-weight: 700; }
QLabel#exitSubtitle { font-size: 12px; color: #B5BAC5; }
QLabel#exitSection { color: #F3F1F2; font-size: 13px; font-weight: 600; }
QLabel#exitWarningHead { color: #E7AF6A; font-size: 12px; font-weight: 700; }
QLabel#exitWarningBody { color: #E1CFCA; font-size: 12px; }
QLabel#exitInfoText { color: #C0B6BC; font-size: 11px; }
QLabel#exitDemoBadge {
    background: #4A3026;
    border: 1px solid #945D3E;
    border-radius: 6px;
    padding: 3px 6px;
    color: #F4BD91;
    font-size: 10px;
    font-weight: 700;
}
QLabel#exitStatus { color: #C5B9B8; font-size: 11px; }
QPushButton#exitCancel,
QPushButton#exitTray,
QPushButton#exitQuit {
    border-radius: 7px;
    min-height: 28px;
    font-family: 'Segoe UI';
    font-size: 12px;
    font-weight: 600;
    padding: 2px 8px;
}
QPushButton#exitCancel {
    background: #242733;
    border: 1px solid #53535F;
    color: #DFDEE4;
}
QPushButton#exitCancel:hover { background: #31333F; border-color: #B4A9B2; }
QPushButton#exitTray {
    background: #855033;
    border: 1px solid #D89A70;
    color: #FFF2E5;
}
QPushButton#exitTray:hover { background: #A66843; }
QPushButton#exitTray:disabled {
    background: #24252D;
    border-color: #41414B;
    color: #8D8B97;
}
QPushButton#exitQuit {
    background: #35272B;
    border: 1px solid #825556;
    color: #F2D8D9;
}
QPushButton#exitQuit:hover { background: #513138; border-color: #BC7778; }
'''
