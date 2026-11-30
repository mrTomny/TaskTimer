import unittest
from PyQt6.QtCore import Qt,QPoint
from PyQt6.QtTest import QTest
from PyQt6.QtWidgets import QWidget,QComboBox


class ComboPopupBounds(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from mini_players_v4.tests._qt_app_session import ensure_qt_test_application
        from unified_v4.combo_popup_guard import install_combo_popup_guard
        cls.app=ensure_qt_test_application();cls.app.setStyle('Fusion');install_combo_popup_guard(cls.app)
    def test_popups_fit_compact_wide_and_modal_and_last_item_is_selectable(self):
        from unified_v4.combo_popup_guard import popup_bounds
        for width,height in ((920,640),(1100,720),(1672,941),(492,294)):
            for bottom in (False,True):
                with self.subTest(width=width,bottom=bottom):
                    owner=QWidget();owner.resize(width,height);owner.move(20,20)
                    combo=QComboBox(owner);combo.setGeometry(width-225,height-50 if bottom else 15,210,30)
                    for i in range(60):combo.addItem('Длинный вариант '+str(i)+' — '+('название '*12),i)
                    owner.show();owner.activateWindow();self.assertTrue(QTest.qWaitForWindowActive(owner));combo.showPopup();QTest.qWait(15)
                    popup=combo.view().window();bounds=popup_bounds(combo)
                    self.assertTrue(popup.isVisible());self.assertTrue(bounds.contains(popup.frameGeometry()),(popup.frameGeometry(),bounds))
                    index=combo.model().index(59,0);combo.view().scrollTo(index);QTest.qWait(10)
                    pos=combo.view().visualRect(index).center()
                    self.assertTrue(combo.view().viewport().rect().contains(pos))
                    QTest.mouseClick(combo.view().viewport(),Qt.MouseButton.LeftButton,pos=pos)
                    self.assertEqual(combo.currentData(),59)
                    owner.close();owner.deleteLater();self.app.processEvents()
    def test_popup_stays_on_screen_at_screen_edge(self):
        from unified_v4.combo_popup_guard import popup_bounds
        owner=QWidget();owner.resize(580,475)
        available=self.app.primaryScreen().availableGeometry()
        owner.move(available.right()-300,available.bottom()-220)
        combo=QComboBox(owner);combo.setGeometry(350,350,200,30);combo.addItems([str(x) for x in range(40)])
        owner.show();owner.activateWindow();self.assertTrue(QTest.qWaitForWindowActive(owner));combo.showPopup();QTest.qWait(20)
        self.assertTrue(popup_bounds(combo).contains(combo.view().window().frameGeometry()))
        self.assertTrue(available.contains(combo.view().window().frameGeometry()))
        combo.hidePopup();owner.close();owner.deleteLater();self.app.processEvents()
    def test_every_live_settings_and_modal_combo_is_bounded(self):
        from tests_core.test_working_settings import WorkingSettings
        from unified_v4.combo_popup_guard import popup_bounds
        from unified_v4.modals import V4TaskDialog
        from unified_v4.secondary_ui import V4RescheduleDialog
        from unified_v4.cloud_account_dialog import CloudAccountDialog
        from unified_v4.templates_ui import V4TemplateEditor
        case=WorkingSettings();case.app=self.app;case.setUp();count=0;forms=[]
        def inspect(owner):
            nonlocal count
            owner.show();owner.activateWindow();self.assertTrue(QTest.qWaitForWindowActive(owner))
            for combo in owner.findChildren(QComboBox):
                if not combo.isVisible() or not combo.isEnabled() or not combo.count():continue
                combo.showPopup()
                popup=combo.view().window();self.assertTrue(QTest.qWaitForWindowExposed(popup,1000))
                self.assertTrue(popup.isVisible(),(type(owner).__name__,combo.objectName(),combo.count(),combo.isEnabled()))
                self.assertTrue(popup_bounds(combo).contains(popup.frameGeometry()),(type(owner).__name__,popup.frameGeometry(),popup_bounds(combo)))
                combo.hidePopup();count+=1
        try:
            for key in ('tasks','notifications','data','integrations'):
                case.page._select_category(key);self.app.processEvents();inspect(case.page)
            forms=[V4TaskDialog(),V4RescheduleDialog(),CloudAccountDialog(),V4TemplateEditor()]
            for form in forms:inspect(form);form.hide()
            self.assertGreaterEqual(count,12)
        finally:
            for form in forms:form.close();form.deleteLater()
            case.tearDown();case.doCleanups()
