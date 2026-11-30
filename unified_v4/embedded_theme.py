"""Only overrides for Athena inside the unified TaskTimer V4 shell.

Standalone visual_athena_v4 keeps its previously approved independent palette.
This is deliberately appended to Athena's scoped QSS in the unified window.
Violet identifies the assistant, rather than colouring every large surface.
"""

ATHENA_UNIFIED_OVERRIDES = r'''
QFrame#windowRoot { background:#0B0D12; border:1px solid #50424A; border-radius:14px; }
QFrame#navRail { background:#101218; border:1px solid #383541; }
QFrame#conversationList { background:#171A23; border:1px solid #3D3B47; }
QFrame#conversationMain { background:#171B24; border:1px solid #3B3D49; }
QFrame#contextPanel { background:qlineargradient(x1:0,y1:0,x2:0,y2:1,stop:0 #23232C,stop:1 #171B23); border:1px solid #44414D; }
QFrame#hero { background:qlineargradient(x1:0,y1:0,x2:1,y2:0,stop:0 #2B2531,stop:.55 #23242D,stop:1 #302526); border:1px solid #795B78; }
QFrame#assistantBubble { background:#25232E; border:1px solid #665073; }
QFrame#userBubble { background:#292A34; border:1px solid #4B4854; }
QFrame#systemBubble { background:#24252E; border:1px dashed #635267; }
QFrame#contextCard { background:#26252F; border:1px solid #4B4554; }
QFrame#composer { background:qlineargradient(x1:0,y1:0,x2:0,y2:1,stop:0 #292633,stop:1 #1D2029); border:1px solid #785F86; }
QFrame#footer { background:#151922; border:1px solid #3A3A45; }
QFrame#separator { background:#44414D; }
QPushButton { background:#2D2B35; border:1px solid #504753; color:#E9E5ED; }
QPushButton:hover { background:#393341; border:1px solid #9976AE; }
QPushButton#chip { background:#2C2835; border:1px solid #725783; color:#E8C6F4; }
QPushButton#threadSelected { background:#39303E; border:1px solid #AB7DBD; }
QPushButton#primary { background:qlineargradient(x1:0,y1:0,x2:0,y2:1,stop:0 #8854A5,stop:1 #563C69); border:1px solid #CE9CE8; }
QTextEdit, QLineEdit { background:#131721; border:1px solid #5B4E65; }
'''
