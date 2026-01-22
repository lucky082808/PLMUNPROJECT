from django.utils.timezone import now
from tasks_app.models import Task
from datetime import timedelta
from tasks_app.models import CalendarEvent

def generate_ai_reason(task, minutes_left):
    if minutes_left <= 60:
        return "The deadline is very close, so I marked this as high priority."
    elif minutes_left <= 240:
        return "This task is coming up soon, so I moved it higher."
    elif minutes_left <= 1440:
        return "This task is due today, so I’m keeping it visible."
    else:
        return "This task is scheduled for later."


def adjust_priorities():
    print("🤖 AI managing priorities")

    for task in Task.objects.filter(completed=False):
        delta = task.due_time - now()
        minutes_left = delta.total_seconds() / 60

        if minutes_left <= 60:
            task.priority = 1
            task.ai_reason = "Due within the next hour or minutes. I marked this as urgent."
        elif minutes_left <= 240:
            task.priority = 2
            task.ai_reason = "Due soon. I moved this higher on your list."
        else:
            task.priority = 3
            task.ai_reason = "Not urgent yet. I’ll keep monitoring it."

        task.save()
        
def manage_task_lifecycle():
    """
    Moves overdue tasks to history after 5 minutes
    if user does not complete them.
    """

    cutoff = now() - timedelta(minutes=5)

    overdue_tasks = Task.objects.filter(
        completed=False,
        moved_to_history=False,
        due_time__lte=cutoff
    )

    for task in overdue_tasks:
        task.moved_to_history = True
        task.history_note = "Not completed (auto)"
        task.ai_reason = (
            "This task was not completed within 5 minutes after it was due, "
            "so I moved it to history."
        )
        task.save()
        
def manage_event_lifecycle():
    current_time = now()
    grace_time = current_time - timedelta(minutes=5)

    expired_events = CalendarEvent.objects.filter(
        moved_to_history=False,
        start_time__lt=grace_time
    )

    for event in expired_events:
        event.moved_to_history = True
        event.history_note = "Event finished"
        event.save()