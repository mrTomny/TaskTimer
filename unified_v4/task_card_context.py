"""Pure hit-testing for the custom-painted TaskTimer V4 task sidebar.

Returns the model index (not the filtered row), matching the painter's geometry.
No Qt imports, no database access and no changes to stored task ordering.
"""


def task_index_at_point(sidebar, point):
    width = sidebar.width()
    height = sidebar.height()
    x, y = point.x(), point.y()
    list_top = 141
    if not (10 <= x < width - 10 and list_top <= y < height - 6):
        return None
    card_height = 101 if width >= 350 else 89 if width >= 275 else 80
    step = card_height + 7
    offset = y - list_top + sidebar.scroll
    row, within = divmod(offset, step)
    if within >= card_height or not 0 <= row < len(sidebar.indices):
        return None
    task_index = sidebar.indices[row]
    if not 0 <= task_index < len(sidebar.tasks):
        return None
    return task_index
