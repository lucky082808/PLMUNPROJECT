import json
from datetime import datetime, timedelta

from django.shortcuts import render
from django.http import HttpResponse, JsonResponse
from django.views.decorators.csrf import csrf_exempt
from django.utils.timezone import now, make_aware, localtime
from django.utils.timezone import get_current_timezone


from .models import Task, CalendarEvent
from tasks_app.services.automation import (
    adjust_priorities,
    manage_task_lifecycle,
    manage_event_lifecycle,
)
from tasks_app.services.chat_ai import chat_with_ai
from tasks_app.services.intent_parser import parse_task_intent
from tasks_app.services.schedule_analyzer import analyze_schedule
from .models import ChatMessage
from datetime import datetime
import pytesseract
from PIL import Image
import pdfplumber
import tempfile
import os
from django.core.files.storage import default_storage
from django.contrib.auth import authenticate, login, logout
from django.contrib.auth.models import User
from django.shortcuts import redirect
from django.contrib.auth.decorators import login_required
from openai import OpenAI
from django.conf import settings

client = OpenAI(api_key=settings.OPENAI_API_KEY)



def auth_page(request):
    # ✅ If already logged in, go to dashboard
    if request.user.is_authenticated:
        return redirect("/dashboard/")

    error = None
    action = None

    if request.method == "POST":
        action = request.POST.get("action")
        username = request.POST.get("username")
        password = request.POST.get("password")

        # ================= REGISTER =================
        if action == "register":
            if User.objects.filter(username=username).exists():
                error = "Username already exists."
            else:
                User.objects.create_user(username=username, password=password)
                user = authenticate(username=username, password=password)
                login(request, user)
                return redirect("/dashboard/")

        # ================= LOGIN =================
        elif action == "login":
            user = authenticate(username=username, password=password)
            if user:
                login(request, user)
                return redirect("/dashboard/")
            else:
                error = "Invalid username or password."

    # ✅ IMPORTANT: Always render index.html here
    return render(request, "index.html", {
        "error": error,
        "action": action
    })
    
    
def logout_view(request):
    logout(request)
    return redirect("/auth/")

# =========================
# DASHBOARD
# =========================
@login_required(login_url="/auth/")
def dashboard(request):
    adjust_priorities()
    manage_task_lifecycle()
    manage_event_lifecycle()

    current_time = now()

    # =========================
    # TASKS (NEAREST DUE FIRST)
    # =========================
    active_tasks = Task.objects.filter(
        user=request.user,
        completed=False,
        moved_to_history=False,
        is_scheduled=False
    ).order_by(
        "due_time"   # ⏰ nearest first
    )

    overdue_tasks = active_tasks.filter(due_time__lte=current_time)
    upcoming_tasks = active_tasks.filter(due_time__gt=current_time)

    # =========================
    # EVENTS (NEAREST START FIRST)
    # =========================
    active_events = CalendarEvent.objects.select_related("task").filter(
        user=request.user,
        moved_to_history=False,
        start_time__lte=current_time
    ).order_by(
        "start_time"   # ⏰ nearest first
    )

    upcoming_events = CalendarEvent.objects.select_related("task").filter(
        user=request.user,
        moved_to_history=False,
        start_time__gt=current_time
    ).order_by(
        "start_time"   # ⏰ nearest first
    )

    return render(request, "dashboard.html", {
        "overdue_tasks": overdue_tasks,
        "upcoming_tasks": upcoming_tasks,
        "active_events": active_events,
        "upcoming_events": upcoming_events,
    })



# =========================
# CREATE PAGE
# =========================
@login_required(login_url="/auth/")
def create(request):
    return render(request, "create.html")


# =========================
# MANAGE PAGE
# =========================
@login_required(login_url="/auth/")
def manage(request):
    current_time = now()

    tasks = Task.objects.filter(
        user=request.user,                 # ✅ FIX
        completed=False,
        moved_to_history=False,
        due_time__gt=current_time
    ).order_by("due_time")

    events = CalendarEvent.objects.filter(
        user=request.user,                 # ✅ FIX
        moved_to_history=False,
        start_time__gt=current_time
    ).order_by("start_time")

    return render(request, "manage.html", {
        "tasks": tasks,
        "events": events,
    })


