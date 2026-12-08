import importlib.util
import pathlib
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location(
    "kodihome_playback", ROOT / "addon/resources/lib/kodihome/playback.py")
playback = importlib.util.module_from_spec(spec)
spec.loader.exec_module(playback)


class Clock:
    def __init__(self):
        self.value = 0.0

    def __call__(self):
        return self.value

    def advance(self, seconds):
        self.value += seconds


class PlaybackSessionTests(unittest.TestCase):
    def item(self, episode=1):
        return {"media_type": "episode", "show_title": "Example", "title": "Pilot",
                "season": 1, "episode": episode, "uniqueid": {"tmdb": "77"}}

    def test_stable_episode_keys_allow_multiple_episodes(self):
        first = playback.stable_item_key(self.item(1))
        second = playback.stable_item_key(self.item(2))
        self.assertNotEqual(first, second)
        self.assertEqual(first, "episode:tmdb:77:s01e01")

    def test_qualifies_after_thirty_seconds_of_real_forward_playback(self):
        clock = Clock()
        session = playback.PlaybackSession(self.item(), clock=clock)
        self.assertIsNone(session.sample(0, 100, 1))
        event = None
        for position in range(1, 32):
            clock.advance(1)
            event = session.sample(position, 100, 1) or event
        self.assertIsNotNone(event)
        self.assertFalse(event["completed"])

    def test_pause_buffer_and_seek_do_not_qualify(self):
        clock = Clock()
        session = playback.PlaybackSession(self.item(), clock=clock)
        session.sample(0, 100, 1)
        for _ in range(40):
            clock.advance(1)
            session.sample(0, 100, 0)
        clock.advance(1)
        session.sample(80, 100, 1)
        self.assertFalse(session.qualified)

    def test_ninety_percent_completes_and_duplicate_stop_is_ignored(self):
        session = playback.PlaybackSession(self.item(), clock=Clock())
        session.qualified = True
        self.assertTrue(session.stop(90, 100)["completed"])
        self.assertIsNone(session.stop(90, 100))

    def test_short_failed_playback_creates_no_record(self):
        clock = Clock()
        session = playback.PlaybackSession(self.item(), clock=clock)
        session.sample(0, 100, 1)
        clock.advance(5)
        session.sample(5, 100, 1)
        self.assertIsNone(session.stop(5, 100))

    def test_existing_resume_saves_seek_position_on_immediate_stop(self):
        session = playback.PlaybackSession(self.item(), clock=Clock(), qualified=True)
        session.sample(888, 1300, 1)
        event = session.stop(960, 1300)
        self.assertIsNotNone(event)
        self.assertEqual(event["position"], 960)
        self.assertFalse(event["completed"])

    def test_play_from_beginning_still_requires_thirty_seconds(self):
        session = playback.PlaybackSession(self.item(), clock=Clock(), qualified=False)
        session.sample(0, 1300, 1)
        self.assertIsNone(session.stop(5, 1300))

    def test_unsafe_stream_url_is_not_persisted(self):
        self.assertEqual(playback.safe_playback_path("https://temporary.example/stream.m3u8"), "")
        self.assertEqual(playback.safe_playback_path("plugin://plugin.video.umbrella/?action=play"),
                         "plugin://plugin.video.umbrella/?action=play")

    def test_metadata_provider_route_is_never_used_for_replay(self):
        self.assertEqual(playback.safe_saved_replay_path(
            "plugin://plugin.video.themoviedb.helper/?info=play&tmdb_id=456"), "")
        self.assertTrue(playback.safe_saved_replay_path(
            "plugin://plugin.video.umbrella/?action=play_Item&tmdb=456"))

    def test_next_episode_url_changes_only_explicit_episode_field(self):
        value = playback.next_episode_path(
            "plugin://plugin.video.umbrella/?action=play&season=2&episode=4&id=99", 2, 4)
        self.assertIn("season=2", value)
        self.assertIn("episode=5", value)
        self.assertEqual(playback.next_episode_path("plugin://x/?action=play&id=99", 2, 4), "")

    def test_umbrella_fallback_route_uses_saved_episode_identity(self):
        route = playback.umbrella_playback_path({
            "media_type": "episode", "title": "Episode One", "show_title": "Example Show",
            "year": 2026, "season": 38, "episode": 1,
            "metadata": {"uniqueid": {"tmdb": "999", "imdb": "tt999"},
                         "series_ids": {"tmdb": "456", "imdb": "tt123"},
                         "series_year": 1989},
        })
        self.assertIn("year=1989", route)
        self.assertNotIn("999", route)
        self.assertTrue(route.startswith("plugin://plugin.video.umbrella/?action=play_Item"))
        self.assertIn("tmdb=456", route)
        self.assertIn("season=38", route)
        self.assertIn("episode=1", route)
        self.assertIn("tvshowtitle=Example+Show", route)

    def test_episode_fallback_rejects_unverified_parent(self):
        self.assertEqual(playback.umbrella_playback_path({
            "media_type": "episode", "title": "Episode", "show_title": "Show",
            "year": 2026, "season": 38, "episode": 3,
            "metadata": {"uniqueid": {"tmdb": "999", "imdb": "tt999"}},
        }), "")

    def test_umbrella_fallback_requires_a_stable_provider_id(self):
        self.assertEqual(playback.umbrella_playback_path({
            "media_type": "movie", "title": "No Identity", "metadata": {},
        }), "")

    def test_queued_replacement_sorts_at_front_with_recent_completion(self):
        progress = [{"item_key": "older", "updated_at": 10},
                    {"item_key": "oldest", "updated_at": 1}]
        queued = [{"item_key": "replacement", "updated_at": 20}]
        rows = playback.ordered_continue_rows(progress, queued)
        self.assertEqual([(row["item_key"], is_next) for row, is_next in rows],
                         [("replacement", True), ("older", False), ("oldest", False)])

    def test_clean_umbrella_route_precedes_captured_resume_route(self):
        item = {"media_type": "movie", "title": "Example", "year": 2026,
                "metadata": {"uniqueid": {"tmdb": "456"}}}
        stale = "plugin://plugin.video.umbrella/?action=play_Item&tmdb=old"
        route = playback.preferred_umbrella_replay_path(item, stale, stale)
        self.assertIn("tmdb=456", route)
        self.assertNotIn("tmdb=old", route)

    def test_verified_episode_route_precedes_minimal_generated_route(self):
        item = {"media_type": "episode", "title": "Episode", "show_title": "Example",
                "season": 1, "episode": 2,
                "metadata": {"series_ids": {"tmdb": "456"}, "series_year": 2026}}
        verified = ("plugin://plugin.video.umbrella/?action=play_Item&tmdb=456"
                    "&season=1&episode=2&meta=verified-parent")
        self.assertEqual(playback.preferred_umbrella_replay_path(item, verified, ""),
                         verified)

    def test_resume_identity_repairs_invalid_player_episode_before_validation(self):
        item = {"media_type": "episode", "show_title": "The Simpsons",
                "title": "Stale title", "season": -1, "episode": -1}
        request = {"key": "episode:tmdb:456:s38e02", "identity": {
            "media_type": "episode", "show_title": "The Simpsons",
            "title": "Correct episode", "season": 38, "episode": 2,
            "metadata": {"plot": "Correct plot"}}}
        fixed = playback.reconcile_requested_item(item, request)
        self.assertEqual((fixed["season"], fixed["episode"]), (38, 2))
        self.assertEqual(fixed["title"], "Correct episode")
        self.assertEqual(fixed["item_key"], request["key"])

    def test_resume_identity_does_not_cross_series(self):
        item = {"media_type": "episode", "show_title": "Other Show",
                "title": "Other", "season": -1, "episode": -1}
        request = {"key": "episode:tmdb:456:s38e02", "identity": {
            "media_type": "episode", "show_title": "The Simpsons",
            "title": "Correct episode", "season": 38, "episode": 2}}
        self.assertNotIn("item_key", playback.reconcile_requested_item(item, request))


if __name__ == "__main__":
    unittest.main()
