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

    def test_unsafe_stream_url_is_not_persisted(self):
        self.assertEqual(playback.safe_playback_path("https://temporary.example/stream.m3u8"), "")
        self.assertEqual(playback.safe_playback_path("plugin://plugin.video.umbrella/?action=play"),
                         "plugin://plugin.video.umbrella/?action=play")

    def test_next_episode_url_changes_only_explicit_episode_field(self):
        value = playback.next_episode_path(
            "plugin://plugin.video.umbrella/?action=play&season=2&episode=4&id=99", 2, 4)
        self.assertIn("season=2", value)
        self.assertIn("episode=5", value)
        self.assertEqual(playback.next_episode_path("plugin://x/?action=play&id=99", 2, 4), "")


if __name__ == "__main__":
    unittest.main()
