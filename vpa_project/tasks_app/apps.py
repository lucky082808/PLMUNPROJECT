from django.apps import AppConfig
import os


class TasksAppConfig(AppConfig):
    name = "tasks_app"

    def ready(self):
        if os.environ.get("RUN_MAIN") != "true":
            return

        from .services.scheduler import start_scheduler
        start_scheduler()
