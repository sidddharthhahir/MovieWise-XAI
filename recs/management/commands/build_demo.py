"""Build the public demo data on YOUR machine (needs Ollama running).

    python manage.py build_demo --likes "Inception,Interstellar,The Dark Knight"

1. Creates/updates the shared 'demo' account and rates the given movies 5/5
   (default: the 5 best-rated movies in your catalog).
2. Writes demo/fixture.json: the movie catalog + the demo account + its ratings.
3. Asks your local Llama 3.2 (via Ollama) for an explanation of every movie
   for that demo profile and records them in demo/explanations.json.

Commit the demo/ folder; Render loads it at build time.
"""
import os
import re

from django.contrib.auth.models import User
from django.core import serializers
from django.core.management.base import BaseCommand
from django.conf import settings
from pathlib import Path

from core.models import Movie, Rating, UserOnboarding


class Command(BaseCommand):
    help = "Build demo/fixture.json and demo/explanations.json for the public demo"

    def add_arguments(self, p):
        p.add_argument("--likes", default="", help="comma-separated movie titles the demo profile loves")
        p.add_argument("--max", type=int, default=150, help="max movies to record explanations for")

    def handle(self, *a, **o):
        out = Path(settings.BASE_DIR) / "demo"
        out.mkdir(exist_ok=True)
        if not Movie.objects.exists():
            self.stderr.write("No movies yet: run tmdb_ingest first.")
            return

        user, _ = User.objects.get_or_create(username=settings.DEMO_USERNAME)
        user.set_unusable_password()
        user.save()
        Rating.objects.filter(user=user).delete()
        titles = [t.strip() for t in o["likes"].split(",") if t.strip()]
        movies = [Movie.objects.filter(title__iexact=t).first() for t in titles]
        movies = [m for m in movies if m]
        if not movies:
            movies = list(Movie.objects.order_by("-vote", "-popularity")[:5])
        for m in movies:
            Rating.objects.create(user=user, movie=m, value=5)
        ob, _ = UserOnboarding.objects.get_or_create(user=user)
        ob.completed, ob.ratings_count = True, len(movies)
        ob.save()
        self.stdout.write("Demo profile loves: " + ", ".join(m.title for m in movies))

        objs = list(Movie.objects.all()) + [user] + list(Rating.objects.filter(user=user)) + [ob]
        fixture = serializers.serialize("json", objs, indent=1)
        # The demo user is the only object with a password field. "!" alone is still an
        # unusable password, without the random string that looks like a leaked secret.
        fixture = re.sub(r'("password": )"[^"]*"', r'\1"!"', fixture)
        (out / "fixture.json").write_text(fixture, "utf-8")
        self.stdout.write("Wrote demo/fixture.json (%d movies)" % Movie.objects.count())

        os.environ["MOVIEWISE_RECORD"] = "1"
        from rest_framework.test import APIRequestFactory, force_authenticate
        from recs.views import natural_explanation
        rf = APIRequestFactory()
        done = 0
        for m in Movie.objects.all()[: o["max"]]:
            req = rf.get("/api/natural-explanation/", {"movie_id": m.id})
            force_authenticate(req, user=user)
            res = natural_explanation(req)
            kind = getattr(res, "data", {}).get("type", "?")
            done += kind == "llm_with_xai_and_rag"
            self.stdout.write("  %-40s %s" % (m.title[:40], kind))
        self.stdout.write("Recorded %d Llama explanations in demo/explanations.json" % done)
        if not done:
            self.stderr.write("No Llama explanations recorded: is Ollama running with llama3.2?")
