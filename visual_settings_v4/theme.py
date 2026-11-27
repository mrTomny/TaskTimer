"""Settings-only visual tokens and locally scoped Qt style sheet."""
from dataclasses import dataclass
@dataclass(frozen=True)
class T:
    base:str='#0C0D12'
    rail:str='#11121A'
    section:str='#141720'
    panel:str='#1B1C26'
    raised:str='#25232F'
    input:str='#12151F'
    line:str='#3D3C49'
    copper:str='#E9A16A'
    copper_dim:str='#76432B'
    violet:str='#B67AE0'
    text:str='#F3EFF0'
    subtle:str='#B9B5C4'
    mint:str='#63D39F'
C=T()
STYLE='''
QWidget { font-family:"Segoe UI"; color:#F4F0F2; font-size:12px; }
QFrame#windowRoot {background:#0B0D12;border:1px solid #58413B;border-radius:14px;}
QFrame#rail {background:#101118;border:1px solid #37333E;border-radius:11px;}
QFrame#sectionNav {background:#151720;border:1px solid #373844;border-radius:12px;}
QFrame#hero {background:qlineargradient(x1:0,y1:0,x2:1,y2:0,stop:0 #28232B,stop:0.67 #1C1D27,stop:1 #32211F);border:1px solid #554344;border-radius:12px;}
QFrame#sheet {background:#191B25;border:1px solid #3A3A48;border-radius:12px;}
QFrame#settingRow {background:#22222D;border:1px solid #3A3948;border-radius:9px;}
QFrame#preview {background:qlineargradient(x1:0,y1:0,x2:0,y2:1,stop:0 #24202E,stop:1 #151721);border:1px solid #57465B;border-radius:12px;}
QFrame#hint {background:#1A1A25;border:1px solid #493B4D;border-radius:10px;}
QFrame#footer {background:#151820;border:1px solid #32323F;border-radius:9px;}
QLabel#eyebrow {font-size:10px;font-weight:700;color:#E3AB83;}
QLabel#heroTitle {font-size:23px;font-weight:700;color:#F7F2F2;}
QLabel#heading {font-size:15px;font-weight:700;color:#F4F1F2;}
QLabel#settingName {font-size:13px;font-weight:600;color:#F2F0F4;}
QLabel#muted {font-size:11px;color:#B5B4C1;}
QLabel#tiny {font-size:10px;color:#A4A5B4;}
QLabel#copper {font-size:12px;font-weight:700;color:#EFA86E;}
QLabel#badge {font-size:10px;font-weight:700;color:#EBC1A4;}
QPushButton {background:#2A2934;border:1px solid #46414F;border-radius:8px;padding:6px 9px;color:#E7E4EC;font-size:11px;}
QPushButton:hover {background:#39323E;border:1px solid #A97B5B;}
QPushButton:pressed {background:#5F3C30;}
QPushButton#primary {background:qlineargradient(x1:0,y1:0,x2:0,y2:1,stop:0 #AD653C,stop:1 #713C26);border:1px solid #EBA66F;color:#FFF0DE;font-weight:700;}
QPushButton#active {background:#62402E;border:1px solid #D99B6D;color:#FFE2C7;font-weight:700;}
QPushButton#quiet {background:#292734;border:1px solid #41404B;color:#BEBBC9;}
QPushButton#categorySelected {background:qlineargradient(x1:0,y1:0,x2:1,y2:0,stop:0 #674028,stop:1 #31242B);border:1px solid #CE8B5C;color:#FFE4D0;text-align:left;font-weight:700;font-size:12px;padding:9px 12px;}
QPushButton#category {background:transparent;border:1px solid transparent;text-align:left;color:#CAC8D2;font-size:12px;padding:9px 12px;}
QPushButton#category:hover {background:#25232F;border:1px solid #544553;}
QLineEdit {background:#10131C;border:1px solid #504552;border-radius:8px;padding:7px 9px;color:#F0EDF4;selection-background-color:#B57651;}
QLineEdit:focus {border:1px solid #DEA06E;}
QSlider::groove:horizontal {background:#393846;border:0;height:5px;border-radius:2px;}
QSlider::sub-page:horizontal {background:#D8905F;border-radius:2px;}
QSlider::handle:horizontal {background:#FFE3BF;border:2px solid #B87B56;width:13px;height:13px;margin:-5px 0;border-radius:7px;}
QScrollArea {border:0;background:transparent;}
QScrollBar:vertical {background:#181922;width:7px;}
QScrollBar::handle:vertical {background:#63505A;border-radius:3px;min-height:20px;}
QScrollBar::add-line:vertical,QScrollBar::sub-line:vertical {height:0;}
'''
