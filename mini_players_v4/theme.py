"""Scoped design tokens and QSS for Mini Players V4."""
from dataclasses import dataclass


@dataclass(frozen=True)
class Palette:
    background: str = '#090B10'
    panel: str = '#121522'
    panel_alt: str = '#171B2A'
    line: str = '#52425E'
    text: str = '#F5F1F7'
    muted: str = '#BDB2C8'
    copper: str = '#F3A15C'
    copper_deep: str = '#7A4322'
    amethyst: str = '#C57CFF'
    amethyst_deep: str = '#58286E'
    blue: str = '#53AFFF'
    green: str = '#42D56B'
    orange: str = '#FFB146'


P = Palette()

BASE_STYLE = """
QWidget { font-family:"Segoe UI"; font-size:12px; color:#F5F1F7; }
QFrame#windowRoot {
    background:qlineargradient(x1:0,y1:0,x2:1,y2:1,stop:0 #111421,stop:1 #0A0C12);
    border:1px solid #5A4A66;
    border-radius:18px;
}
QFrame#headerBar {
    background:qlineargradient(x1:0,y1:0,x2:1,y2:0,stop:0 #1D1422,stop:0.55 #181525,stop:1 #24161D);
    border:1px solid #73596E;
    border-radius:14px;
}
QFrame#contentCard {
    background:qlineargradient(x1:0,y1:0,x2:0,y2:1,stop:0 #171A28,stop:1 #121521);
    border:1px solid #43384E;
    border-radius:16px;
}
QFrame#metricCard { background:#1A1E2B; border:1px solid #4C4357; border-radius:12px; }
QFrame#compactCore { background:#141827; border:1px solid #4A3D55; border-radius:16px; }
QFrame#statusBar { background:#11141E; border:1px solid #353947; border-radius:12px; }
QLabel#titleLabel { font-size:18px; font-weight:700; color:#FAF6FC; }
QLabel#miniBadge { font-size:11px; font-weight:700; color:#FFD3A2; }
QLabel#body { font-size:13px; color:#E7E2ED; }
QLabel#muted { font-size:12px; color:#BDB2C8; }
QLabel#tiny { font-size:11px; color:#A59BB2; }
QLabel#number { font-size:15px; font-weight:700; color:#F5F1F7; }
QLabel#numberLarge { font-size:22px; font-weight:700; color:#FFFFFF; }
QLabel#copper { color:#F3A15C; font-weight:700; }
QLabel#amethyst { color:#C57CFF; font-weight:700; }
QPushButton {
    background:#29263A; border:1px solid #5B4A6B; border-radius:10px;
    min-height:30px; padding:4px 10px; color:#F0EAF5;
}
QPushButton:hover { background:#3B3350; border:1px solid #B783EA; }
QPushButton:pressed { background:#513665; }
QPushButton#primary {
    background:qlineargradient(x1:0,y1:0,x2:0,y2:1,stop:0 #D98A42, stop:1 #7A4322);
    border:1px solid #FFC590; color:#FFFFFF; font-weight:700;
}
QPushButton#secondary {
    background:qlineargradient(x1:0,y1:0,x2:0,y2:1,stop:0 #9B5FD5, stop:1 #562D73);
    border:1px solid #E3B9FF; color:#FFFFFF; font-weight:700;
}
QPushButton#ghost { background:transparent; border:1px solid #524962; color:#DCCFE7; }
QPushButton#headerButton {
    background:transparent; border:1px solid #4E415A; border-radius:9px; min-width:30px;
}
QLineEdit { background:#121521; border:1px solid #5A4B68; border-radius:11px; padding:6px 12px; }
"""
