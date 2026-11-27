"""One scoped palette for the standalone Visual First Qt prototype."""
from dataclasses import dataclass

@dataclass(frozen=True)
class Colors:
    app: str = '#0B0D12'
    rail: str = '#0B0D12'
    sidebar: str = '#11141B'
    card: str = '#191C24'
    raised: str = '#252630'
    editor: str = '#141820'
    panel: str = '#171921'
    panel_deep: str = '#101219'
    line: str = '#42404B'
    line_soft: str = '#2D3039'
    text: str = '#F5F2F3'
    muted: str = '#B8B9C3'
    faint: str = '#868B99'
    copper: str = '#F4A464'
    copper_light: str = '#FFD39E'
    copper_dark: str = '#83431F'
    violet: str = '#B785F1'
    violet_dark: str = '#4E2F67'
    green: str = '#6DED9C'
    red: str = '#FF796F'
    warning: str = '#FFC276'

C = Colors()
WIDE = 1470
COMPACT = 1140
BASE_FONT = 'Segoe UI'


@dataclass(frozen=True)
class Typography:
    """Visual First text sizes in Qt logical pixels, not points.

    Conservative adjustments to the approved 1100x720 layout.
    Intentionally preserve the note body, compact task titles, Athena and
    short metadata sizes for legibility. No widget geometry changes.
    """
    sidebar_heading: int = 21             # formerly 23
    section_heading: int = 18             # formerly 19 (notes)
    inspector_heading: int = 15           # formerly 16
    active_title_compact: int = 19        # formerly 20
    active_title_wide: int = 23           # formerly 25
    header_client: int = 15              # formerly 16
    deadline_compact: int = 14           # unchanged
    deadline_wide: int = 15              # formerly 16
    card_title_dense: int = 13           # unchanged
    card_title_compact: int = 13         # formerly 14
    card_title_wide: int = 15            # formerly 16
    filter_label: int = 12               # wide formerly 13
    action_compact: int = 12             # unchanged
    action_wide: int = 13                # formerly 14
    notes_body: int = 15                 # unchanged
    athena_compact: int = 21             # unchanged
    metadata: int = 11                   # unchanged

T = Typography()
