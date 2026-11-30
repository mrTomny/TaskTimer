"""TaskTimer 4.0 Settings — a new isolated PyQt6 visual-first workspace.

Reuses ONLY the approved common V4 window chrome. All settings cards, rail,
navigation and preview are original, with RAM-only demo values.
"""
from __future__ import annotations
from pathlib import Path
from PyQt6.QtCore import Qt
from PyQt6.QtGui import QIcon, QKeySequence, QShortcut
from PyQt6.QtWidgets import (
    QWidget,QFrame,QVBoxLayout,QHBoxLayout,QPushButton,QLineEdit,QScrollArea,
    QSizeGrip,QSizePolicy
)
from visual_v4_chrome.titlebar import MainV4TitleBar
from .theme import C,STYLE
from .demo_model import DemoState,SECTION_BY_KEY,SECTIONS,matching_sections
from .widgets import label,NavRail,SettingRow,LivePreview

MARK=Path(__file__).resolve().parent/'assets'/'approved_mark.png'


def stack(spacing=6):
    lay=QVBoxLayout();lay.setSpacing(spacing);lay.setContentsMargins(0,0,0,0)
    return lay


class SettingsV4Window(QWidget):
    """Standalone VISUAL DEMO: does not import or mutate TaskTimer settings."""
    def __init__(self,screen_size='compact'):
        super().__init__()
        self.setWindowTitle('TaskTimer 4.0 — Настройки · VISUAL DEMO')
        self.setWindowIcon(QIcon(str(MARK)))
        self.setWindowFlags(Qt.WindowType.Window|Qt.WindowType.FramelessWindowHint)
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground,True)
        self.setMinimumSize(860,620)
        self.state=DemoState()
        self.category='appearance'
        self._category_buttons={}
        self.setStyleSheet(STYLE)

        outer=QVBoxLayout(self);outer.setContentsMargins(5,5,5,5);outer.setSpacing(0)
        root=QFrame();root.setObjectName('windowRoot');outer.addWidget(root)
        frame=QVBoxLayout(root);frame.setContentsMargins(5,5,5,5);frame.setSpacing(7)
        self.titlebar=MainV4TitleBar(self,MARK)
        frame.addWidget(self.titlebar)

        body=QHBoxLayout();body.setSpacing(8)
        self.rail=NavRail();body.addWidget(self.rail)
        self.categories=self._make_category_sidebar();body.addWidget(self.categories)
        content=QVBoxLayout();content.setSpacing(8)
        body.addLayout(content,1)
        frame.addLayout(body,1)

        self.hero=self._make_hero();content.addWidget(self.hero)
        work=QHBoxLayout();work.setSpacing(8)
        self.scroller=QScrollArea();self.scroller.setWidgetResizable(True)
        self.scroller.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.scroll_host=QWidget();self.scroll_col=stack(8)
        self.scroll_host.setLayout(self.scroll_col)
        self.scroller.setWidget(self.scroll_host)
        work.addWidget(self.scroller,1)
        self.context=self._make_preview_panel();work.addWidget(self.context)
        content.addLayout(work,1)

        self.footer=self._make_footer();content.addWidget(self.footer)
        self.grip=QSizeGrip(self);self.grip.setFixedSize(15,15)
        self.grip.setStyleSheet('background:transparent;')
        self._register_shortcuts()
        self.resize(1672,941) if screen_size=='wide' else self.resize(1100,720)
        self._select_category('appearance')
        self._update_layout()

    def _make_category_sidebar(self):
        box=QFrame();box.setObjectName('sectionNav');box.setFixedWidth(226)
        lay=QVBoxLayout(box);lay.setContentsMargins(10,13,10,11);lay.setSpacing(7)
        lay.addWidget(label('РАЗДЕЛЫ','eyebrow'))
        lay.addWidget(label('Параметры программы','heading'))
        self.search=QLineEdit();self.search.setPlaceholderText('Поиск настроек…')
        self.search.setFixedHeight(30);self.search.setAccessibleName('Поиск демонстрационных настроек')
        self.search.textChanged.connect(self._on_search)
        lay.addWidget(self.search)
        gap=QFrame();gap.setFixedHeight(4);lay.addWidget(gap)
        for s in SECTIONS:
            button=QPushButton(s.name)
            button.setFixedHeight(38)
            button.setObjectName('category')
            button.setToolTip(s.caption)
            button.clicked.connect(lambda checked=False,key=s.key:self._select_category(key))
            self._category_buttons[s.key]=button
            lay.addWidget(button)
        lay.addStretch(1)
        hint=QFrame();hint.setObjectName('hint')
        hintlay=QVBoxLayout(hint);hintlay.setContentsMargins(11,9,11,9);hintlay.setSpacing(5)
        hintlay.addWidget(label('●  VISUAL FIRST','copper'))
        hintlay.addWidget(label('Настройки не записываются в приложение.','muted',True))
        lay.addWidget(hint)
        return box

    def _make_hero(self):
        hero=QFrame();hero.setObjectName('hero');hero.setFixedHeight(87)
        row=QHBoxLayout(hero);row.setContentsMargins(15,10,14,10);row.setSpacing(10)
        text=QVBoxLayout();text.setSpacing(2)
        text.addWidget(label('ТОЧНАЯ НАСТРОЙКА  /  VISUAL FIRST','eyebrow'))
        self.hero_title=label('Настройки 4.0','heroTitle');text.addWidget(self.hero_title)
        self.hero_subtitle=label('Оформление и поведение рабочего пространства','muted')
        text.addWidget(self.hero_subtitle)
        row.addLayout(text,1)
        right=QVBoxLayout();right.setSpacing(6)
        hint=label('ЛОКАЛЬНЫЙ ДЕМО-РЕЖИМ','badge')
        hint.setAlignment(Qt.AlignmentFlag.AlignRight|Qt.AlignmentFlag.AlignVCenter)
        right.addWidget(hint)
        reset=QPushButton('↶  Сбросить демо');reset.setFixedHeight(29)
        reset.setToolTip('Сбросить значения этой демонстрационной сессии')
        reset.clicked.connect(self.reset_demo)
        right.addWidget(reset)
        row.addLayout(right)
        return hero

    def _make_preview_panel(self):
        box=QFrame();box.setObjectName('preview');box.setFixedWidth(251)
        lay=QVBoxLayout(box);lay.setContentsMargins(13,12,13,12);lay.setSpacing(8)
        lay.addWidget(label('ПРЕДПРОСМОТР','eyebrow'))
        lay.addWidget(label('Как это выглядит','heading'))
        lay.addWidget(label('Миниатюра рабочего пространства V4','muted',True))
        self.preview=LivePreview(self.state);lay.addWidget(self.preview,3)
        status=QFrame();status.setObjectName('hint')
        l=QVBoxLayout(status);l.setContentsMargins(11,10,11,10);l.setSpacing(7)
        l.addWidget(label('НАСТРОЙКИ СЕССИИ','eyebrow'))
        self.changed_label=label('Без изменений','heading');l.addWidget(self.changed_label)
        self.demo_caption=label('Все изменения живут только до закрытия окна.','muted',True)
        l.addWidget(self.demo_caption)
        lay.addWidget(status)
        lay.addStretch(1)
        accent=label('✧  Хрона · локальный режим','copper')
        accent.setWordWrap(True);lay.addWidget(accent)
        lay.addWidget(label('Интеграции подключим только после визуальной приёмки.','tiny',True))
        return box

    def _make_footer(self):
        footer=QFrame();footer.setObjectName('footer');footer.setFixedHeight(26)
        line=QHBoxLayout(footer);line.setContentsMargins(10,1,10,1);line.setSpacing(8)
        point=label('●','copper');line.addWidget(point)
        line.addWidget(label('Настройки 4.0 · визуальный прототип · без записи в профиль','tiny'))
        line.addStretch(1)
        self.footer_label=label('TOMNY LABS  /  SETTINGS V4','tiny')
        line.addWidget(self.footer_label)
        return footer

    def _register_shortcuts(self):
        actions=(('Ctrl+1',lambda:self.set_size('compact')),
                 ('Ctrl+2',lambda:self.set_size('wide')),
                 ('Ctrl+0',self.reset_demo),
                 ('F11',self.toggle_maximize))
        self.shortcuts=[]
        for key,callback in actions:
            sh=QShortcut(QKeySequence(key),self);sh.activated.connect(callback)
            self.shortcuts.append(sh)

    def set_size(self,kind:str):
        self.showNormal();self.resize(1672,941) if kind=='wide' else self.resize(1100,720)
        self._update_layout()

    def toggle_maximize(self):
        self.showNormal() if self.isMaximized() else self.showMaximized()

    def resizeEvent(self,event):
        super().resizeEvent(event)
        if hasattr(self,'grip'):
            self.grip.move(self.width()-19,self.height()-19)
        self._update_layout()

    def _update_layout(self):
        if not hasattr(self,'context'):return
        w=self.width()
        self.context.setVisible(w>=1020)
        self.context.setFixedWidth(251 if w<1350 else 305)
        self.categories.setFixedWidth(206 if w<980 else 226)
        self.footer_label.setVisible(w>=1060)

    def _on_search(self,text):
        matches=set(matching_sections(text))
        for key,button in self._category_buttons.items():
            button.setVisible(key in matches)
        if matches and self.category not in matches:
            self._select_category(next(s.key for s in SECTIONS if s.key in matches))
        if not matches:
            self.hero_subtitle.setText('Совпадений не найдено — уточни запрос')
        elif self.category in matches:
            self.hero_subtitle.setText(SECTION_BY_KEY[self.category].intro)

    def _select_category(self,key:str):
        if key not in SECTION_BY_KEY:raise KeyError(key)
        self.category=key
        spec=SECTION_BY_KEY[key]
        self.hero_title.setText(spec.name if key!='about' else 'TaskTimer 4.0')
        self.hero_subtitle.setText(spec.intro)
        for name,button in self._category_buttons.items():
            button.setObjectName('categorySelected' if name==key else 'category')
            button.style().unpolish(button);button.style().polish(button)
        self._refresh_rows()

    def _clear_scroll(self):
        while self.scroll_col.count():
            entry=self.scroll_col.takeAt(0)
            if entry.widget():
                widget=entry.widget();widget.hide();widget.setParent(None);widget.deleteLater()
            elif entry.layout():
                # Only direct widgets are put into this scroll layout.
                entry.layout().deleteLater()

    def _refresh_rows(self):
        self._clear_scroll()
        section=SECTION_BY_KEY[self.category]
        card=QFrame();card.setObjectName('sheet')
        col=QVBoxLayout(card);col.setContentsMargins(12,12,12,12);col.setSpacing(8)
        heading=QHBoxLayout();heading.setSpacing(8)
        captions=QVBoxLayout();captions.setSpacing(4)
        captions.addWidget(label(section.eyebrow,'eyebrow'))
        captions.addWidget(label(section.name,'heading'))
        heading.addLayout(captions)
        heading.addStretch(1)
        number=label(f'{len(section.items)} параметра' if len(section.items)==4 else f'{len(section.items)} параметров','tiny')
        heading.addWidget(number)
        col.addLayout(heading)
        for item in section.items:
            col.addWidget(SettingRow(item,self.state.values[item.key],self._set_value))
        self.scroll_col.addWidget(card)
        tip=QFrame();tip.setObjectName('hint')
        tiprow=QHBoxLayout(tip);tiprow.setContentsMargins(12,9,12,9)
        tiprow.addWidget(label('✦','copper'))
        tiprow.addWidget(label(self._hint_for(self.category),'muted',True),1)
        self.scroll_col.addWidget(tip)
        self.scroll_col.addStretch(1)
        self._update_demo_status()

    @staticmethod
    def _hint_for(key):
        notes={
            'appearance':'Облик V4 утверждён: демо-параметры показывают возможные будущие настройки, а не меняют реальный интерфейс.',
            'tasks':'Существующие задачи и таймеры не подключены к этому демонстрационному окну.',
            'notifications':'Здесь ничего не отправляется в системный центр уведомлений Windows.',
            'data':'Прототип не читает и не создаёт резервные копии или файлы профиля.',
            'integrations':'Хрона и AthenaCore в этом экране не запускаются; настройки подключения — только визуальный образ.',
            'about':'Сведения относятся к визуальному прототипу, а не к установленной рабочей версии TaskTimer.',
        }
        return notes[key]

    def _set_value(self,key,value):
        self.state.set_value(key,value)
        self._update_demo_status()

    def _update_demo_status(self):
        if not hasattr(self,'changed_label'):return
        count=self.state.changed()
        self.changed_label.setText('Без изменений' if count==0 else f'Изменено: {count}')
        self.demo_caption.setText('Только в памяти. При закрытии всё сбрасывается.' if count else 'Все значения демонстрационные.')
        self.preview.update()

    def reset_demo(self):
        self.state.reset()
        self._refresh_rows()
