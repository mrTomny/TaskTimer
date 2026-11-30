"""Scoped visual tokens for the entirely independent Calendar V4 prototype."""
from dataclasses import dataclass

@dataclass(frozen=True)
class Palette:
    app: str = "#0B0D12"
    rail: str = "#0E1016"
    panel: str = "#191B24"
    elevated: str = "#252630"
    inset: str = "#11151C"
    border: str = "#363944"
    muted_border: str = "#292D36"
    text: str = "#F3F0F1"
    secondary: str = "#B5B8C3"
    muted: str = "#8D92A0"
    copper: str = "#F3A163"
    copper_bright: str = "#FFD6A5"
    copper_dim: str = "#6C3620"
    amethyst: str = "#B583E2"
    green: str = "#61D899"
    red: str = "#FF807C"
    blue: str = "#91B7E9"

P = Palette()
FONT = "Segoe UI"
STYLE = """
QWidget { color: #F3F0F1; font-family: 'Segoe UI'; font-size: 12px; }
QFrame#rootFrame { background: #0B0D12; border: 1px solid #49414A; border-radius: 15px; }
QFrame#titleBar { border: 1px solid #3E3331; border-radius: 12px; background: qlineargradient(x1:0,y1:0,x2:1,y2:0,stop:0 #101117,stop:0.68 #141319,stop:0.88 #63351F,stop:1 #141318); }
QFrame#rail { background: #0F1117; border: 1px solid #30323D; border-radius: 13px; }
QFrame#hero { background: qlineargradient(x1:0,y1:0,x2:1,y2:1,stop:0 #25232A,stop:0.55 #1B1B23,stop:1 #31231F); border: 1px solid #4F4544; border-radius: 13px; }
QFrame#panel { background: #191C24; border: 1px solid #343742; border-radius: 12px; }
QFrame#detail { background: qlineargradient(x1:0,y1:0,x2:0,y2:1,stop:0 #22222C,stop:1 #141820); border: 1px solid #3C3944; border-radius: 12px; }
QFrame#metric { background: #191B24; border: 1px solid #363640; border-radius: 10px; }
QFrame#upcoming { background: #171A22; border: 1px solid #353842; border-radius: 11px; }
QLabel#sectionCap { color: #B5B8C3; font-size: 10px; font-weight: 600; }
QLabel#heroTitle { color: #F3F0F1; font-size: 24px; font-weight: 700; }
QLabel#brandTitle { color: #F4F1F1; font-size: 17px; font-weight: 700; }
QLabel#heading { color: #F3F0F1; font-size: 15px; font-weight: 700; }
QLabel#heroHint { color: #BEB1A8; font-size: 11px; }
QLabel#tiny { color: #9496A3; font-size: 10px; }
QLabel#number { color: #F3F0F1; font-size: 20px; font-weight: 700; }
QLabel#copper { color: #F3A163; font-size: 12px; font-weight: 700; }
QLabel#muted { color: #A6A8B2; font-size: 11px; }
QPushButton { background: #292932; border: 1px solid #46424B; border-radius: 9px; padding: 6px 9px; color: #EDE9E9; font-weight: 500; }
QPushButton:hover { background: #36333C; border-color: #A56A4E; }
QPushButton:pressed { background: #60402F; }
QPushButton:disabled { color: #757A88; background: #20222A; border-color: #33343D; }
QPushButton#primary { background: qlineargradient(x1:0,y1:0,x2:0,y2:1,stop:0 #A65B2C,stop:1 #743B23); border: 1px solid #E7A06D; color: #FFF2E6; font-weight: 700; }
QPushButton#primary:hover { background: #A4653D; }
QPushButton#tabOn { background: #633A28; border: 1px solid #D98E55; color: #FFD8B2; font-weight: 700; }
QPushButton#tabOff { background: #262630; border: 1px solid #3B3A45; color: #B9B8C3; }
QPushButton#railOn { background: #5B3729; border: 1px solid #E6A063; border-radius: 12px; color: #FFDAAD; font-size: 20px; }
QPushButton#railOff { background: transparent; border: 1px solid transparent; color: #BABFC8; font-size: 19px; }
QPushButton#railOff:disabled { color: #8C91A0; background: transparent; }
QLineEdit { background: #0F141C; border: 1px solid #4D4548; border-radius: 8px; color: #F5F0ED; padding: 8px 10px; selection-background-color: #B1774F; }
QLineEdit:focus { border: 1px solid #F3A163; }
QScrollArea { background: transparent; border: 0; }
QScrollBar:vertical { background: #161922; width: 7px; border: 0; }
QScrollBar::handle:vertical { background: #4F4A52; border-radius: 3px; min-height: 16px; }
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical { height: 0; }
"""
