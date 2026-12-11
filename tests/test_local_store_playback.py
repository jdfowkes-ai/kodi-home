import importlib.util
import pathlib
import sys
import tempfile
import types
import unittest

sys.modules.setdefault("xbmcaddon", types.ModuleType("xbmcaddon"))
vfs = types.ModuleType("xbmcvfs")
vfs.translatePath = lambda value: value
sys.modules["xbmcvfs"] = vfs

ROOT = pathlib.Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location(
    "kodihome_store", ROOT / "addon/resources/lib/kodihome/store.py")
store_module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(store_module)


class Addon:
    def __init__(self, profile):
        self.profile = profile

    def getAddonInfo(self, key):
        return self.profile if key == "profile" else ""


class LocalStorePlaybackTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.store = store_module.LocalStore(Addon(self.temp.name))

    def tearDown(self):
        self.temp.cleanup()

    def item(self, episode):
        return {"item_key": "episode:tmdb:77:s01e%02d" % episode,
                "media_type": "episode", "title": "Episode %d" % episode,
                "show_title": "Example", "season": 1, "episode": episode,
                "file_path": "plugin://umbrella/?season=1&episode=%d" % episode,
                "art": {"poster": "poster.jpg"}, "metadata": {"series_key": "tmdb:77"}}

    def test_multiple_episodes_coexist_and_hide_is_non_destructive(self):
        self.store.save_playback(self.item(1), 35, 100)
        self.store.save_playback(self.item(2), 45, 100)
        self.assertEqual(len(self.store.list_local_progress()), 2)
        self.store.hide_playback(self.item(1)["item_key"])
        self.assertEqual([row["item_key"] for row in self.store.list_local_progress()],
                         [self.item(2)["item_key"]])
        self.assertIsNotNone(self.store.get_playback(self.item(1)["item_key"]))

    def test_completion_removes_progress_and_preserves_history(self):
        item = self.item(1)
        self.store.save_playback(item, 35, 100)
        self.store.save_playback(item, 95, 100, completed=True)
        self.assertEqual(self.store.list_local_progress(), [])
        with self.store._connection() as connection:
            self.assertEqual(connection.execute("SELECT COUNT(*) FROM watched_history").fetchone()[0], 1)

    def test_newer_completed_alias_hides_stale_episode_progress(self):
        stale = dict(self.item(1), item_key="episode:old:s01e01", year=1989)
        watched = dict(self.item(1), item_key="episode:new:s01e01", year=2026)
        self.store.save_playback(stale, 35, 100)
        self.store.save_playback(watched, 100, 100, completed=True)
        self.assertEqual(self.store.list_local_progress(), [])

    def test_completion_atomically_closes_every_episode_alias(self):
        first = self.item(7)
        second = dict(first, item_key="episode:alias:7")
        self.store.save_playback(first, 300, 1200)
        self.store.save_playback(second, 400, 1200)
        self.store.save_playback(first, 1200, 1200, completed=True)
        self.assertEqual(self.store.list_local_progress(), [])
        states = {row["state"] for row in self.store.list_widget_playback()
                  if row.get("show_title") == first["show_title"] and
                  row.get("season") == first["season"] and
                  row.get("episode") == first["episode"]}
        self.assertEqual(states, {"completed"})

    def test_next_episode_does_not_duplicate_in_progress_episode(self):
        current, upcoming = self.item(1), self.item(2)
        self.store.save_playback(current, 95, 100, completed=True)
        self.store.save_next_episode(upcoming, current["item_key"])
        self.assertEqual(len(self.store.list_next_episodes()), 1)
        self.store.save_playback(upcoming, 35, 100)
        self.assertEqual(self.store.list_next_episodes(), [])


    def test_stale_queue_alias_stays_hidden_after_next_episode_progress(self):
        first, second, third = self.item(1), self.item(2), self.item(3)
        alias = dict(second, item_key="episode:imdb:alternate:s01e02")
        self.store.save_playback(first, 100, 100, completed=True)
        self.store.save_next_episode(second, first["item_key"])
        self.store.save_playback(alias, 100, 100, completed=True)
        self.store.save_next_episode(third, alias["item_key"])
        self.assertEqual([r["item_key"] for r in self.store.list_next_episodes()],
                         [third["item_key"]])
        self.store.save_playback(third, 35, 100)
        self.assertEqual(self.store.list_next_episodes(), [])
        self.assertEqual([r["item_key"] for r in self.store.list_local_progress()],
                         [third["item_key"]])

    def test_metadata_refresh_preserves_next_episode_order(self):
        first, second = self.item(1), self.item(2)
        self.store.save_playback(first, 100, 100, completed=True)
        self.store.save_next_episode(second, first["item_key"])
        before = self.store.list_next_episodes()[0]["updated_at"]
        enriched = dict(second, title="Correct episode title")
        self.store.save_next_episode(enriched, first["item_key"], touch=False)
        row = self.store.list_next_episodes()[0]
        self.assertEqual(row["updated_at"], before)
        self.assertEqual(row["title"], "Correct episode title")

    def test_only_newest_queued_next_episode_remains_per_series(self):
        first, second, third = self.item(1), self.item(2), self.item(3)
        self.store.save_next_episode(second, first["item_key"])
        self.store.save_next_episode(third, second["item_key"])
        queued = self.store.list_next_episodes()
        self.assertEqual([row["item_key"] for row in queued], [third["item_key"]])

    def test_series_episode_count_changes_only_when_value_changes(self):
        self.assertTrue(self.store.save_series_episode_count("The Simpsons", 812))
        self.assertEqual(self.store.get_series_episode_count(" the   simpsons "), 812)
        self.assertFalse(self.store.save_series_episode_count("THE SIMPSONS", 812))
        self.assertTrue(self.store.save_series_episode_count("The Simpsons", 813))
        self.assertEqual(self.store.get_series_episode_count("The Simpsons"), 813)

    def test_completed_coordinates_exclude_skipped_and_partial_episodes(self):
        self.store.save_playback(self.item(4), 100, 100, completed=True)
        self.store.save_playback(self.item(2), 40, 100)
        self.assertEqual(self.store.list_completed_episode_coordinates("Example"), {(1, 4)})

    def test_series_count_snapshot_preserves_zero_and_normalised_keys(self):
        self.store.save_series_episode_count("The Simpsons", 0)
        self.store.save_series_episode_count("Example", 3)
        self.assertEqual(self.store.list_series_episode_counts(),
                         {"the simpsons": 0, "example": 3})

    def test_series_watch_position_requires_local_completed_history(self):
        self.assertIsNone(self.store.get_series_watch_position("Example"))
        self.store.save_playback(self.item(4), 40, 100)
        self.assertIsNone(self.store.get_series_watch_position("Example"))
        self.store.save_playback(self.item(4), 100, 100, completed=True)
        self.store.save_playback(self.item(2), 100, 100, completed=True)
        self.assertEqual(self.store.get_series_watch_position(" example "), (1, 4))

    def test_series_history_start_preserves_unwatched_gaps(self):
        self.assertIsNone(self.store.get_series_history_start("Example"))
        self.store.save_playback(self.item(4), 100, 100, completed=True)
        self.store.save_playback(self.item(2), 40, 100)
        self.assertEqual(self.store.get_series_history_start(" example "), (1, 2))

    def test_series_progress_anchor_includes_started_episode(self):
        self.assertIsNone(self.store.get_series_progress_anchor("Example"))
        self.store.save_playback(self.item(4), 40, 100)
        self.assertEqual(self.store.get_series_progress_anchor("Example"), (1, 4, True))
        self.store.save_playback(self.item(4), 100, 100, completed=True)
        self.assertEqual(self.store.get_series_progress_anchor("Example"), (1, 4, False))

    def test_series_count_cache_can_expire_and_clear(self):
        self.store.save_series_episode_count("Example", 3)
        self.assertEqual(self.store.get_series_episode_count("Example", 60), 3)
        self.store.clear_series_episode_count("Example")
        self.assertIsNone(self.store.get_series_episode_count("Example"))


if __name__ == "__main__":
    unittest.main()
