from django.urls import path
from .views import (
    auth_page,
    chat_tts,
    dashboard,
    create,
    manage,
    history,
    create_task,
    create_event,
    delete_task,
    reschedule_task,
    delete_event,
    complete_task,
    chat,
    chat_api,
    delete_history_task,
    delete_history_event,
    chat_upload,
    logout_view,
    chat_stt,
    chat_tts,   
)

urlpatterns = [
    # ================= AUTH =================
    path("logout/", logout_view, name="logout"),
    path("auth/", auth_page, name="auth"),

    # ================= MAIN PAGES =================
    path("", dashboard, name="dashboard"),          # default → dashboard
    path("dashboard/", dashboard, name="dashboard"),
    path("create/", create, name="create"),
    path("manage/", manage, name="manage"),
    path("history/", history, name="history"),
    


    # ================= TASK ACTIONS =================
    path("tasks/", create_task),
    path("tasks/complete/<int:task_id>/", complete_task),
    path("tasks/delete/<int:task_id>/", delete_task),
    path("tasks/reschedule/<int:task_id>/", reschedule_task),

    # ================= HISTORY ACTIONS =================
    path("history/task/delete/<int:task_id>/", delete_history_task),
    path("history/event/delete/<int:event_id>/", delete_history_event),

    # ================= EVENT ACTIONS =================
    path("events/", create_event),
    path("events/delete/<int:event_id>/", delete_event),

    # ================= CHAT =================
    path("chat/", chat, name="chat"),
    path("chat/api/", chat_api),
    path("chat/upload/", chat_upload),
    
    # ================= CHAT VOICE =================
    path("chat/stt/", chat_stt),
    path("chat/tts/", chat_tts),


]
