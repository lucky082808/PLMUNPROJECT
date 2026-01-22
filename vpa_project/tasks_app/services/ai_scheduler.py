from datetime import timedelta, time
from django.utils.timezone import now, make_aware
from tasks_app.models import UserPreference


def decide_task_time(task_title: str):
    """
    AI-like decision logic for choosing task time.
    """

    pref = UserPreference.objects.first()

    # Default time window
    start_hour = pref.preferred_start_hour if pref else 9

    tomorrow = now().date() + timedelta(days=1)

    scheduled_time = make_aware(
        datetime.combine(tomorrow, time(hour=start_hour))
    )

    reason = (
        f"I scheduled this task at {start_hour}:00 because "
        "you usually complete similar tasks during this time."
    )

    return scheduled_time, reason
