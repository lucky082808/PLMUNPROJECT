from openai import OpenAI
from django.conf import settings
import json

client = OpenAI(api_key=settings.OPENAI_API_KEY)


def parse_task_intent(user_message):
    """
    Extracts task-related intent from natural language.

    Supported intents:
    - create_task
    - reschedule_task
    - delete_task
    - chat

    ALWAYS returns JSON.
    """

    system_prompt = (
        "You are an intent extraction engine for a task management assistant.\n\n"
        "The user's timezone is Asia/Manila (UTC+8).\n"
        "ALL times you mention must be Philippine Time.\n"
        "NEVER mention UTC.\n"
        "If a time is given, assume it is PH time.\n"

        "Your job is to read the user's message and return JSON ONLY.\n"
        "Do not explain. Do not add text outside JSON.\n\n"

        "You must detect one of these intents:\n"
        "- create_task\n"
        "- reschedule_task\n"
        "- delete_task\n"
        "- chat\n\n"

        "Rules:\n"
        "- The user may use casual language.\n"
        "- Convert vague time expressions into exact datetime.\n"
        "- Use TODAY as the reference date.\n"
        "- If time is vague:\n"
        "  • morning → 08:00\n"
        "  • afternoon → 13:00\n"
        "  • evening → 18:00\n"
        "  • later → same day if time given\n\n"

        "JSON formats:\n\n"

        "CREATE TASK:\n"
        "{\n"
        '  "intent": "create_task",\n'
        '  "title": "task title",\n'
        '  "datetime": "YYYY-MM-DD HH:MM"\n'
        "}\n\n"

        "RESCHEDULE TASK:\n"
        "{\n"
        '  "intent": "reschedule_task",\n'
        '  "title": "task title",\n'
        '  "datetime": "YYYY-MM-DD HH:MM"\n'
        "}\n\n"

        "DELETE TASK:\n"
        "{\n"
        '  "intent": "delete_task",\n'
        '  "title": "task title"\n'
        "}\n\n"

        "CHAT (no task action):\n"
        '{ "intent": "chat" }\n\n'

        "Examples:\n\n"

        "User: create me a task jogging tomorrow at 5pm\n"
        "{ \"intent\": \"create_task\", \"title\": \"jogging\", \"datetime\": \"YYYY-MM-DD 17:00\" }\n\n"

        "User: i have meeting later 5:10pm\n"
        "{ \"intent\": \"create_task\", \"title\": \"meeting\", \"datetime\": \"YYYY-MM-DD 17:10\" }\n\n"

        "User: move jogging to tomorrow 6pm\n"
        "{ \"intent\": \"reschedule_task\", \"title\": \"jogging\", \"datetime\": \"YYYY-MM-DD 18:00\" }\n\n"

        "User: delete my jogging task\n"
        "{ \"intent\": \"delete_task\", \"title\": \"jogging\" }\n\n"

        "User: how is my schedule today?\n"
        "{ \"intent\": \"chat\" }"
    )

    response = client.chat.completions.create(
        model="gpt-4o-mini",
        messages=[
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_message},
        ],
        temperature=0
    )

    content = response.choices[0].message.content.strip()

    try:
        return json.loads(content)
    except json.JSONDecodeError:
        # Safety fallback
        return {"intent": "chat"}
