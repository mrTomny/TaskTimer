"""Archive-specific design tokens; selectors scoped to ArchiveV4 subtree."""
from dataclasses import dataclass

@dataclass(frozen=True)
class Palette:
    bg: str = '#0B0D12'
    panel: str = '#191C25'
    raised: str = '#252630'
    input: str = '#12151D'
    border: str = '#383A45'
    text: str = '#F3F1F2'
    muted: str = '#B5BAC5'
    quiet: str = '#979CA9'
    copper: str = '#E69B64'
    copper_light: str = '#FFD4AE'
    violet: str = '#A775DB'

P = Palette()

STYLE = '''
QWidget#archiveV4 { background:#0B0D12; color:#F3F1F2; font-family:"Segoe UI"; font-size:12px; }
QFrame#archiveSurface { background:#0B0D12; border:0; }
QFrame#archiveHero { background:qlineargradient(x1:0,y1:0,x2:1,y2:0,stop:0 #27212A,stop:0.68 #1D1D27,stop:1 #33221F);border:1px solid #584544;border-radius:12px; }
QFrame#archiveMetric { background:#1D1E27;border:1px solid #41404B;border-radius:10px; }
QFrame#archivePanel { background:#191C25;border:1px solid #3A3C48;border-radius:12px; }
QFrame#archiveDetail { background:qlineargradient(x1:0,y1:0,x2:0,y2:1,stop:0 #26232D,stop:1 #191C25);border:1px solid #554548;border-radius:12px; }
QFrame#archiveDetailCard { background:#1B1E27;border:1px solid #46404A;border-radius:9px; }
QFrame#archiveFooter { background:#151820;border:1px solid #323542;border-radius:8px; }
/* The right-side inspector scrolls without adding a second card border. */
QScrollArea#archiveDetailScroll { background:transparent; border:0; }
QWidget#archiveDetailScrollBody { background:transparent; }
QLabel#archiveEyebrow {color:#DFA57F;font-size:10px;font-weight:700;}
QLabel#archiveTitle {color:#F5F2F3;font-size:23px;font-weight:700;}
QLabel#archiveHeading {color:#F1EFF1;font-size:15px;font-weight:700;}
QLabel#archiveMeta {color:#B5BAC5;font-size:12px;}
QLabel#archiveTiny {color:#A2A5B1;font-size:11px;}
QLabel#archiveNumber {color:#F1C09A;font-size:20px;font-weight:700;}
QLabel#archiveCopper {color:#E9A16C;font-size:12px;font-weight:700;}
QLineEdit#archiveSearch {background:#11151E;color:#F6F2F4;border:1px solid #51444A;border-radius:8px;padding:7px 10px;selection-background-color:#A66B4E;font-size:12px;}
QLineEdit#archiveSearch:focus {border:1px solid #E69B64;}
QComboBox#archiveClient {background:#24252F;color:#EEEAF1;border:1px solid #49434D;border-radius:8px;padding:5px 11px;min-height:24px;}
QComboBox#archiveClient::drop-down {border:0;width:22px;}
QComboBox#archiveClient QAbstractItemView {background:#21222C;color:#F5F0F3;selection-background-color:#6B4332;selection-color:#FFE4C5;}
QPushButton#archiveFilter {background:#272831;color:#C3C1CA;border:1px solid #42414B;border-radius:8px;padding:5px 10px;font-size:12px;}
QPushButton#archiveFilter:hover {border-color:#B37A58;background:#35303A;}
QPushButton#archiveFilterOn {background:#593A2B;color:#FFE0C2;border:1px solid #D99765;border-radius:8px;padding:5px 10px;font-size:12px;font-weight:700;}
QTableWidget#archiveTable {background:#151922;alternate-background-color:#1C2029;color:#F1EFF2;border:0;gridline-color:transparent;selection-background-color:#593A2D;selection-color:#FFF0E4;font-size:12px;outline:0;}
QTableWidget#archiveTable::item {padding:7px 8px;border-bottom:1px solid #333640;}
QTableWidget#archiveTable::item:selected {background:#58382D;color:#FFE9D5;border-bottom:1px solid #B77952;}
QHeaderView#archiveHeader::section {background:#25252F;color:#C6B6AE;border:0;border-bottom:1px solid #5B4845;padding:8px 8px;font-size:11px;font-weight:700;}
QTableCornerButton::section {background:#25252F;border:0;}
QScrollBar:vertical {background:#171A22;width:8px;border:0;}
QScrollBar::handle:vertical {background:#66515A;border-radius:4px;min-height:24px;}
QScrollBar::add-line:vertical,QScrollBar::sub-line:vertical {height:0;}

/* Only embedded in Unified V4: readably sized archive records, no palette change. */
QTableWidget#archiveTable[readableEmbedded="true"] {font-size:14px;}
QTableWidget#archiveTable[readableEmbedded="true"]::item {padding:8px 7px;}
QHeaderView#archiveHeader[readableEmbedded="true"]::section {font-size:12px;}
QLabel#archiveMeta[readableEmbedded="true"] {font-size:13px;}
'''
