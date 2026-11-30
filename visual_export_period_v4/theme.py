"""Scoped appearance of the date range preview only, no global QSS."""
THEME = '''
QFrame#exportShell { background:#0E1118; border:1px solid #916348; border-radius:10px; }
QWidget#exportBody {background:transparent;}
QFrame#exportDates {background:#191C25; border:1px solid #3D404D; border-radius:8px;}
QFrame#exportDateCard {background:#151922; border:1px solid #3B3F4A; border-radius:7px;}
QLabel {background:transparent; border:0; color:#F3F1F2; font:12px 'Segoe UI';}
QLabel#exportHeading {font:bold 16px 'Segoe UI'; color:#F3F1F2;}
QLabel#exportMeta {font:11px 'Segoe UI'; color:#B5BAC5;}
QLabel#exportFieldLabel {font:bold 11px 'Segoe UI'; color:#E9A877;}
QLabel#exportSummary {font:11px 'Segoe UI'; color:#CBD0DC;}
QLabel#exportSummaryError {font:bold 11px 'Segoe UI'; color:#F08B8B;}
QLabel#exportDemo {background:#50311D; color:#FFDAAE; border:1px solid #986340; border-radius:5px;
    font:bold 10px 'Segoe UI'; padding:4px 7px;}
QLabel#exportFoot {font:10px 'Segoe UI'; color:#AAB1BD;}
QDateEdit {background:#111620; color:#F7F2EF; border:1px solid #6A5150; border-radius:6px;
    padding:6px 8px; font:bold 13px 'Segoe UI'; selection-background-color:#9B5735;}
QDateEdit:focus {border-color:#E69B64;}
QDateEdit::drop-down {subcontrol-origin:padding; subcontrol-position:top right;
    width:26px; background:#2C2A31; border-left:1px solid #67514B; border-top-right-radius:6px; border-bottom-right-radius:6px;}
QCalendarWidget QWidget#qt_calendar_navigationbar {background:#252630;}
QCalendarWidget QToolButton {color:#F3F1F2; background:#252630; border:0;}
QCalendarWidget QMenu {background:#252630; color:#F3F1F2;}
QCalendarWidget QAbstractItemView {selection-background-color:#9B5735; selection-color:#FFFFFF;
    color:#F3F1F2; background:#1A1D26;}
QPushButton {background:#262833; border:1px solid #4B4D59; color:#F3F1F2; border-radius:6px;
    padding:5px 12px; font:bold 12px 'Segoe UI'; min-height:26px;}
QPushButton:hover {background:#33323D; border-color:#CB946E;}
QPushButton:disabled {background:#242630; border-color:#393C47; color:#727986;}
QPushButton#exportPrimary {background:#895231; color:#FFF1E4; border-color:#E4A274;}
QPushButton#exportPrimary:hover {background:#A4683E;}
'''
