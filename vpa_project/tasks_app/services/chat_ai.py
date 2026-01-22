from openai import OpenAI
from django.conf import settings
import re
import base64
import os

# Initialize OpenAI client
client = OpenAI(api_key=settings.OPENAI_API_KEY)


def chat_with_ai(
    user_message,
    context=None,
    extracted_text=None,
    extracted_file_url=None
):
    """
    Core AI brain for the Virtual Personal Assistant (Assistie)

    user_message        : str
    context             : optional string with system context (tasks, dashboard, history)
    extracted_text      : optional text extracted from image/file
    extracted_file_url  : optional local file path or URL for vision models
    """

    # =========================
    # MODE 0: VISION FILE / IMAGE ANALYSIS (NO OCR)
    # =========================
    if extracted_file_url:
        try:
            # 🔑 Read image bytes (LOCAL FILE)
            if extracted_file_url.startswith("http"):
                # Optional: public URL case
                import requests
                image_bytes = requests.get(extracted_file_url).content
            else:
                # Local file path
                with open(extracted_file_url, "rb") as f:
                    image_bytes = f.read()

            image_base64 = base64.b64encode(image_bytes).decode("utf-8")

            system_prompt = (
                "You are a virtual personal assistant name Assistie.\n\n"
                "The user uploaded an image or document.\n"
                "You can SEE the image.\n\n"
                "Your job:\n"
                "- Identify possible tasks or schedules\n"
                "- Extract dates and times (Philippine Time)\n"
                "- Understand context and intent\n\n"
                "DO NOT create anything automatically.\n"
                "DO NOT return JSON.\n\n"
                "Return a clear, human-readable summary.\n"
                "End by asking the user what they want to do.\n"
            )

            messages = [
                {"role": "system", "content": system_prompt},
                {
                    "role": "user",
                    "content": [
                        {"type": "text", "text": user_message or "Analyze this image."},
                        {
                            "type": "input_image",
                            "image_base64": image_base64
                        }
                    ]
                }
            ]

        except Exception:
            return (
                "❌ I couldn’t read the uploaded image.\n"
                "Please try uploading it again."
            )

    # =========================
    # MODE 1: IMAGE / FILE ANALYSIS (TEXT ALREADY EXTRACTED)
    # =========================
    elif extracted_text:
        system_prompt = (
            "You are a virtual personal assistant.\n\n"
            "The user uploaded an image or document.\n"
            "Your job is to analyze the extracted text and identify:\n"
            "- Possible tasks\n"
            "- Possible schedules\n"
            "- Dates and times (if any)\n\n"
            "DO NOT create anything automatically.\n"
            "DO NOT return JSON.\n\n"
            "Return a clear, human-readable summary.\n"
            "End by asking the user what they want to do.\n\n"
            "Extracted text:\n"
            f"{extracted_text}"
        )

        messages = [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_message or "Analyze this content."}
        ]

    # =========================
    # MODE DETECTION (COMMAND VS CHAT)
    # =========================
    else:
        command_keywords = [
            "add", "create", "schedule", "set",
            "reschedule", "move", "delete", "remove"
        ]

        is_command = any(
            re.search(rf"\b{k}\b", user_message.lower())
            for k in command_keywords
        )

        # =========================
        # MODE 2: COMMAND / INTENT EXTRACTION (JSON)
        # =========================
        if is_command:
            system_prompt = (
                "You are an intent extraction engine for a virtual personal assistant.\n\n"
                "The user's timezone is Asia/Manila (UTC+8).\n"
                "ALL times are Philippine Time.\n"
                "NEVER mention UTC.\n"
                "Use TODAY as the reference date.\n\n"

                "Your job is to read the user's message and return JSON ONLY.\n"
                "Do not explain. Do not add text outside JSON.\n\n"

                "You must determine:\n"
                "- What action the user wants\n"
                "- Whether it is a TASK or a SCHEDULE\n"
                "- The title\n"
                "- The datetime (if applicable)\n\n"

                "Intents:\n"
                "- create\n"
                "- reschedule\n"
                "- delete\n"
                "- chat\n\n"

                "Kinds:\n"
                "- task → things to do (reminders, todos)\n"
                "- schedule → calendar-based activities (meetings, events, appointments)\n\n"

                "Rules:\n"
                "- Infer kind from meaning, not keywords only.\n"
                "- Natural language is expected.\n\n"

                "Datetime rules:\n"
                "- Convert vague time expressions into exact datetime.\n"
                "- morning → 08:00\n"
                "- afternoon → 13:00\n"
                "- evening → 18:00\n"
                "- night → 20:00\n\n"

                "JSON formats:\n\n"

                "CREATE:\n"
                "{\n"
                '  "intent": "create",\n'
                '  "kind": "task|schedule",\n'
                '  "title": "title",\n'
                '  "datetime": "YYYY-MM-DD HH:MM"\n'
                "}\n\n"

                "RESCHEDULE:\n"
                "{\n"
                '  "intent": "reschedule",\n'
                '  "title": "title",\n'
                '  "datetime": "YYYY-MM-DD HH:MM"\n'
                "}\n\n"

                "DELETE:\n"
                "{\n"
                '  "intent": "delete",\n'
                '  "title": "title"\n'
                "}\n\n"

                "CHAT:\n"
                '{ "intent": "chat" }\n\n'
            )

            messages = [{"role": "system", "content": system_prompt}]

            if context:
                messages.append({
                    "role": "system",
                    "content": f"Context:\n{context}"
                })

            messages.append({
                "role": "user",
                "content": user_message
            })

        # =========================
        # MODE 3: NATURAL HUMAN CHAT
        # =========================
        else:
            system_prompt = (
                "You are a friendly, intelligent virtual personal assistant.\n\n"
                "You can chat naturally like a human.\n"
                "You are aware of the user's dashboard, tasks, schedules, manage and history pages.\n"
                "You can answer questions about what the user has, what is coming up, and how to use the system.\n\n"
                "Be helpful, concise, and natural.\n"
                "Do NOT return JSON.\n"
            )

            messages = [{"role": "system", "content": system_prompt}]

            if context:
                messages.append({
                    "role": "system",
                    "content": f"Current user context:\n{context}"
                })

            messages.append({
                "role": "user",
                "content": user_message
            })

    # =========================
    # OPENAI CALL
    # =========================
    try:
        response = client.chat.completions.create(
            model="gpt-4.1-2025-04-14",
            messages=messages,
            temperature=0.4 if extracted_file_url or extracted_text else 0.6,
            max_tokens=500
        )

        return response.choices[0].message.content.strip()

    except Exception:
        return (
            "Sorry, I had trouble thinking just now 🤖\n"
            "Please try again in a moment."
        )
