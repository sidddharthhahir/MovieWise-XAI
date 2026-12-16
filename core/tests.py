"""Tests for the public-demo helpers (recorded explanations)."""
import os
import tempfile
from pathlib import Path
from unittest import mock

from django.test import TestCase

from core import demo


class CacheKeyTests(TestCase):
    def test_uses_the_movie_title_not_the_whole_prompt(self):
        ctx = "Movie: 'Orbit' (Rating 7.4/10, 2021). Overview: an astronaut drifts..."
        self.assertEqual(demo.cache_key("likes sci-fi", ctx), "likes sci-fi || Orbit")

    def test_falls_back_to_the_start_of_the_context(self):
        self.assertEqual(demo.cache_key(" u ", "no title here"), "u || no title here")


class RecordTests(TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.path = Path(self.tmp.name) / "explanations.json"
        patches = [mock.patch.object(demo, "CACHE_PATH", self.path), mock.patch.object(demo, "_cache", None)]
        for p in patches:
            p.start()
            self.addCleanup(p.stop)
        self.addCleanup(self.tmp.cleanup)

    def test_does_not_write_unless_recording_is_switched_on(self):
        with mock.patch.dict(os.environ, {"MOVIEWISE_RECORD": ""}):
            demo.record("u", "Movie: 'Orbit' (Rating", "text")
        self.assertFalse(self.path.exists())

    def test_recorded_explanation_can_be_read_back(self):
        with mock.patch.dict(os.environ, {"MOVIEWISE_RECORD": "1"}):
            demo.record("u", "Movie: 'Orbit' (Rating", "Because you loved Star Voyage.")
        self.assertEqual(demo.recorded("u", "Movie: 'Orbit' (Rating"), "Because you loved Star Voyage.")
