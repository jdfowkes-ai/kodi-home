import json
import pathlib
import unittest


class ProviderBoundaryTests(unittest.TestCase):
    def test_tmdb_umbrella_setup_is_visible_and_trakt_can_be_authorised(self):
        source = (pathlib.Path(__file__).resolve().parents[1] / "addon/plugin.py").read_text(
            encoding="utf-8")
        self.assertIn("def _integration_diagnostics():", source)
        self.assertIn("TMDb / Umbrella Diagnostics", source)
        self.assertIn("def _authorize_trakt():", source)
        self.assertIn("RunScript(%s,action=authenticate)", source)
        self.assertIn("Authorise Trakt for TMDb Helper", source)
        self.assertIn("Kodi Home will update automatically", source)
        service = (pathlib.Path(__file__).resolve().parents[1] / "addon/service.py").read_text(
            encoding="utf-8")
        self.assertIn("def _update_trakt_status(home=None):", service)
        self.assertIn("next_trakt_status_check = time.monotonic() + 5", service)
        self.assertIn('current_trakt == "tmdbhelper"', service)
        self.assertIn("action=refresh_on_deck_cache", service)
        self.assertIn('elif action == "integration_diagnostics":', source)
        self.assertIn('elif action == "authorize_trakt":', source)

    def test_direct_tmdb_widgets_default_to_bundled_umbrella_player(self):
        root = pathlib.Path(__file__).resolve().parents[1]
        service = (root / "addon/service.py").read_text(encoding="utf-8")
        player_path = root / "addon/resources/tmdb-players/umbrella.kodihome.json"
        player = json.loads(player_path.read_text(encoding="utf-8"))
        self.assertEqual(player["plugin"], "plugin.video.umbrella")
        self.assertIn("plugin://plugin.video.umbrella/", player["play_movie"])
        self.assertIn("plugin://plugin.video.umbrella/", player["play_episode"])
        self.assertIn('"default_player_movies",\n                      "umbrella.kodihome.json play_movie"', service)
        self.assertIn('"default_player_episodes",\n                      "umbrella.kodihome.json play_episode"', service)
        self.assertIn("KodiHome.TMDbUmbrellaPlayer", service)
        self.assertIn('"sync_provider_watched", "trakt"', service)
        self.assertIn('"sync_provider_watchlist", "trakt"', service)
        self.assertIn('"sync_provider_scrobbling", \'["trakt"]\'', service)
        self.assertIn('"scrobble.source", "0"', service)
        self.assertIn('"trakt.markwatched", "false"', service)
        addon_xml = (root / "addon/addon.xml").read_text(encoding="utf-8")
        self.assertIn('addon="script.module.tmdbhelper.sync.trakt" version="1.3.7"', addon_xml)
        self.assertIn('"authorization_required"', service)
        self.assertIn('"provider_missing"', service)
        self.assertIn('provider.getSetting("token")', service)

    def test_on_deck_uses_tmdb_helper_discovery_and_local_resume(self):
        source = (pathlib.Path(__file__).resolve().parents[1] / "addon/plugin.py").read_text(
            encoding="utf-8")
        self.assertIn('("In-progress films", {"info": "sync_inprogress", "tmdb_type": "movie"})', source)
        self.assertIn('("In-progress episodes", {"info": "sync_ondeck", "tmdb_type": "tv"})', source)
        self.assertIn('("Next episodes", {"info": "sync_nextepisodes", "tmdb_type": "tv"})', source)
        self.assertIn('target = _url(action="play_local", key=local["item_key"]', source)
        self.assertIn('action == "continue_watching":\n        action = "on_deck"', source)

    def test_tmdb_widget_bridge_preserves_and_recursively_wraps_folders(self):
        source = (pathlib.Path(__file__).resolve().parents[1] / "addon/plugin.py").read_text(
            encoding="utf-8")
        self.assertIn('if folder and target.startswith(TMDB_HELPER_BASE):', source)
        self.assertIn('target = _url(action="tmdb_widget", target=target)', source)
        self.assertIn('if not folder and local and local.get("state") == "in_progress":', source)
        self.assertNotIn('    if local and local.get("state") == "in_progress":', source)

    def test_all_tmdb_widget_sources_use_shared_resume_and_umbrella_bridge(self):
        source = (pathlib.Path(__file__).resolve().parents[1] / "addon/plugin.py").read_text(
            encoding="utf-8")
        self.assertIn('bridged_target = _url(action="tmdb_widget", target=target)', source)
        self.assertIn("def _tmdb_widget(params):", source)
        self.assertIn("def _emit_tmdb_row(row, marker=", source)
        self.assertIn('elif action == "tmdb_widget":', source)
        self.assertIn('target.startswith(TMDB_HELPER_BASE)', source)
        self.assertIn('target = _url(action="play_local", key=local["item_key"]', source)

    def test_on_deck_prefers_exact_provider_identity_for_local_resume(self):
        source = (pathlib.Path(__file__).resolve().parents[1] / "addon/plugin.py").read_text(
            encoding="utf-8")
        self.assertIn("from resources.lib.kodihome import LocalStore, stable_item_key", source)
        self.assertIn('index.setdefault(("item-key", item_key), row)', source)
        self.assertIn("exact_key = stable_item_key(identity)", source)
        self.assertIn('match_info["uniqueid"] = row.get("uniqueid") or {}', source)

    def test_on_deck_empty_success_clears_stale_cache_but_total_failure_does_not(self):
        source = (pathlib.Path(__file__).resolve().parents[1] / "addon/plugin.py").read_text(
            encoding="utf-8")
        self.assertIn("return merged if successful_sources else None", source)
        self.assertIn("if rows is None:", source)
        self.assertIn("fresh_rows = _fetch_on_deck_rows()", source)
        self.assertIn("if fresh_rows is not None:", source)

    def test_on_deck_uses_stale_while_refreshing_cache(self):
        source = (pathlib.Path(__file__).resolve().parents[1] / "addon/plugin.py").read_text(
            encoding="utf-8")
        self.assertIn('"on-deck-cache.json"', source)
        self.assertIn("KodiHomeOnDeckRefresh", source)
        self.assertIn('action="refresh_on_deck_cache"', source)

    def test_tmdb_helper_widget_source_catalog_is_exposed(self):
        source = (pathlib.Path(__file__).resolve().parents[1] / "addon/plugin.py").read_text(
            encoding="utf-8")
        self.assertIn('def _tmdb_helper_sources():', source)
        self.assertIn('("Watchlist · Films", _tmdb_helper_path(info="sync_watchlist"', source)
        self.assertIn('("History · Episodes", _tmdb_helper_path(info="sync_history"', source)

    def test_brand_colour_launcher_pack_is_preferred(self):
        root = pathlib.Path(__file__).resolve().parents[1]
        source = (root / "addon/plugin.py").read_text(encoding="utf-8")
        self.assertIn('"app-logos", "normalized-v7"', source)
        for filename in ("netflix.png", "prime-video.png", "disney-plus.png",
                         "geforce-now.png", "youtube.png"):
            self.assertTrue((root / "addon/resources/app-logos/normalized-v7" / filename).is_file())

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
        self.assertIn("continue_due and xbmc.getGlobalIdleTime() >= 3", source)

    def test_remaining_count_uses_current_watch_position_not_old_history_gaps(self):
        source = (pathlib.Path(__file__).resolve().parents[1] / "addon/plugin.py").read_text(
            encoding="utf-8")
        self.assertIn("boundary = anchor_position", source)
        self.assertNotIn("boundary = STORE.get_series_history_start(show)", source)
        self.assertIn("after_history = coordinate >= boundary", source)
        self.assertIn("current_unfinished", source)
        self.assertIn('int(item.get("season") or 0) >= boundary[0]', source)

    def test_parent_series_id_can_be_recovered_from_saved_route(self):
        source = (pathlib.Path(__file__).resolve().parents[1] / "addon/plugin.py").read_text(
            encoding="utf-8")
        self.assertIn("def _series_tmdb_id(row):", source)
        self.assertIn('query.get(key)', source)
        self.assertIn('tmdb_id = _series_tmdb_id(row)', source)

    def test_missing_parent_id_uses_title_validated_series_search(self):
        source = (pathlib.Path(__file__).resolve().parents[1] / "addon/plugin.py").read_text(
            encoding="utf-8")
        self.assertIn("def _search_series_tmdb_id(row):", source)
        self.assertIn('"info": "search", "type": "tv", "query": show', source)
        self.assertIn("if len(matches) == 1:", source)
        self.assertIn("_series_tmdb_id(row) or _search_series_tmdb_id(row)", source)

    def test_legacy_showtitle_is_normalised_before_kodi_setinfo(self):
        source = (pathlib.Path(__file__).resolve().parents[1] / "addon/plugin.py").read_text(
            encoding="utf-8")
        block = source[source.index("def _video_item"):source.index("def _normalise_identity")]
        self.assertIn('info.pop("showtitle", None)', block)
        self.assertIn('info["tvshowtitle"] = show_title', block)

    def test_episode_tmdb_id_is_not_mistaken_for_parent_series(self):
        source = (pathlib.Path(__file__).resolve().parents[1] / "addon/plugin.py").read_text(
            encoding="utf-8")
        block = source[source.index("def _series_tmdb_id"):source.index("def _history_remaining_episodes")]
        self.assertNotIn('metadata.get("uniqueid")', block)
        self.assertIn('urlparse(str(row.get("file_path")', block)

    def test_external_rows_use_persistent_stale_while_refreshing_cache(self):
        plugin = (pathlib.Path(__file__).resolve().parents[1] / "addon/plugin.py").read_text(
            encoding="utf-8")
        overlay = (pathlib.Path(__file__).resolve().parents[1] / "tools/apply_skin_overlay.py").read_text(
            encoding="utf-8")
        self.assertIn("feed-cache", plugin)
        self.assertIn('action="refresh_feed_cache"', plugin)
        self.assertIn('<condition>{item_path}&lt;&lt;plugin://script.skinvariables/</condition>', overlay)
        self.assertIn('<value>{widget_path}</value>', overlay)
        self.assertIn('<condition>{item_path}&lt;&lt;plugin://plugin.video.kodihome/</condition>', overlay)

    def test_skin_variables_widgets_bypass_nested_kodi_home_provider(self):
        overlay = (pathlib.Path(__file__).resolve().parents[1] / "tools/apply_skin_overlay.py").read_text(
            encoding="utf-8")
        self.assertIn('{widget_content_path}</content>', overlay)
        self.assertIn('<condition>{item_path}&lt;&lt;plugin://script.skinvariables/</condition>', overlay)
        self.assertNotIn('plugin://plugin.video.kodihome/?action=progress_widget_raw&amp;amp;path={widget_path}', overlay)

    def test_widget_proxy_uses_only_valid_files_directory_properties(self):
        source = (pathlib.Path(__file__).resolve().parents[1] / "addon/plugin.py").read_text(
            encoding="utf-8")
        # Kodi rejects `ratings` as Item.Fields.Base in Files.GetDirectory.
        # A rejected request leaves the persistent cache empty and causes the
        # entire Home hub to retry all provider feeds on every load.
        self.assertNotIn('"mpaa", "ratings", "uniqueid"', source)

    def test_navigation_does_not_spawn_python_on_focus_or_spotlight_up(self):
        overlay = (pathlib.Path(__file__).resolve().parents[1] / "tools/apply_skin_overlay.py").read_text(
            encoding="utf-8")
        self.assertNotIn("RunScript(special://home/addons/plugin.video.kodihome/service.py,spotlight_up)", overlay)
        self.assertNotIn("?action=refresh_launcher&amp;group_id=$INFO", overlay)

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

    def test_row_reset_is_immediate_when_row_regains_focus(self):
        source = (pathlib.Path(__file__).resolve().parents[1] / "addon/service.py").read_text(
            encoding="utf-8")
        self.assertIn("now - pending_resets[key] >= 0", source)

    def test_playback_revision_does_not_reload_every_widget_directory(self):
        source = (pathlib.Path(__file__).resolve().parents[1] / "addon/service.py").read_text(
            encoding="utf-8")
        self.assertIn('action in ("on_deck", "continue_watching")', source)
        self.assertNotIn('action in ("progress_widget", "watchlist_items"', source)


if __name__ == "__main__":
    unittest.main()
