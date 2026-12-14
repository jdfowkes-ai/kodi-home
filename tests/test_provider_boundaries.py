import json
import pathlib
import unittest


ROOT = pathlib.Path(__file__).resolve().parents[1]


class ProviderBoundaryTests(unittest.TestCase):
    def test_recovery_service_is_lightweight(self):
        service = (ROOT / "addon/service.py").read_text(encoding="utf-8")
        self.assertIn("KodiHome.RecoveryMode", service)
        self.assertIn('waitForAbort(5.0)', service)
        self.assertNotIn("class _PlaybackEngine", service)
        self.assertNotIn("class _PlaybackPlayer", service)
        self.assertNotIn("playback_engine.tick()", service)
        self.assertNotIn("list_widget_playback()", service)
        self.assertNotIn("Container.Refresh", service)
        self.assertNotIn("_refresh_app_artwork_cache", service)
        self.assertNotIn("KodiHome.ProgressSlot.", service)

    def test_tmdb_helper_is_the_only_progress_owner(self):
        service = (ROOT / "addon/service.py").read_text(encoding="utf-8")
        self.assertIn('"sync_provider_watched", "trakt"', service)
        self.assertIn('"sync_provider_watchlist", "trakt"', service)
        self.assertIn('"sync_provider_scrobbling", \'["trakt"]\'', service)
        self.assertIn('"scrobble.source", "0"', service)
        self.assertIn('"trakt.markwatched", "false"', service)
        self.assertNotIn("save_playback(", service)
        self.assertNotIn("seekTime(", service)

    def test_direct_tmdb_widgets_default_to_bundled_umbrella_player(self):
        service = (ROOT / "addon/service.py").read_text(encoding="utf-8")
        player = json.loads((ROOT / "addon/resources/tmdb-players/umbrella.kodihome.json")
                            .read_text(encoding="utf-8"))
        self.assertEqual(player["plugin"], "plugin.video.umbrella")
        self.assertIn("plugin://plugin.video.umbrella/", player["play_movie"])
        self.assertIn("plugin://plugin.video.umbrella/", player["play_episode"])
        self.assertIn('"default_player_movies",', service)
        self.assertIn('"default_player_episodes",', service)
        self.assertIn("KodiHome.TMDbUmbrellaPlayer", service)

    def test_tmdb_rows_do_not_apply_local_resume_overrides(self):
        source = (ROOT / "addon/plugin.py").read_text(encoding="utf-8")
        start = source.index("def _emit_tmdb_row")
        end = source.index("def _refresh_on_deck_cache", start)
        block = source[start:end]
        self.assertNotIn("_matching_local_row", block)
        self.assertNotIn('action="play_local"', block)
        self.assertIn("playable targets are untouched", block)

    def test_apps_and_context_controls_are_retained(self):
        service = (ROOT / "addon/service.py").read_text(encoding="utf-8")
        source = (ROOT / "addon/plugin.py").read_text(encoding="utf-8")
        self.assertIn("def _home_context():", service)
        self.assertIn("def _install_home_context_keymap():", service)
        self.assertIn("action=launch_app", service)
        self.assertIn('action == "launch_app"', source)

    def test_favourites_and_back_to_stop_are_retained(self):
        service = (ROOT / "addon/service.py").read_text(encoding="utf-8")
        self.assertIn("def _install_favourites_node():", service)
        self.assertIn("kodihome_favourites.xml", service)
        self.assertIn("def _install_video_back_keymap():", service)
        self.assertIn("<back>Stop</back>", service)

    def test_brand_colour_launcher_pack_is_retained(self):
        source = (ROOT / "addon/plugin.py").read_text(encoding="utf-8")
        self.assertIn('"app-logos", "normalized-v7"', source)
        for filename in ("netflix.png", "prime-video.png", "disney-plus.png",
                         "geforce-now.png", "youtube.png"):
            self.assertTrue((ROOT / "addon/resources/app-logos/normalized-v7" /
                             filename).is_file())

    def test_recovery_version_and_dependencies(self):
        addon_xml = (ROOT / "addon/addon.xml").read_text(encoding="utf-8")
        self.assertIn('version="0.5.176"', addon_xml)
        self.assertIn('addon="plugin.video.themoviedb.helper"', addon_xml)
        self.assertIn('addon="script.module.tmdbhelper.sync.trakt"', addon_xml)
        self.assertIn("exclusively own progress and resume", addon_xml)


if __name__ == "__main__":
    unittest.main()