# =========================
# HISTORY PAGE
# =========================
@login_required(login_url="/auth/")
def history(request):
    tasks = Task.objects.filter(
        user=request.user,                 # ✅ FIX
        moved_to_history=True
    )

    events = CalendarEvent.objects.filter(
        user=request.user,                 # ✅ FIX
        moved_to_history=True
    )

    return render(request, "history.html", {
        "tasks": tasks.order_by("-completed_at", "-due_time"),
        "events": events.order_by("-start_time"),
    })



# =========================
# CHAT
# =========================
@login_required(login_url="/auth/")
def chat(request):
    return render(request, "chat.html")


# =========================
# TASK ACTIONS
# =========================
@csrf_exempt
def create_task(request):
    data = json.loads(request.body)

    title = data.get("title")
    due_time = make_aware(datetime.fromisoformat(data["due_time"]))
    kind = data.get("kind", "task")

    # Create task (AI-managed)
    task = Task.objects.create(
        user=request.user,
        title=title,
        due_time=due_time,
        ai_reason="Created by you. I will manage this task."
    )

    # If user chose "schedule", also create calendar event
    if kind == "schedule":
        task.is_scheduled = True
        task.ai_reason = "Scheduled by you. I will manage this like an event."
        task.save()

        CalendarEvent.objects.create(
            user=request.user,
            task=task,
            title=task.title,
            start_time=due_time,
            end_time=due_time + timedelta(hours=1),
            history_note="Scheduled task"
        )

    return JsonResponse({"message": "Created"})



@csrf_exempt
def complete_task(request, task_id):
    task = Task.objects.get(id=task_id)

    task.completed = True
    task.completed_at = now()
    task.moved_to_history = True
    task.history_note = "Completed (manual)"
    task.ai_reason = "You marked this task as completed."
    task.save()

    return JsonResponse({"status": "ok"})


@csrf_exempt
def delete_task(request, task_id):
    Task.objects.filter(id=task_id).delete()
    return JsonResponse({"message": "Task deleted"})


@csrf_exempt
def reschedule_task(request, task_id):
    data = json.loads(request.body)
    task = Task.objects.get(id=task_id)

    task.due_time = make_aware(datetime.fromisoformat(data["due_time"]))
    task.ai_reason = "You rescheduled this task. I’ll adjust priorities accordingly."
    task.save()

    return JsonResponse({"message": "Task rescheduled"})


# =========================
# EVENT ACTIONS (START TIME ONLY)
# =========================
@csrf_exempt
def create_event(request):
    if request.method != "POST":
        return JsonResponse({"error": "Invalid method"}, status=405)

    data = json.loads(request.body)

    title = data.get("title")
    start_time = data.get("start_time")
    end_time = data.get("end_time")

    if not title or not start_time or not end_time:
        return JsonResponse({"error": "Missing fields"}, status=400)

    start = make_aware(datetime.fromisoformat(start_time))
    end = make_aware(datetime.fromisoformat(end_time))

    if end <= start:
        return JsonResponse({"error": "End time must be after start time"}, status=400)

    CalendarEvent.objects.create(
        user=request.user,
        title=title,
        start_time=start,
        end_time=end,
        moved_to_history=False,
        history_note="Created manually. AI will manage this event."
    )

    return JsonResponse({"message": "Event created"}, status=201)



@csrf_exempt
def delete_event(request, event_id):
    CalendarEvent.objects.filter(id=event_id).delete()
    return JsonResponse({"message": "Event deleted"})


