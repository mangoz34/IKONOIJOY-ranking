"""Persistence and aggregation for completed rankings and bookmarks."""

import json
from collections import Counter

from django.db.models import Count

from ranking.models import UserChoice


def record_user_choice(session_id, oshi, names, full_ranking):
    choice, _ = UserChoice.objects.get_or_create(
        submission_key=session_id,
        defaults={
            "session_id": session_id,
            "love": oshi[0],
            "me": oshi[1],
            "joy": oshi[2],
            "song": json.dumps(names, ensure_ascii=False),
            "full_song": full_ranking,
        },
    )
    return json.loads(choice.song), choice.full_song


def get_oshi_statistics():
    result = {}
    for field in ("love", "me", "joy"):
        stats = (
            UserChoice.objects.exclude(**{f"{field}__in": [""]})
            .filter(**{f"{field}__isnull": False})
            .values(field)
            .annotate(count=Count("id"))
            .order_by("-count", field)
        )
        result[f"oshi_{field}"] = [
            {"name": row[field], "count": row["count"]} for row in stats
        ]

    song_counts = Counter()
    for stored in UserChoice.objects.values_list("song", flat=True).iterator():
        try:
            songs = json.loads(stored) if stored else []
        except (json.JSONDecodeError, TypeError):
            continue
        if isinstance(songs, list):
            song_counts.update(song for song in songs if isinstance(song, str) and song)
    result["song_list"] = [
        {"name": name, "count": count} for name, count in song_counts.most_common()
    ]
    return result
