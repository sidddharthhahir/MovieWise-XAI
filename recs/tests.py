"""Tests for the recommender and its explanation scores.

Run with: python manage.py test
They use an in-memory catalogue and never call TMDB, LightFM or Ollama.
"""
import os
from unittest import mock

from django.contrib.auth.models import User
from django.test import TestCase

from core.models import Movie, Rating
from recs.lightfm_pipeline import (
    _top_unrated,
    content_based_recommendations,
    recommender_mode,
)
from recs.views import _simple_explain


def movie(title, overview, vote=7.0, popularity=10.0):
    return Movie.objects.create(title=title, overview=overview, vote=vote, popularity=popularity)


class TopUnratedTests(TestCase):
    def test_drops_rated_items_and_keeps_k(self):
        ranked = [1, 2, 3, 4, 5, 6]
        self.assertEqual(_top_unrated(ranked, rated_ids={2, 3}, k=3), [1, 4, 5])

    def test_returns_fewer_when_candidates_run_out(self):
        self.assertEqual(_top_unrated([1, 2], rated_ids={1}, k=5), [2])


class ContentBasedRecommendationTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user("viewer", password="unused-in-tests")
        self.space_a = movie("Star Voyage", "astronauts travel through space to a distant planet")
        self.space_b = movie("Orbit", "astronauts drift through space after their station fails near a distant planet")
        self.romance = movie("Paris Letters", "two strangers fall in love through letters in Paris")
        self.cooking = movie("Kitchen Wars", "rival chefs compete in a cooking show", vote=6.0)

    def rate(self, film, value):
        Rating.objects.create(user=self.user, movie=film, value=value)

    def test_empty_catalogue_returns_nothing(self):
        Movie.objects.all().delete()
        self.assertEqual(content_based_recommendations(self.user.id), [])

    def test_without_ratings_falls_back_to_quality_and_popularity(self):
        top = movie("Blockbuster", "a big summer film", vote=9.0, popularity=90.0)
        recs = content_based_recommendations(self.user.id, k=2)
        self.assertEqual(recs[0], top)
        self.assertEqual(len(recs), 2)

    def test_similar_film_ranks_above_unrelated_ones(self):
        self.rate(self.space_a, 5)
        recs = content_based_recommendations(self.user.id, k=3)
        self.assertEqual(recs[0], self.space_b)

    def test_never_recommends_a_film_the_user_already_rated(self):
        self.rate(self.space_a, 5)
        self.rate(self.cooking, 1)
        recs = content_based_recommendations(self.user.id, k=10)
        self.assertNotIn(self.space_a, recs)
        self.assertNotIn(self.cooking, recs)

    def test_respects_k(self):
        self.rate(self.space_a, 5)
        self.assertEqual(len(content_based_recommendations(self.user.id, k=1)), 1)

    def test_a_viral_unrelated_title_does_not_outrank_a_similar_one(self):
        # Regression: raw TMDB popularity (often in the hundreds) used to let a barely related
        # but viral title (one shared word) outrank a genuinely similar film.
        movie("Viral Hit", "a dance challenge goes viral in a small town, filmed in space", vote=7.0, popularity=500.0)
        self.rate(self.space_a, 5)
        recs = content_based_recommendations(self.user.id, k=3)
        self.assertEqual(recs[0], self.space_b)

    def test_only_low_ratings_fall_back_to_popularity(self):
        self.rate(self.romance, 2)
        recs = content_based_recommendations(self.user.id, k=3)
        self.assertNotIn(self.romance, recs)
        self.assertEqual(len(recs), 3)


class RecommenderModeTests(TestCase):
    def test_content_mode_from_environment(self):
        with mock.patch.dict(os.environ, {"MOVIEWISE_RECOMMENDER": "Content"}):
            self.assertEqual(recommender_mode(), "content")

    def test_auto_by_default(self):
        with mock.patch.dict(os.environ, {}, clear=False):
            os.environ.pop("MOVIEWISE_RECOMMENDER", None)
            self.assertEqual(recommender_mode(), "auto")


class SimpleExplanationTests(TestCase):
    def test_contributions_add_up_to_the_score(self):
        score, parts = _simple_explain(vote=8.0, popularity=50.0, max_popularity=100.0)
        self.assertAlmostEqual(score, 0.6 * 0.8 + 0.4 * 0.5)
        self.assertAlmostEqual(sum(p["contribution"] for p in parts), score, places=3)
        self.assertEqual([p["weight"] for p in parts], [0.6, 0.4])

    def test_missing_values_count_as_zero(self):
        score, _ = _simple_explain(vote=None, popularity=None, max_popularity=0)
        self.assertEqual(score, 0)


class RecommendationsEndpointTests(TestCase):
    def test_returns_content_recommendations_for_the_signed_in_user(self):
        user = User.objects.create_user("api-user", password="unused-in-tests")
        liked = movie("Star Voyage", "astronauts travel through space to a distant planet")
        similar = movie("Orbit", "an astronaut drifts in space after the station fails")
        movie("Paris Letters", "two strangers fall in love through letters in Paris")
        Rating.objects.create(user=user, movie=liked, value=5)
        self.client.force_login(user)

        with mock.patch.dict(os.environ, {"MOVIEWISE_RECOMMENDER": "content"}):
            res = self.client.get("/api/recommendations/?k=2")

        self.assertEqual(res.status_code, 200)
        data = res.json()
        self.assertEqual(data[0]["title"], similar.title)
        self.assertTrue(all(item["source"] == "content" for item in data))
        self.assertNotIn(liked.title, [item["title"] for item in data])
