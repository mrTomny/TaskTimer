"""Keep live V4 combo popups inside their owning window and visible screen."""
from PyQt6.QtCore import QObject,QEvent,Qt,QRect,QPoint,QTimer
from PyQt6.QtWidgets import QComboBox,QWidget


def popup_bounds(combo):
    owner=combo.window()
    bounds=QRect(owner.mapToGlobal(QPoint(0,0)),owner.size()).adjusted(6,6,-6,-6)
    screen=combo.screen()
    if screen is not None:bounds=bounds.intersected(screen.availableGeometry())
    return bounds


def constrain_popup(combo):
    popup=combo.view().window()
    if not popup.isVisible() or popup.property('_v4_constraining'):return
    bounds=popup_bounds(combo)
    if bounds.width()<1 or bounds.height()<1:return
    anchor=QRect(combo.mapToGlobal(QPoint(0,0)),combo.size())
    below=max(0,bounds.bottom()-anchor.bottom()-3)
    above=max(0,anchor.top()-bounds.top()-3)
    row=max(22,combo.view().sizeHintForRow(0))
    combo.view().setVerticalScrollMode(combo.view().ScrollMode.ScrollPerPixel)
    wanted=min(max(1,combo.count()),8)*row+8
    downward=below>=wanted or below>=above
    available=below if downward else above
    height=max(1,min(wanted,available or bounds.height(),bounds.height()))
    width=max(1,min(max(combo.width(),popup.width()),bounds.width()))
    x=max(bounds.left(),min(anchor.left(),bounds.right()-width+1))
    y=anchor.bottom()+3 if downward else anchor.top()-height-3
    y=max(bounds.top(),min(y,bounds.bottom()-height+1))
    popup.setProperty('_v4_constraining',True)
    try:
        combo.view().setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOn if combo.count()>8 else Qt.ScrollBarPolicy.ScrollBarAsNeeded)
        combo.view().setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAsNeeded)
        # Native menu scrollers consume the viewport even after geometry is enlarged.
        # A non-menu popup gives QListView its own usable scrollbar and row area.
        for child in popup.findChildren(QWidget):
            if child.metaObject().className()=='QComboBoxPrivateScroller':child.hide()
        popup.setMinimumSize(0,0);popup.setMaximumSize(bounds.width(),bounds.height())
        popup.setGeometry(x,y,width,height)
    finally:popup.setProperty('_v4_constraining',False)


class ComboPopupGuard(QObject):
    def __init__(self,app):
        super().__init__(app);self.app=app;self.current=None
        app.setEffectEnabled(Qt.UIEffect.UI_AnimateCombo,False)
        app.installEventFilter(self)
    def eventFilter(self,obj,event):
        kind=event.type()
        if kind==QEvent.Type.Show and isinstance(obj,QWidget) and obj.isWindow() and obj.windowType()==Qt.WindowType.Popup:
            for widget in self.app.allWidgets():
                if isinstance(widget,QComboBox) and widget.view().window() is obj:
                    self.current=widget
                    constrain_popup(widget)
                    # Qt may finish its native positioning after the Show event.
                    QTimer.singleShot(0,self.refresh)
                    break
        elif kind in (QEvent.Type.Move,QEvent.Type.Resize) and self.current is not None:
            try:
                if obj is self.current.view().window():constrain_popup(self.current)
            except RuntimeError:self.current=None
        return False
    def refresh(self):
        if self.current is not None:
            try:constrain_popup(self.current)
            except RuntimeError:self.current=None


def install_combo_popup_guard(app):
    if not hasattr(app,'_v4_combo_popup_guard'):app._v4_combo_popup_guard=ComboPopupGuard(app)
    return app._v4_combo_popup_guard
