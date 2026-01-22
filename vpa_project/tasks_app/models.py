from django.db import models
from django.contrib.auth.models import User


# =========================
# TASK MODEL
# =========================
class Task(models.Model):
    # 🔐 OWNER
    user = models.ForeignKey(
        User,
        on_delete=models.CASCADE,
        related_name="tasks"
    )

    title = models.CharField(max_length=200)
    due_time = models.DateTimeField()

    # 🔹 type / scheduling
    is_scheduled = models.BooleanField(default=False)

    # status
    completed = models.BooleanField(default=False)
    completed_at = models.DateTimeField(null=True, blank=True)

    # AI management
    priority = models.IntegerField(default=3)
    ai_reason = models.TextField(blank=True, null=True)

    # lifecycle / history
    moved_to_history = models.BooleanField(default=False)
    history_note = models.CharField(max_length=50, blank=True)

    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"{self.title} ({self.user.username})"


# =========================
# CALENDAR EVENT MODEL
# =========================
class CalendarEvent(models.Model):
    # 🔐 OWNER
    user = models.ForeignKey(
        User,
        on_delete=models.CASCADE,
        related_name="events"
    )

    # 🔗 link back to task (VERY IMPORTANT)
    task = models.OneToOneField(
        Task,
        on_delete=models.CASCADE,
        related_name="calendar_event",
        null=True,
        blank=True,
    )

    title = models.CharField(max_length=200)

    start_time = models.DateTimeField()
    end_time = models.DateTimeField(null=True, blank=True)

    # lifecycle
    moved_to_history = models.BooleanField(default=False)
    history_note = models.CharField(max_length=50, blank=True)

    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"{self.title} ({self.user.username})"


# =========================
# USER PREFERENCE MODEL
# =========================
class UserPreference(models.Model):
    user = models.OneToOneField(
        User,
        on_delete=models.CASCADE,
        related_name="preferences"
    )

    preferred_start_hour = models.IntegerField(default=9)
    preferred_end_hour = models.IntegerField(default=18)

    def __str__(self):
        return f"Preferences for {self.user.username}"


# =========================
# CHAT MESSAGE MODEL
# =========================
class ChatMessage(models.Model):
    ROLE_CHOICES = (
        ("user", "User"),
        ("assistant", "Assistant"),
    )

    # 🔐 OWNER
    user = models.ForeignKey(
        User,
        on_delete=models.CASCADE,
        related_name="chat_messages"
    )

    role = models.CharField(max_length=10, choices=ROLE_CHOICES)
    content = models.TextField(blank=True)

    # 📎 Optional file upload
    file = models.FileField(
        upload_to="chat_uploads/",
        null=True,
        blank=True
    )
    file_type = models.CharField(
        max_length=20,
        blank=True
    )  # image / pdf / other

    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"{self.role} ({self.user.username})"
