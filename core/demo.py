"""Public demo helpers: auto sign-in and recorded Llama explanations."""
import json
import os
import re
from pathlib import Path

from django.conf import settings
from django.contrib.auth import login
from django.contrib.auth.models import User

CACHE_PATH = Path(settings.BASE_DIR) / "demo" / "explanations.json"
_cache = None


class DemoLoginMiddleware:
    """Signs every visitor in to the shared demo account (MOVIEWISE_DEMO=1)."""

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        if not request.user.is_authenticated and not request.path.startswith("/admin"):
            user = User.objects.filter(username=settings.DEMO_USERNAME).first()
            if user is not None:
                login(request, user, backend="django.contrib.auth.backends.ModelBackend")
        return self.get_response(request)


def cache_key(user_context, movie_context):
    m = re.search(r"Movie: '(.*?)' \(Rating", movie_context or "")
    title = m.group(1) if m else (movie_context or "")[:120]
    return (user_context or "").strip() + " || " + title


def _load():
    global _cache
    if _cache is None:
        try:
            _cache = json.loads(CACHE_PATH.read_text("utf-8"))
        except (OSError, ValueError):
            _cache = {}
    return _cache


def recorded(user_context, movie_context):
    return _load().get(cache_key(user_context, movie_context))


def record(user_context, movie_context, text):
    if os.getenv("MOVIEWISE_RECORD") not in ("1", "true", "yes") or not text:
        return
    data = _load()
    data[cache_key(user_context, movie_context)] = text
    CACHE_PATH.parent.mkdir(parents=True, exist_ok=True)
    CACHE_PATH.write_text(json.dumps(data, indent=2, ensure_ascii=False), "utf-8")


def context(request):
    """Template context for the demo welcome card (MOVIEWISE_DEMO=1 only)."""
    from core.models import Rating
    loves = list(Rating.objects.filter(user__username=settings.DEMO_USERNAME, value__gte=4)
                 .select_related("movie").order_by("id").values_list("movie__title", flat=True))
    return {"DEMO": True, "DEMO_LOVES": loves,
            "PORTFOLIO_URL": "https://claude.ai/artifact/X82yznqKVPJRT4dsMwK7ae"}