# =========================
# CHAT API
# =========================
@csrf_exempt
def chat_api(request):
    if request.method != "POST":
        return JsonResponse({"error": "Invalid method"}, status=405)

    data = json.loads(request.body)
    user_message = data.get("message", "").strip()

    # Save user message
    ChatMessage.objects.create(
    user=request.user,
    role="user",
    content=user_message
)


    # Load recent memory
    recent = ChatMessage.objects.order_by("-created_at")[:10]
    recent = reversed(recent)

    memory_context = ""
    for m in recent:
        who = "User" if m.role == "user" else "Assistant"
        memory_context += f"{who}: {m.content}\n"

    intent = parse_task_intent(user_message)
    reply = ""

        # =========================
    # CREATE TASK / SCHEDULE
    # =========================
    if intent.get("intent") in ["create_task", "create"]:
        try:
            title = intent.get("title", "").strip()
            kind = intent.get("kind")

            raw_datetime = intent.get("datetime")

            message = user_message.lower()
            title_lower = title.lower()

            # 🧠 Decide kind if missing
            if not kind:
                schedule_words = [
                    "schedule", "calendar", "add to calendar",
                    "meeting", "appointment", "event",
                    "call", "gym", "class"
                ]
                if any(w in message for w in schedule_words) or any(w in title_lower for w in schedule_words):
                    kind = "schedule"
                else:
                    kind = "task"

            # ❗ SCHEDULE MUST HAVE TIME — NEVER GUESS
            if kind == "schedule":
                if not raw_datetime or len(raw_datetime.split()) < 2:
                    reply = (
                        "⏰ What time should I schedule this? "
                        "Please tell me the time (for example: 9am)."
                    )
                    ChatMessage.objects.create(
                    user=request.user,
                    role="assistant",
                    content=reply
                    )

                    return JsonResponse({"reply": reply})

            # 🔹 Parse datetime as PH time (EXACT user intent)
            tz = get_current_timezone()
            due_time = datetime.strptime(
                raw_datetime, "%Y-%m-%d %H:%M"
            ).replace(tzinfo=tz)

            # ⛔ If user explicitly chose a past time, ASK — do NOT override
            if due_time < now():
                reply = (
                    "⏰ That time is already in the past. "
                    "Do you want me to schedule it for tomorrow at the same time?"
                )
                ChatMessage.objects.create(
                user=request.user,
                role="assistant",
                content=reply
                )

                return JsonResponse({"reply": reply})

            # ⚠️ Conflict detection for schedules
            if kind == "schedule":
                conflicts = CalendarEvent.objects.filter(
                    start_time__lt=due_time + timedelta(hours=1),
                    end_time__gt=due_time,
                    moved_to_history=False
                )

                if conflicts.exists():
                    conflict_list = ", ".join(e.title for e in conflicts)
                    reply = (
                        f"⚠️ This conflicts with: {conflict_list}. "
                        "Do you want me to schedule it anyway or suggest another time?"
                    )
                    ChatMessage.objects.create(
                    user=request.user,
                    role="assistant",
                    content=reply
                   )

                    return JsonResponse({"reply": reply})

                # ✅ Create scheduled task + calendar event
                task = Task.objects.create(
                    user=request.user, 
                    title=title,
                    due_time=due_time,
                    is_scheduled=True,
                    ai_reason="Scheduled via assistant chat."
                )

                CalendarEvent.objects.create(
                    user=request.user, 
                    task=task,
                    title=task.title,
                    start_time=due_time,
                    end_time=due_time + timedelta(hours=1),
                    history_note="Scheduled via chat"
                )

                reply = (
                    f"📅 I scheduled **{task.title}** for "
                    f"{localtime(due_time).strftime('%B %d at %I:%M %p')}."
                )

            else:
                # ✅ Normal task (time respected exactly)
                Task.objects.create(
                    user=request.user,
                    title=title,
                    due_time=due_time,
                    ai_reason="Created via assistant chat."
                )
                reply = f"📝 I added **{title}** to your tasks."

        except Exception:
            reply = "I couldn’t understand the time. Can you rephrase?"

    # =========================
    # RESCHEDULE TASK / SCHEDULE
    # =========================
    elif intent.get("intent") in ["reschedule_task", "reschedule"]:
        title = intent.get("title")

        if not title:
            reply = "Which task or schedule do you want me to reschedule?"
        else:
            tasks = Task.objects.filter(
                user=request.user,
                title__icontains=title,
                completed=False,
                moved_to_history=False
            )

            if tasks.count() > 1:
                reply = (
                    "I found multiple items:\n"
                    + "\n".join(f"- {t.title}" for t in tasks)
                    + "\nWhich one do you mean?"
                )
            elif tasks.count() == 0:
                reply = "I couldn’t find that task."
            else:
                task = tasks.first()
                tz = get_current_timezone()
                new_time = datetime.strptime(
                    intent["datetime"], "%Y-%m-%d %H:%M"
                ).replace(tzinfo=tz)



                if new_time < now():
                    reply = (
                        "⏰ The time you chose is already in the past. "
                        "Do you want to move it to tomorrow at the same time?"
                    )
                    ChatMessage.objects.create(
                    user=request.user,
                    role="assistant",
                    content=reply
                    )

                    return JsonResponse({"reply": reply})

                # ✅ Only runs if time is VALID
                task.due_time = new_time
                task.ai_reason = "Rescheduled via assistant chat."
                task.save()

                if hasattr(task, "calendar_event"):
                    event = task.calendar_event
                    event.start_time = new_time
                    event.end_time = new_time + timedelta(hours=1)
                    event.save()

                reply = (
                    f"🔄 I rescheduled **{task.title}** to "
                    f"{localtime(new_time).strftime('%I:%M %p')}."
                )

    # =========================
    # DELETE TASK / SCHEDULE
    # =========================
    elif intent.get("intent") in ["delete_task", "delete"]:
        title = intent.get("title")

        if not title:
            reply = "Which task or schedule do you want me to delete?"
        else:
            tasks = Task.objects.filter(
                user=request.user,
                title__icontains=title,
                completed=False,
                moved_to_history=False
            )

            if tasks.count() > 1:
                reply = (
                    "I found multiple items:\n"
                    + "\n".join(f"- {t.title}" for t in tasks)
                    + "\nWhich one do you want to delete?"
                )
            elif tasks.count() == 0:
                reply = "I couldn’t find that task."
            else:
                task = tasks.first()
                if hasattr(task, "calendar_event"):
                    task.calendar_event.delete()
                task.delete()
                reply = f"🗑 **{task.title}** has been deleted."
    # =========================
    # CHAT MODE (HUMAN + SYSTEM-AWARE)
    # =========================
    elif intent.get("intent") == "chat":
        message = user_message.lower()

        # =========================
        # CURRENT TIME (PH TIME)
        # =========================
        if "time" in message and "now" in message:
            reply = (
                "🕒 Current Philippine time is "
                f"{localtime(now()).strftime('%I:%M %p')}"
            )

        # =========================
        # TODAY'S SCHEDULE
        # =========================
        elif "schedule today" in message or "my schedule today" in message:
            today = now().date()
            events = CalendarEvent.objects.filter(
                user=request.user,
                start_time__date=today,
                moved_to_history=False
            ).order_by("start_time")

            if not events.exists():
                reply = "📅 You have no scheduled items today."
            else:
                reply = "📅 Here’s your schedule today:\n"
                for e in events:
                    reply += (
                        f"- {e.title} at "
                        f"{localtime(e.start_time).strftime('%I:%M %p')}\n"
                    )

        # =========================
        # LIST ALL TASKS
        # =========================
        elif "task" in message or "tasks" in message:
            tasks = Task.objects.filter(
                user=request.user,
                completed=False,
                moved_to_history=False,
                is_scheduled=False
            ).order_by("due_time")

            if not tasks.exists():
                reply = "📝 You have no active tasks."
            else:
                reply = "📝 Here are your current tasks:\n"
                for t in tasks:
                    reply += (
                        f"- {t.title} (due "
                        f"{localtime(t.due_time).strftime('%Y-%m-%d %I:%M %p')})\n"
                    )

        # =========================
        # LIST ALL SCHEDULES
        # =========================
        elif "schedule" in message or "calendar" in message:
            events = CalendarEvent.objects.filter(
                user=request.user,
                moved_to_history=False
            ).order_by("start_time")

            if not events.exists():
                reply = "📅 You have no scheduled items."
            else:
                reply = "📅 Here’s your schedule:\n"
                for e in events:
                    reply += (
                        f"- {e.title} on "
                        f"{localtime(e.start_time).strftime('%Y-%m-%d %I:%M %p')}\n"
                    )

        # =========================
        # FALLBACK NATURAL CHAT
        # =========================
        else:
            reply = chat_with_ai(
                user_message=user_message,
                context=memory_context
            )


    # Save assistant reply
    ChatMessage.objects.create(
    user=request.user,
    role="assistant",
    content=reply
   )

    return JsonResponse({"reply": reply})



