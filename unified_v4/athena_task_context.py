"""Bounded read-only snapshot of one explicitly selected task."""
from html.parser import HTMLParser
import json


class Plain(HTMLParser):
    def __init__(self):
        super().__init__(); self.parts=[]
    def handle_data(self, data):
        self.parts.append(data)


def selected_task_context(task):
    if task is None or getattr(task, 'deleted', False):
        return ''
    parser=Plain();parser.feed(str(getattr(task,'notes',''))[:12000])
    data={
        'id':str(task.id), 'client':str(task.client)[:300],
        'task':str(task.task)[:600], 'status':str(task.status),
        'deadline':str(task.deadline), 'time_spent':task.time_spent,
        'notes':' '.join(parser.parts)[:2500],
        'checklist':[{'text':str(x.get('text',''))[:200], 'completed':bool(x.get('completed'))}
                     for x in task.subtasks[:30]],
        'history':[{'time':str(x.timestamp), 'action':str(x.action)[:200], 'details':str(x.details)[:200]}
                   for x in task.history[-12:]],
    }
    return json.dumps(data,ensure_ascii=False)
