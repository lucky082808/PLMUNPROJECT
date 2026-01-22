from openai import OpenAI
from django.conf import settings
import json

# Create OpenAI client (new SDK)
client = OpenAI(api_key=settings.OPENAI_API_KEY)


def parse_task(text: str) -> dict:
    """
    Uses AI to extract task title and due time from natural language.
    Returns a Python dictionary.
    """

    prompt = (
        "Extract task information from the text below.\n"
        "Return STRICT JSON with keys:\n"
        "- title (string)\n"
        "- due_time (ISO format or null)\n\n"
        f"Text: {text}"
    )

    response = client.chat.completions.create(
        model="gpt-4o-mini",
        messages=[
            {"role": "user", "content": prompt}
        ]
    )

    # AI response text
    content = response.choices[0].message.content

    # Convert JSON string → Python dict
    return json.loads(content)


def generate_task_suggestion(task_title: str) -> str:
    """
    Generates an AI suggestion for the best time to complete a task.
    """

    prompt = (
        "Suggest the best time of day to complete this task "
        "based on general productivity habits.\n\n"
        f"Task: {task_title}"
    )

    response = client.chat.completions.create(
        model="gpt-4o-mini",
        messages=[
            {"role": "user", "content": prompt}
        ]
    )

    return response.choices[0].message.content
