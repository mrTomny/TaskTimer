"""Analytics-specific design system. No global TaskTimer QSS side effects."""
from dataclasses import dataclass

@dataclass(frozen=True)
class Design:
    bg: str = '#0B0D12'
    rail: str = '#101118'
    surface: str = '#191B25'
    raised: str = '#252630'
    inset: str = '#12151D'
    text: str = '#F4F1F2'
    dim: str = '#B5B9C4'
    subtle: str = '#9295A5'
    line: str = '#393943'
    copper: str = '#F1A366'
    copper2: str = '#C67D50'
    amethyst: str = '#B483E2'
    mint: str = '#5FD69F'
    red: str = '#EC7676'
    blue: str = '#9AB8EA'

D = Design()
QSS = """
QWidget { color:#F3F1F2;font-family:'Segoe UI';font-size:12px; }
QWidget#root { background:#0B0D12; border:1px solid #5C4540; border-radius:14px; }
QFrame#title {background:qlineargradient(x1:0,y1:0,x2:1,y2:0,stop:0 #101116,stop:0.68 #16141B,stop:0.88 #743B22,stop:1 #171318);border:1px solid #443532;border-radius:11px;}
QFrame#rail {background:#101119;border:1px solid #38323B;border-radius:11px;}
QFrame#hero {background:qlineargradient(x1:0,y1:0,x2:1,y2:0,stop:0 #24222B,stop:0.7 #1B1D27,stop:1 #2B2024);border:1px solid #51414B;border-radius:12px;}
QFrame#metric {background:qlineargradient(x1:0,y1:0,x2:0,y2:1,stop:0 #292832,stop:1 #191C26);border:1px solid #42404A;border-radius:12px;}
QFrame#panel {background:#1B1D27;border:1px solid #3B3B47;border-radius:12px;}
QFrame#insight {background:qlineargradient(x1:0,y1:0,x2:1,y2:1,stop:0 #262330,stop:1 #191A24);border:1px solid #514256;border-radius:12px;}
QFrame#footer {background:#161922;border:1px solid #303541;border-radius:10px;}
QLabel#brand {font-size:17px;font-weight:700;color:#F7F2EF;}
QLabel#eyebrow {font-size:10px;font-weight:700;color:#D7A381;}
QLabel#big {font-size:23px;font-weight:700;color:#F6F2EF;}
QLabel#heading {font-size:15px;font-weight:700;color:#F1EDF1;}
QLabel#small {font-size:11px;color:#B9B5C3;}
QLabel#tiny {font-size:10px;color:#A6A6B5;}
QPushButton {background:#292934;border:1px solid #46424F;border-radius:8px;padding:6px 10px;color:#E8E5EB;}
QPushButton:hover {background:#37303B;border:1px solid #9B775E;}
QPushButton:pressed {background:#5F3D30;}
QPushButton#active {background:#6B3E2A;border:1px solid #EFA46B;color:#FFE3C9;font-weight:700;}
QPushButton#inactive {background:#292933;border:1px solid #413F4C;color:#C2C1CC;}
QPushButton#navOn {background:#64402C;border:1px solid #F0A56A;color:#FFDEB5;font-size:20px;border-radius:11px;}
QPushButton#navOff {background:transparent;border:1px solid transparent;color:#AEB5C2;font-size:19px;}
QPushButton:disabled {color:#8C90A1;background:transparent;border:1px solid transparent;}
QLineEdit {background:#11141C;border:1px solid #50444F;border-radius:8px;padding:7px 10px;color:#F4F0F0;}
QLineEdit:focus {border:1px solid #EBA368;}
QScrollArea {background:transparent;border:none;}
QScrollBar:vertical {background:#171922;width:7px;}
QScrollBar::handle:vertical {background:#605362;border-radius:3px;min-height:18px;}
QScrollBar::sub-line:vertical,QScrollBar::add-line:vertical {height:0;}
"""