@csrf_exempt
def delete_history_task(request, task_id):
    Task.objects.filter(id=task_id, moved_to_history=True).delete()
    return JsonResponse({"message": "History task deleted"})


@csrf_exempt
def delete_history_event(request, event_id):
    CalendarEvent.objects.filter(id=event_id, moved_to_history=True).delete()
    return JsonResponse({"message": "History event deleted"})


@csrf_exempt
def chat_upload(request):
    if request.method != "POST":
        return JsonResponse({"error": "Invalid method"}, status=405)

    uploaded_file = request.FILES.get("file")
    if not uploaded_file:
        return JsonResponse({"reply": "No file received."})

    # Save file
    file_path = default_storage.save(
        f"chat_uploads/{uploaded_file.name}",
        uploaded_file
    )

    # 🔑 GET REAL FILE SYSTEM PATH (THIS FIXES EVERYTHING)
    absolute_path = default_storage.path(file_path)

    # Call AI with LOCAL FILE PATH (NOT URL)
    ai_reply = chat_with_ai(
        user_message="Analyze the uploaded file and extract tasks or schedules.",
        extracted_file_url=absolute_path
    )


    file_url = default_storage.url(file_path)
    file_type = "image" if uploaded_file.content_type.startswith("image") else "file"

    # 2️⃣ Save user message with file
    ChatMessage.objects.create(
        user=request.user,
        role="user",
        content="",
        file=file_path,
        file_type=file_type
    )

    # 3️⃣ Ask AI to READ the image/file (VISION MODEL)
    ai_reply = chat_with_ai(
        user_message="Analyze the uploaded file and extract tasks or schedules.",
        extracted_file_url=file_url
    )

    # 4️⃣ Save AI reply into chat
    ChatMessage.objects.create(
        user=request.user,
        role="assistant",
        content=ai_reply
    )

    return JsonResponse({
        "reply": ai_reply,
        "file_url": file_url,
        "file_type": file_type
    })
    
