from django.utils.timezone import now
from datetime import timedelta

def analyze_schedule(tasks):
    """
    Analyzes task timing and returns issues + insights
    """
    issues = []
    suggestions = []

    if not tasks:
        return issues, suggestions

    # Sort by due time
    tasks = sorted(tasks, key=lambda t: t.due_time)

    # Too many tasks today
    today = now().date()
    today_tasks = [t for t in tasks if t.due_time.date() == today]

    if len(today_tasks) >= 4:
        issues.append("You have many tasks scheduled for today.")
        suggestions.append("Consider moving one task to tomorrow.")

    # Overlapping / close deadlines
    for i in range(len(tasks) - 1):
        diff = tasks[i+1].due_time - tasks[i].due_time
        if diff <= timedelta(minutes=30):
            issues.append(
                f"Tasks '{tasks[i].title}' and '{tasks[i+1].title}' are very close together."
            )
            suggestions.append(
                "You may want to space them out or reschedule one."
            )

    # Overdue tasks
    overdue = [t for t in tasks if t.due_time < now()]
    if overdue:
        issues.append(f"You have {len(overdue)} overdue task(s).")
        suggestions.append("Reschedule or prioritize overdue tasks.")

    return issues, suggestions
