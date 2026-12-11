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
        self.assertIn("next_continue_refresh = time.monotonic() + 45", source)
        self.assertIn("continue_due and xbmc.getGlobalIdleTime() >= 3", source)

    def test_remaining_count_uses_watch_position_not_entire_catalogue(self):
        source = (pathlib.Path(__file__).resolve().parents[1] / "addon/plugin.py").read_text(
            encoding="utf-8")
        self.assertIn("boundary = watch_position or anchor_position", source)
        self.assertIn("after_history = coordinate > boundary", source)
        self.assertIn("current_unfinished", source)
        self.assertIn('int(item.get("season") or 0) >= boundary[0]', source)

    def test_player_disappearance_waits_for_completion_callback(self):
        source = (pathlib.Path(__file__).resolve().parents[1] / "addon/service.py").read_text(
            encoding="utf-8")
        self.assertIn("now - self.not_playing_since >= 2.0", source)
        self.assertIn("position = float(self.player.getTime())", source)

    def test_completion_revision_precedes_optional_next_episode_work(self):
        source = (pathlib.Path(__file__).resolve().parents[1] / "addon/service.py").read_text(
            encoding="utf-8")
        save_start = source.index("    def _save(self, event):")
        queue_start = source.index("    def _queue_next(self, item):", save_start)
        block = source[save_start:queue_start]
        revision = block.index('setProperty("KodiHome.PlaybackRevision"')
        queue = block.index('self._queue_next(event["item"])')
        self.assertLess(revision, queue)
        self.assertIn("next episode preparation failed after completion", block)

    def test_queued_episode_preserves_parent_series_identity(self):
        source = (pathlib.Path(__file__).resolve().parents[1] / "addon/service.py").read_text(
            encoding="utf-8")
        self.assertIn("source_metadata = dict(item.get(\"metadata\") or {})", source)
        self.assertIn("metadata=source_metadata", source)

    def test_row_reset_does_not_hold_navigation_for_half_a_second(self):
        source = (pathlib.Path(__file__).resolve().parents[1] / "addon/service.py").read_text(
            encoding="utf-8")
        self.assertIn("now - pending_resets[key] >= 0.05", source)


if __name__ == "__main__":
    unittest.main()