# voice mode 

@csrf_exempt
@login_required(login_url="/auth/")
def chat_tts(request):
    if request.method != "POST":
        return JsonResponse({"error": "Invalid method"}, status=405)

    try:
        data = json.loads(request.body)
        text = data.get("text", "").strip()

        if not text:
            return JsonResponse({"error": "No text provided"}, status=400)

        # ✅ VALID VOICE — NOT "female"
        response = client.audio.speech.create(
            model="gpt-4o-mini-tts-2025-12-15",
            voice="nova",     # ⭐ FIX IS HERE
            input=text
        )

        audio_bytes = response.read()

        return HttpResponse(
            audio_bytes,
            content_type="audio/mpeg"
        )

    except Exception as e:
        print("TTS ERROR:", e)
        return JsonResponse({"error": "TTS failed"}, status=500)

    
@csrf_exempt
@login_required(login_url="/auth/")
def chat_stt(request):
    if request.method != "POST":
        return JsonResponse({"error": "Invalid method"}, status=405)

    audio_file = request.FILES.get("audio")
    if not audio_file:
        return JsonResponse({"error": "No audio received"}, status=400)

    # 🔑 Save audio temporarily
    with tempfile.NamedTemporaryFile(delete=False, suffix=".webm") as tmp:
        for chunk in audio_file.chunks():
            tmp.write(chunk)
        temp_path = tmp.name

    try:
        # 🔑 Open as REAL FILE (OpenAI requirement)
        with open(temp_path, "rb") as audio:
            response = client.audio.transcriptions.create(
                model="gpt-4o-mini-transcribe-2025-12-15",
                file=audio
            )

        text = response.text.strip()

        return JsonResponse({"text": text})

    except Exception as e:
        return JsonResponse({
            "error": "STT failed",
            "detail": str(e)
        }, status=500)

    finally:
        # 🧹 Cleanup temp file
        if os.path.exists(temp_path):
            os.remove(temp_path)