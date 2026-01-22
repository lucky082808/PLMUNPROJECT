from .models import UserPreference

def update_preferences(completion_hour):
    pref, _ = UserPreference.objects.get_or_create(id=1)
    pref.preferred_start_hour = (
        pref.preferred_start_hour + completion_hour
    ) // 2
    pref.save()

