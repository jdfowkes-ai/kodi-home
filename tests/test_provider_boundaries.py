import pathlib
import unittest


class ProviderBoundaryTests(unittest.TestCase):
    def test_episode_metadata_never_opens_umbrella_episode_directory(self):
        source = (pathlib.Path(__file__).resolve().parents[1] / "addon/plugin.py").read_text(
            encoding="utf-8")
        self.assertNotIn('"action": "episodes", "tvshowtitle"', source)
        self.assertIn('"info": "episodes", "tmdb_type": "tv"', source)

    def test_stream_switch_uses_umbrella_native_source_selector(self):
        source = (pathlib.Path(__file__).resolve().parents[1] / "addon/plugin.py").read_text(
            encoding="utf-8")
        self.assertIn('"action": "alterSources"', source)
        self.assertIn('xbmc.executebuiltin("RunPlugin(%s)" % path)', source)
        self.assertNotIn('query.update({"action": "play_Item", "rescrape": "true", "select": "0"})', source)

    def test_continue_count_rebuild_is_not_blocked_by_navigation_idle(self):
        source = (pathlib.Path(__file__).resolve().parents[1] / "addon/service.py").read_text(
            encoding="utf-8")
        self.assertIn("next_continue_refresh = time.monotonic() + 12", source)
        self.assertIn("if maintenance_ready and continue_due:", source)

    def test_remaining_count_uses_watch_position_not_entire_catalogue(self):
        source = (pathlib.Path(__file__).resolve().parents[1] / "addon/plugin.py").read_text(
            encoding="utf-8")
        self.assertIn("boundary = watch_position or anchor_position", source)
        self.assertIn("after_history = coordinate > boundary", source)
        self.assertIn("current_unfinished", source)


if __name__ == "__main__":
    unittest.main()
