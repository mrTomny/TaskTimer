"""Scoped Obsidian Copper theme for the isolated deadline toast."""

STYLE = r'''
QFrame#toastShell {
    background: #10131B;
    border: 1px solid #8B583B;
    border-radius: 10px;
}
QWidget#toastBody { background: transparent; }
QFrame#toastTask {
    background: #191C25;
    border: 1px solid #41414D;
    border-left: 2px solid #E69B64;
    border-radius: 8px;
}
QLabel {
    color: #F3F1F2;
    background: transparent;
    border: 0px;
    font-family: 'Segoe UI';
    font-size: 12px;
}
QLabel#toastTitle { font-size: 15px; font-weight: 700; color: #F3F1F2; }
QLabel#toastBadge {
    font-size: 10px; font-weight: 700;
    background: #473025;
    border: 1px solid #86553C;
    border-radius: 5px;
    color: #F4BD91;
    padding: 2px 5px;
}
QLabel#toastContext { font-size: 11px; color: #B5BAC5; }
QLabel#toastClient { font-size: 12px; font-weight: 700; color: #E9E3E6; }
QLabel#toastTaskName { font-size: 12px; color: #D8D8DF; }
QLabel#toastDeadline { font-size: 11px; color: #AEB3C1; }
QLabel#toastLate { font-size: 11px; font-weight: 700; color: #E7AF6A; }
QLabel#toastStatus { font-size: 11px; color: #B5BAC5; }
QPushButton#toastWork,
QPushButton#toastPostpone,
QPushButton#toastReschedule {
    min-height: 31px;
    border-radius: 7px;
    padding: 2px 7px;
    font-family: 'Segoe UI';
    font-size: 12px;
    font-weight: 600;
}
QPushButton#toastWork {
    background: #925734;
    color: #FFF4E9;
    border: 1px solid #DBA278;
}
QPushButton#toastWork:hover { background: #A76642; }
QPushButton#toastPostpone,
QPushButton#toastReschedule {
    background: #252833;
    color: #E4E2E8;
    border: 1px solid #515461;
}
QPushButton#toastPostpone:hover,
QPushButton#toastReschedule:hover { background: #323641; border-color: #B58B72; }
QPushButton#toastSilence {
    background: transparent;
    border: none;
    color: #C8BEC0;
    font-family: 'Segoe UI';
    font-size: 11px;
    padding: 0 3px;
    min-height: 18px;
}
QPushButton#toastSilence:hover { color: #F2CCAC; }
'''
