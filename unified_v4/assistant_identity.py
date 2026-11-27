"""Current display identity; old history roles and files stay compatible."""
import re

ASSISTANT_NAME = 'Хрона'

def assistant_display_text(text: str) -> str:
    """Translate only a leading legacy speaker label, never arbitrary message content."""
    return re.sub(r'^(\s*)(?:Афина|Эйра)(?=\s*:)', r'\g<1>Хрона', text, count=1, flags=re.IGNORECASE)
