"""Local visual-only colors and scoped QSS for Athena V4."""
from dataclasses import dataclass

@dataclass(frozen=True)
class Tokens:
    base: str = '#0B0D12'
    rail: str = '#11121A'
    sidebar: str = '#151720'
    surface: str = '#1C1D28'
    raised: str = '#292735'
    violet: str = '#B983E6'
    violet_light: str = '#E3B7FF'
    violet_deep: str = '#4E2B63'
    copper: str = '#E9A16A'
    text: str = '#F5F0F4'
    secondary: str = '#B9B4C4'
    border: str = '#443B4D'

C = Tokens()

STYLE = '''
QWidget { font-family:"Segoe UI"; font-size:12px; color:#F5F0F4; }
QFrame#windowRoot { background:#0B0D12; border:1px solid #644750; border-radius:14px; }
QFrame#navRail { background:#10121A; border:1px solid #363444; border-radius:11px; }
QFrame#conversationList { background:#151720; border:1px solid #403B4B; border-radius:11px; }
QFrame#conversationMain { background:#141721; border:1px solid #40374A; border-radius:11px; }
QFrame#contextPanel { background:qlineargradient(x1:0,y1:0,x2:0,y2:1,stop:0 #241E2C,stop:1 #171923); border:1px solid #57445D; border-radius:11px; }
QFrame#hero { background:qlineargradient(x1:0,y1:0,x2:1,y2:0,stop:0 #382041,stop:.55 #241E31,stop:1 #302125); border:1px solid #855A91; border-radius:11px; }
QFrame#assistantBubble { background:qlineargradient(x1:0,y1:0,x2:1,y2:0,stop:0 #292138,stop:1 #212130); border:1px solid #634B79; border-radius:11px; }
QFrame#userBubble { background:#2B2937; border:1px solid #554D5D; border-radius:11px; }
QFrame#systemBubble { background:#272432; border:1px dashed #675070; border-radius:9px; }
QFrame#contextCard { background:#292331; border:1px solid #55485D; border-radius:9px; }
QFrame#composer { background:qlineargradient(x1:0,y1:0,x2:0,y2:1,stop:0 #2D2337,stop:1 #211D2C); border:1px solid #9870AE; border-radius:11px; }
QFrame#suggestionBar { background:transparent; border:0; }
QFrame#footer { background:#151820; border:1px solid #34313F; border-radius:8px; }
QFrame#separator { background:#4D3C54; border:0; }
QLabel#eyebrow { font-size:10px; font-weight:700; color:#DDB0EC; }
QLabel#eyebrowCopper { font-size:10px; font-weight:700; color:#EDAE7C; }
QLabel#heading { font-size:17px; font-weight:700; color:#F7F0F6; }
QLabel#heroTitle { font-size:25px; font-weight:700; color:#F9EFFB; }
QLabel#sectionHeading { font-size:14px; font-weight:700; color:#F2EBF6; }
QLabel#bodyText { font-size:13px; color:#ECE6EE; }
QLabel#meta { font-size:11px; color:#BEB4C6; }
QLabel#tiny { font-size:10px; color:#AFA8BD; }
QLabel#violet { font-size:12px; color:#DBA6F2; font-weight:700; }
QLabel#copper { font-size:12px; color:#EEAD81; font-weight:700; }
QLabel#threadTitle { font-size:12px; font-weight:650; color:#F4EAF4; }
QLabel#threadSub { font-size:10px; color:#B4A7BD; }
QPushButton { background:#302A39; border:1px solid #56475E; border-radius:8px; padding:5px 8px; color:#E8DAEB; font-size:11px; }
QPushButton:hover { background:#42304D; border:1px solid #AB79C8; }
QPushButton:pressed { background:#563263; }
QPushButton#primary { background:qlineargradient(x1:0,y1:0,x2:0,y2:1,stop:0 #9954BD,stop:1 #5C347F); border:1px solid #DEA3FF; color:#FFFFFF; font-weight:700; font-size:12px; }
QPushButton#chip { background:#2A2236; border:1px solid #725589; color:#E5C4F2; font-size:11px; }
QPushButton#thread { background:transparent; border:1px solid transparent; text-align:left; padding:8px 9px; color:#D3CBD8; font-size:12px; }
QPushButton#threadSelected { background:qlineargradient(x1:0,y1:0,x2:1,y2:0,stop:0 #4D315A,stop:1 #2A2437); border:1px solid #A878C0; text-align:left; color:#FCE9FF; font-weight:700; font-size:12px; }
QPushButton#ghost { background:transparent; border:1px solid #4B4055; color:#BFB1CC; }
QPushButton:disabled { color:#797383; border-color:#393440; background:#252330; }
QTextEdit, QLineEdit { background:#131522; border:1px solid #5C4865; border-radius:8px; color:#F4ECF6; padding:7px 9px; selection-background-color:#7E4C95; font-size:12px; }
QTextEdit:focus, QLineEdit:focus { border:1px solid #CF8FE8; }
QScrollArea, QScrollArea>QWidget>QWidget { border:0; background:transparent; }
QScrollBar:vertical { background:#181923; width:7px; }
QScrollBar::handle:vertical { background:#765780; border-radius:3px; min-height:22px; }
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical { height:0; }
QScrollBar::add-page:vertical, QScrollBar::sub-page:vertical { background:transparent; }
'''
