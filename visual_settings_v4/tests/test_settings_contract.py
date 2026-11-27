"""Static contracts for Settings 4.0; runnable without PyQt6 (Qt GUI needs Windows)."""
from __future__ import annotations
import ast
from pathlib import Path
import pytest
from visual_settings_v4.demo_model import (
    DemoState,DEFAULTS,SECTIONS,SECTION_BY_KEY,matching_sections,
)

BASE=Path(__file__).resolve().parents[1]


def test_exact_six_sections():
    assert [s.key for s in SECTIONS]==['appearance','tasks','notifications','data','integrations','about']


def test_every_section_has_four_visual_controls():
    assert all(len(s.items)==4 for s in SECTIONS)


def test_unique_setting_keys():
    assert len(DEFAULTS)==sum(len(s.items) for s in SECTIONS)


def test_demo_state_is_ephemeral():
    state=DemoState()
    state.set_value('notes_size',16)
    assert DemoState().values['notes_size']==14


def test_reset_demo_state():
    state=DemoState();state.set_value('animations',False);state.reset()
    assert state.values==DEFAULTS


def test_changed_counts_only_real_differences():
    state=DemoState();state.set_value('notes_size',16);state.set_value('density','Свободная')
    assert state.changed()==2
    state.set_value('density','Компактная');assert state.changed()==1


def test_filter_finds_description():
    assert matching_sections('Размер текста заметок')==['appearance']


def test_filter_casefold():
    assert 'integrations' in matching_sections('ATHENACORE')


def test_filter_empty_shows_all():
    assert matching_sections('  ')==[s.key for s in SECTIONS]


def test_filter_unknown_is_empty():
    assert matching_sections('r92_not_present')==[]


def test_unknown_key_rejected():
    with pytest.raises(KeyError):DemoState().set_value('real_database',1)


def test_information_setting_readonly():
    with pytest.raises(ValueError):DemoState().set_value('athenacore','Connected')


def test_switch_requires_bool():
    with pytest.raises(ValueError):DemoState().set_value('toast',1)


def test_choice_rejects_unknown():
    with pytest.raises(ValueError):DemoState().set_value('density','Ultra')


def test_slider_range():
    x=DemoState();x.set_value('ui_scale',125)
    assert x.values['ui_scale']==125
    with pytest.raises(ValueError):x.set_value('ui_scale',126)


def test_slider_rejects_bool():
    with pytest.raises(ValueError):DemoState().set_value('notes_size',True)


def test_no_legacy_imports_in_new_sources():
    banned={'TaskTimer','tabs','visual_prototype_v4','visual_calendar_v4','visual_analytics_v4'}
    for filename in ['demo_model.py','launcher.py','theme.py','widgets.py','window.py']:
        module=ast.parse((BASE/filename).read_text(encoding='utf-8'))
        for n in ast.walk(module):
            if isinstance(n,ast.Import):assert all(a.name.split('.')[0] not in banned for a in n.names)
            if isinstance(n,ast.ImportFrom) and n.module:assert n.module.split('.')[0] not in banned


def test_shared_approved_chrome_only():
    text=(BASE/'window.py').read_text(encoding='utf-8')
    assert 'from visual_v4_chrome.titlebar import MainV4TitleBar' in text
    assert 'MainV4TitleBar(self,MARK)' in text


def test_no_profile_io_in_model():
    tree=ast.parse((BASE/'demo_model.py').read_text())
    names={node.id for node in ast.walk(tree) if isinstance(node,ast.Name)}
    assert not {'open','Path','sqlite3','json','os','requests'} & names


def test_launcher_has_real_screenshot_flag():
    text=(BASE/'launcher.py').read_text()
    assert "'--screenshot'" in text and "window.grab().save" in text


def test_no_legacy_lookalike_workspace_inheritance():
    tree=ast.parse((BASE/'window.py').read_text())
    classes=[x for x in ast.walk(tree) if isinstance(x,ast.ClassDef) and x.name=='SettingsV4Window']
    assert len(classes)==1 and [x.id for x in classes[0].bases]==['QWidget']


def test_approved_mark_is_present():
    assert (BASE/'assets/approved_mark.png').is_file()
    assert (BASE/'assets/approved_mark.png').stat().st_size>1000


def test_demo_controls_are_real_qt_signals_not_mockups():
    s=(BASE/'widgets.py').read_text()
    assert 'field.toggled.connect' in s
    assert 'slider.valueChanged.connect' in s
    assert 'btn.clicked.connect' in s


def test_no_second_timer_service():
    s=' '.join((BASE/f).read_text() for f in ('demo_model.py','window.py','widgets.py'))
    assert 'AlarmManager(' not in s and 'QTimer(' not in s and 'QSqlDatabase' not in s


def test_compact_and_wide_modes():
    s=(BASE/'window.py').read_text()
    assert '1100,720' in s and '1672,941' in s


def test_typographic_scale_present():
    text=(BASE/'theme.py').read_text()
    assert '#heroTitle' in text and '#settingName' in text and '#tiny' in text
