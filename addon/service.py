"""Kodi Home background service entry point."""

import json
import os
import sys
import threading
import time

import xbmc
import xbmcaddon
import xbmcgui
import xbmcvfs



ADDON = xbmcaddon.Addon("plugin.video.kodihome")
LOG_PREFIX = "Kodi Home"
APP_ART_CACHE_SECONDS = 6 * 60 * 60


def _json_rpc(method, params=None):
    request = {"jsonrpc": "2.0", "id": "kodihome-service", "method": method}
    if params is not None:
        request["params"] = params
    response = json.loads(xbmc.executeJSONRPC(json.dumps(request)))
    if response.get("error"):
        raise RuntimeError(response["error"])
    return response.get("result", {})


class _PlaybackPlayer(xbmc.Player):
    """Forward Kodi callbacks to the independent local playback engine."""

    def __init__(self, engine):
        super().__init__()
        self.engine = engine

    def onAVStarted(self):
        self.engine.request_start()

    def onPlayBackStarted(self):
        # AVStarted is the readiness signal; do not seek on this callback.
        pass

    def onPlayBackSeek(self, time, seekOffset):
        self.engine.capture_seek(time)

    def onPlayBackStopped(self):
        self.engine.finish(False)

    def onPlayBackEnded(self):
        self.engine.finish(True)

    def onPlayBackError(self):
        self.engine.finish(False)


class _PlaybackEngine:
    """Read active-player state and persist only qualified real playback."""

    def __init__(self, store):
        from resources.lib.kodihome import PlaybackSession
        self.PlaybackSession = PlaybackSession
        self.store = store
        self.player = _PlaybackPlayer(self)
        self.session = None
        self.start_pending = False
        self.av_ready = False
        self.last_position = 0.0
        self.last_duration = 0.0
        self.not_playing_since = None
        self.lock = threading.RLock()

    def request_start(self):
        with self.lock:
            # Kodi may emit both Started and AVStarted for one playback.
            self.av_ready = True
            self.not_playing_since = None
            if self.session is None:
                self.start_pending = True

    def tick(self):
        with self.lock:
            if not self.player.isPlayingVideo():
                if self.session is not None:
                    # Kodi's polling state can disappear just before its
                    # onPlayBackEnded/onPlayBackStopped callback. Closing the
                    # session immediately races that authoritative callback and
                    # can save a naturally completed item as unfinished.
                    now = time.monotonic()
                    if self.not_playing_since is None:
                        self.not_playing_since = now
                    elif now - self.not_playing_since >= 2.0:
                        self.finish(False)
                return
            self.not_playing_since = None
            if self.session is not None and not self.start_pending:
                # Once identified, sample the active player directly. Stream
                # metadata can lose episode coordinates after resolution.
                try:
                    position = float(self.player.getTime())
                    duration = float(self.player.getTotalTime())
                    if duration <= 0:
                        return
                    speed = 0 if xbmc.getCondVisibility("Player.Paused") else 1
                    self.last_position, self.last_duration = position, duration
                    event = self.session.sample(position, duration, speed)
                    if event:
                        self._save(event)
                except Exception as exc:
                    xbmc.log("%s: active playback sample failed: %s" % (LOG_PREFIX, exc), xbmc.LOGDEBUG)
                return
            if not self.av_ready:
                return
            snapshot = self._snapshot()
            if not snapshot:
                return
            item, position, duration, speed = snapshot
            if self.session is None or self.start_pending:
                checkpoint_on_stop = self._apply_requested_resume(item)
                self.session = self.PlaybackSession(item, qualified=checkpoint_on_stop)
                self.start_pending = False
                if checkpoint_on_stop:
                    position = self.last_position
            self.last_position, self.last_duration = position, duration
            event = self.session.sample(position, duration, speed)
            if event:
                self._save(event)

    def capture_seek(self, milliseconds):
        with self.lock:
            if self.session is not None and self.last_duration > 0:
                self.last_position = max(0.0, min(float(milliseconds) / 1000.0, self.last_duration))

    def finish(self, ended):
        with self.lock:
            self.av_ready = False
            self.not_playing_since = None
            if not self.session:
                self.start_pending = False
                return
            # On some Kodi builds the callback arrives while the player values
            # are still readable. Prefer that final position over the previous
            # half-second sample when deciding the 90% completion threshold.
            try:
                position = float(self.player.getTime())
                duration = float(self.player.getTotalTime())
                if duration > 0:
                    self.last_position, self.last_duration = position, duration
            except Exception:
                pass
            event = self.session.stop(self.last_position, self.last_duration, ended=ended)
            self.session = None
            self.start_pending = False
            if event:
                self._save(event)

    def _snapshot(self):
        from resources.lib.kodihome import (reconcile_requested_item,
                                            safe_playback_path, stable_item_key)
        try:
            players = _json_rpc("Player.GetActivePlayers")
            video = next((entry for entry in players if entry.get("type") == "video"), None)
            if not video:
                return None
            player_id = int(video["playerid"])
            details = _json_rpc("Player.GetItem", {
                "playerid": player_id,
                "properties": ["title", "showtitle", "season", "episode", "year",
                               "art", "uniqueid", "file", "tvshowid"],
            }).get("item") or {}
            properties = _json_rpc("Player.GetProperties", {
                "playerid": player_id,
                "properties": ["time", "totaltime", "speed"],
            })
            position = self.player.getTime()
            duration = self.player.getTotalTime()
            media_type = str(details.get("type") or "").lower()
            if media_type not in ("movie", "episode"):
                media_type = "episode" if details.get("showtitle") else "movie"
            home = xbmcgui.Window(10000)
            requested_source = ""
            try:
                source_request = json.loads(home.getProperty("KodiHome.PlaybackSource") or "{}")
                if float(source_request.get("expires") or 0) >= time.time():
                    requested_source = source_request.get("path") or ""
            except (TypeError, ValueError):
                pass
            home.clearProperty("KodiHome.PlaybackSource")
            source = safe_playback_path(
                requested_source,
                details.get("file"),
                xbmc.getInfoLabel("Player.Folderpath"),
            )
            item = {
                "media_type": media_type,
                "kodi_db_id": details.get("id"),
                "title": details.get("title") or xbmc.getInfoLabel("Player.Title") or "Untitled",
                "show_title": details.get("showtitle") or xbmc.getInfoLabel("VideoPlayer.TVShowTitle"),
                "year": details.get("year"),
                "season": details.get("season"),
                "episode": details.get("episode"),
                "file_path": source,
                "art": details.get("art") or {},
                "uniqueid": details.get("uniqueid") or {},
                "metadata": {"uniqueid": details.get("uniqueid") or {},
                             "tvshowid": details.get("tvshowid"),
                             "series_key": details.get("showtitle") or ""},
            }
            raw_resume = home.getProperty("KodiHome.ResumeRequest")
            try:
                resume_request = json.loads(raw_resume or "{}")
                if float(resume_request.get("expires") or 0) >= time.time():
                    item = reconcile_requested_item(item, resume_request)
            except (TypeError, ValueError):
                pass
            if item.get("show_title"):
                item["media_type"] = "episode"
            if item["media_type"] == "episode" and any(item.get(k) is None or int(item[k]) < 0 for k in ("season", "episode")):
                return None
            item["item_key"] = item.get("item_key") or stable_item_key(item)
            if not item["item_key"]:
                return None
            return item, float(position), float(duration), int(properties.get("speed") or 0)
        except Exception as exc:
            xbmc.log("%s: playback snapshot failed: %s" % (LOG_PREFIX, exc), xbmc.LOGDEBUG)
            return None

    def _apply_requested_resume(self, item):
        home = xbmcgui.Window(10000)
        raw = home.getProperty("KodiHome.ResumeRequest")
        if not raw:
            return False
        try:
            request = json.loads(raw)
            if float(request.get("expires") or 0) < time.time():
                home.clearProperty("KodiHome.ResumeRequest")
                return False
            if request.get("key") != item.get("item_key"):
                identity = request.get("identity") or {}
                def norm(value):
                    return str(value or "").strip().casefold()
                fields = ("media_type", "show_title", "season", "episode") if item.get("media_type") == "episode" else ("media_type", "title", "year")
                if not identity or not all(norm(identity.get(k)) == norm(item.get(k)) for k in fields):
                    return False
                item["item_key"] = request["key"]
            seconds = float(request.get("seconds") or 0)
            if seconds > 0:
                if abs(float(self.player.getTime()) - seconds) > 3.0:
                    self.player.seekTime(seconds)
                self.last_position = seconds
                xbmc.log("%s: applied local resume seek to %.1f seconds" %
                         (LOG_PREFIX, seconds), xbmc.LOGINFO)
            home.clearProperty("KodiHome.ResumeRequest")
            return bool(request.get("checkpoint_on_stop"))
        except Exception as exc:
            home.clearProperty("KodiHome.ResumeRequest")
            xbmc.log("%s: local resume seek failed: %s" % (LOG_PREFIX, exc), xbmc.LOGWARNING)
            return False

    def _save(self, event):
        try:
            self.store.save_playback(event["item"], event["position"], event["duration"], event["completed"])
            xbmc.log("%s: saved checkpoint %.1f / %.1f completed=%s" % (LOG_PREFIX, event['position'], event['duration'], event['completed']), xbmc.LOGINFO)
            # Publish the durable state immediately. Next-episode discovery is
            # supplementary and must never prevent a completed row from being
            # removed from every visible Continue Watching widget.
            xbmcgui.Window(10000).setProperty("KodiHome.PlaybackRevision", str(time.time_ns()))
            # Do not refresh an arbitrary active container during playback teardown.
            # The revision property remains available to widget consumers.
        except Exception as exc:
            xbmc.log("%s: playback checkpoint failed: %s" % (LOG_PREFIX, exc), xbmc.LOGERROR)
            return
        if event["completed"] and event["item"].get("media_type") == "episode":
            try:
                show = event["item"].get("show_title")
                previous_count = self.store.get_series_episode_count(show)
                if previous_count is None:
                    self.store.clear_series_episode_count(show)
                else:
                    # Keep the card immediately useful after completion. The
                    # idle refresh later reconciles newly released episodes.
                    self.store.save_series_episode_count(show, max(0, previous_count - 1))
                self._queue_next(event["item"])
            except Exception as exc:
                xbmc.log("%s: next episode preparation failed after completion: %s" %
                         (LOG_PREFIX, exc), xbmc.LOGWARNING)

    def _queue_next(self, item):
        from resources.lib.kodihome import next_episode_path, stable_item_key
        season, episode = int(item.get("season") or 0), int(item.get("episode") or 0)
        candidate = None
        tvshow_id = int((item.get("metadata") or {}).get("tvshowid") or 0)
        if tvshow_id:
            try:
                rows = _json_rpc("VideoLibrary.GetEpisodes", {
                    "tvshowid": tvshow_id,
                    "properties": ["title", "showtitle", "season", "episode", "year",
                                   "art", "file", "uniqueid"],
                    "sort": {"method": "episode", "order": "ascending"},
                }).get("episodes", [])
                rows = sorted(rows, key=lambda row: (int(row.get("season") or 0), int(row.get("episode") or 0)))
                next_row = next((row for row in rows if (int(row.get("season") or 0), int(row.get("episode") or 0)) > (season, episode)), None)
                if next_row:
                    candidate = {"media_type": "episode", "kodi_db_id": next_row.get("episodeid"),
                                 "title": next_row.get("title") or "Next episode",
                                 "show_title": next_row.get("showtitle") or item.get("show_title") or "",
                                 "year": next_row.get("year"), "season": next_row.get("season"),
                                 "episode": next_row.get("episode"), "file_path": next_row.get("file") or "",
                                 "art": next_row.get("art") or {}, "uniqueid": next_row.get("uniqueid") or {},
                                 "metadata": {"tvshowid": tvshow_id, "series_key": item.get("show_title") or ""}}
            except Exception as exc:
                xbmc.log("%s: library next episode lookup failed: %s" % (LOG_PREFIX, exc), xbmc.LOGDEBUG)
        if candidate is None:
            path = next_episode_path(item.get("file_path"), season, episode)
            source_metadata = dict(item.get("metadata") or {})
            source_metadata.update({"series_key": item.get("show_title") or "",
                                    "tvshowid": tvshow_id})
            candidate = dict(item, title="Next episode", episode=episode + 1,
                             file_path=path, kodi_db_id=None,
                             art={k: v for k, v in (item.get("art") or {}).items()
                                  if k in ("tvshow.poster", "tvshow.fanart", "tvshow.clearlogo")},
                             metadata=source_metadata)
        candidate["item_key"] = stable_item_key(candidate)
        if candidate.get("item_key"):
            self.store.save_next_episode(candidate, item["item_key"], unavailable=not bool(candidate.get("file_path")))


def _refresh_app_artwork_cache():
    # Let the home screen finish loading before gathering artwork in the background.
    time.sleep(60)
    profile = xbmcvfs.translatePath(ADDON.getAddonInfo("profile"))
    cache_path = os.path.join(profile, "app-library-fanart-cache.json")
    try:
        if os.path.isfile(cache_path) and time.time() - os.path.getmtime(cache_path) < APP_ART_CACHE_SECONDS:
            return
    except Exception:
        pass

    candidates = []
    for method, result_key in (
        ("VideoLibrary.GetMovies", "movies"),
        ("VideoLibrary.GetTVShows", "tvshows"),
    ):
        try:
            request = {
                "jsonrpc": "2.0",
                "method": method,
                "params": {
                    "properties": ["art", "studio"],
                    "limits": {"start": 0, "end": 1000},
                    "sort": {"method": "title", "order": "ascending"},
                },
                "id": 1,
            }
            response = json.loads(xbmc.executeJSONRPC(json.dumps(request)))
            candidates.extend(response.get("result", {}).get(result_key, []))
        except Exception as exc:
            xbmc.log("%s: background artwork lookup failed for %s: %s" % (LOG_PREFIX, method, exc), xbmc.LOGDEBUG)

    try:
        os.makedirs(profile, exist_ok=True)
        temporary_path = cache_path + ".tmp"
        with open(temporary_path, "w", encoding="utf-8") as handle:
            json.dump(candidates, handle, ensure_ascii=False)
        os.replace(temporary_path, cache_path)
    except Exception as exc:
        xbmc.log("%s: could not save background artwork cache: %s" % (LOG_PREFIX, exc), xbmc.LOGDEBUG)



def _install_video_back_keymap():
    directory = xbmcvfs.translatePath("special://profile/keymaps")
    os.makedirs(directory, exist_ok=True)
    path = os.path.join(directory, "zz_kodihome_video_back.xml")
    payload = '<keymap><FullscreenVideo><remote><back>Stop</back></remote><keyboard><backspace>Stop</backspace><escape>Stop</escape><key id="61467">Stop</key></keyboard><gamepad><back>Stop</back></gamepad></FullscreenVideo></keymap>'
    if os.path.isfile(path):
        with open(path, encoding="utf-8") as handle:
            if handle.read() == payload:
                xbmc.executebuiltin("ReloadKeymaps")
                return
    with open(path, "w", encoding="utf-8") as handle:
        handle.write(payload)
    xbmc.executebuiltin("ReloadKeymaps")


def _home_context():
    window = xbmcgui.Window(10000)
    control = window.getFocusId()
    prefix = "Container(%d).ListItem." % control
    target = xbmc.getInfoLabel(prefix + "FileNameAndPath")
    if (501 <= control <= 510 and
            xbmc.getInfoLabel(prefix + "Property(KodiHome.AppTile)") == "true" and
            target.startswith("plugin://plugin.video.kodihome/") and
            ("action=launch_app" in target or "action=hub_launch" in target)):
        window.setProperty("KodiHome.ContextTarget", target)
        window.setProperty("KodiHome.ContextLabel", xbmc.getInfoLabel(prefix + "Label"))
        xbmc.executebuiltin("RunPlugin(plugin://plugin.video.kodihome/?action=launcher_context)")
    else:
        xbmc.executebuiltin("Action(ContextMenu)")


def _install_home_context_keymap():
    from xml.sax.saxutils import escape
    directory = xbmcvfs.translatePath("special://profile/keymaps")
    os.makedirs(directory, exist_ok=True)
    path = os.path.join(directory, "zz_kodihome_home_context.xml")
    script = escape("RunScript(" + ADDON.getAddonInfo("path") + "/service.py,launcher_context)")
    payload = ('<keymap><Home><keyboard><c>' + script + '</c>'
               '<return mod="longpress">' + script + '</return></keyboard>'
               '<remote><select mod="longpress">' + script + '</select></remote>'
               '</Home></keymap>')
    if os.path.isfile(path):
        with open(path, encoding="utf-8") as handle:
            if handle.read() == payload:
                return
    with open(path, "w", encoding="utf-8") as handle:
        handle.write(payload)
    xbmc.executebuiltin("ReloadKeymaps")


def _uk_display_date(raw, regional_format):
    """Convert a Kodi localized date without guessing day/month order."""
    from datetime import datetime
    if not raw:
        return ""
    try:
        parsed = datetime.strptime(raw, regional_format)
    except (ValueError, TypeError):
        return ""
    months = ("Jan", "Feb", "Mar", "Apr", "May", "Jun",
              "Jul", "Aug", "Sep", "Oct", "Nov", "Dec")
    return "%02d %s %04d" % (parsed.day, months[parsed.month - 1], parsed.year)


def _update_hero_date(home):
    # The source date itself is the guard: identical source dates have
    # identical formatted values, regardless of which title is selected.
    raw = xbmc.getInfoLabel("ListItem.Premiered")
    app = xbmc.getInfoLabel("ListItem.Property(KodiHome.AppTile)") == "true"
    if app:
        raw = xbmc.getInfoLabel("Container(301).ListItem.Premiered")
    fmt = xbmc.getRegion("dateshort")
    spotlight = xbmc.getInfoLabel("Container(301).ListItem.Premiered")
    if home.getProperty("KodiHome.SpotlightDateSource") != spotlight or home.getProperty("KodiHome.SpotlightDateFormat") != fmt:
        home.clearProperty("KodiHome.SpotlightDateSource")
        home.setProperty("KodiHome.SpotlightDateUK", _uk_display_date(spotlight, fmt))
        home.setProperty("KodiHome.SpotlightDateFormat", fmt)
        home.setProperty("KodiHome.SpotlightDateSource", spotlight)
    if home.getProperty("KodiHome.HeroDateSource") == raw and home.getProperty("KodiHome.HeroDateFormat") == fmt:
        return
    home.clearProperty("KodiHome.HeroDateSource")
    home.setProperty("KodiHome.HeroDateUK", _uk_display_date(raw, fmt))
    home.setProperty("KodiHome.HeroDateFormat", fmt)
    home.setProperty("KodiHome.HeroDateSource", raw)


def _notify_installed_versions():
    profile = xbmcvfs.translatePath(ADDON.getAddonInfo("profile"))
    path = os.path.join(profile, "installed-versions.json")
    versions = {ADDON.getAddonInfo("id"): ADDON.getAddonInfo("version")}
    try:
        skin = xbmcaddon.Addon(xbmc.getSkinDir())
        if "arctic" in skin.getAddonInfo("id").lower():
            versions[skin.getAddonInfo("id")] = skin.getAddonInfo("version")
    except Exception:
        pass
    try:
        with open(path, encoding="utf-8") as handle:
            previous = json.load(handle)
    except (OSError, ValueError):
        previous = {}
    home = xbmcgui.Window(10000)
    if previous.get("_last_notice"):
        home.setProperty("KodiHome.DiagnosticNotification", previous["_last_notice"])
    changed = [(key, value) for key, value in versions.items() if previous.get(key) != value]
    if not changed or xbmcgui.getCurrentWindowId() != 10000 or xbmcgui.getCurrentWindowDialogId() not in (0, 9999):
        return
    os.makedirs(profile, exist_ok=True)
    for key, value in changed:
        name = "Kodi Home" if key == ADDON.getAddonInfo("id") else "Arctic Fuse"
        xbmcgui.Dialog().notification(name, "Installed version " + value, xbmcgui.NOTIFICATION_INFO, 5000)
        previous["_last_notice"] = name + " " + value
        home.setProperty("KodiHome.DiagnosticNotification", previous["_last_notice"])
    with open(path + ".tmp", "w", encoding="utf-8") as handle:
        json.dump(dict(previous, **versions), handle)
    os.replace(path + ".tmp", path)


def _install_favourites_node():
    """Expose the existing Favourites widget in the native video picker."""
    import shutil
    directory = xbmcvfs.translatePath("special://profile/library/video")
    if not os.path.isdir(directory):
        source = xbmcvfs.translatePath("special://xbmc/system/library/video")
        if not os.path.isdir(source):
            raise RuntimeError("Default video nodes unavailable")
        shutil.copytree(source, directory)
    path = os.path.join(directory, "kodihome_favourites.xml")
    payload = ('<node order="99" type="folder"><label>Kodi Favourites</label>'
               '<icon>DefaultFavourites.png</icon>'
               '<path>plugin://plugin.video.kodihome/?action=kodi_favourites</path></node>')
    if not os.path.exists(path):
        with open(path, "w", encoding="utf-8") as handle:
            handle.write(payload)


def _update_trakt_status(home=None):
    """Refresh the non-sensitive Trakt readiness property after authorisation."""
    home = home or xbmcgui.Window(10000)
    provider_id = "script.module.tmdbhelper.sync.trakt"
    if not xbmc.getCondVisibility("System.HasAddon(%s)" % provider_id):
        status = "provider_missing"
    else:
        provider = xbmcaddon.Addon(provider_id)
        status = "tmdbhelper" if str(provider.getSetting("token") or "").strip() \
            else "authorization_required"
    previous = home.getProperty("KodiHome.TraktScrobbler")
    home.setProperty("KodiHome.TraktScrobbler", status)
    return previous, status


def _install_tmdb_umbrella_player():
    """Make Umbrella the default player for every direct TMDb Helper widget."""
    if not xbmc.getCondVisibility("System.HasAddon(plugin.video.themoviedb.helper)"):
        return False
    if not xbmc.getCondVisibility("System.HasAddon(plugin.video.umbrella)"):
        return False

    source = xbmcvfs.translatePath(os.path.join(
        ADDON.getAddonInfo("path"), "resources", "tmdb-players",
        "umbrella.kodihome.json"))
    player_dir = xbmcvfs.translatePath(
        "special://profile/addon_data/plugin.video.themoviedb.helper/players")
    target = os.path.join(player_dir, "umbrella.kodihome.json")
    os.makedirs(player_dir, exist_ok=True)

    with open(source, "rb") as handle:
        expected = handle.read()
    current = b""
    try:
        with open(target, "rb") as handle:
            current = handle.read()
    except OSError:
        pass
    if current != expected:
        with open(target, "wb") as handle:
            handle.write(expected)

    helper = xbmcaddon.Addon("plugin.video.themoviedb.helper")
    helper.setSetting("default_player_movies",
                      "umbrella.kodihome.json play_movie")
    helper.setSetting("default_player_episodes",
                      "umbrella.kodihome.json play_episode")
    home = xbmcgui.Window(10000)
    home.setProperty("KodiHome.TMDbUmbrellaPlayer", "ready")

    # TMDb Helper owns Trakt-derived lists and is the sole remote scrobbler.
    provider_id = "script.module.tmdbhelper.sync.trakt"
    if xbmc.getCondVisibility("System.HasAddon(%s)" % provider_id):
        helper.setSetting("sync_provider_watched", "trakt")
        helper.setSetting("sync_provider_watchlist", "trakt")
        helper.setSetting("sync_provider_scrobbling", '["trakt"]')
        _update_trakt_status(home)
    else:
        _update_trakt_status(home)

    # Umbrella remains the resolver/player but does not send a second copy of
    # progress or watched status to Trakt.
    umbrella = xbmcaddon.Addon("plugin.video.umbrella")
    umbrella.setSetting("scrobble.source", "0")
    umbrella.setSetting("scrobble", "Local")
    umbrella.setSetting("trakt.markwatched", "false")
    return True


def main():
    home = xbmcgui.Window(10000)
    home.setProperty("KodiHome.ServiceLaunch", str(time.time()))
    home.setProperty("KodiHome.DiagnosticHeartbeat", str(int(time.time())))
    xbmc.log("Kodi Home: background service started", xbmc.LOGINFO)
    try:
        _install_tmdb_umbrella_player()
    except Exception as exc:
        xbmc.log("%s: TMDb Helper Umbrella player installation failed: %s" %
                 (LOG_PREFIX, exc), xbmc.LOGWARNING)
    try:
        _install_favourites_node()
    except Exception as exc:
        xbmc.log('%s: Favourites node installation failed: %s' % (LOG_PREFIX, exc), xbmc.LOGWARNING)
    try:
        _install_video_back_keymap()
        _install_home_context_keymap()
    except Exception as exc:
        xbmc.log("%s: video back keymap failed: %s" % (LOG_PREFIX, exc), xbmc.LOGWARNING)

    monitor = xbmc.Monitor()
    worker = threading.Thread(
        target=_refresh_app_artwork_cache,
        name="KodiHomeAppArtCache",
        daemon=True,
    )
    worker.start()
    # Give foreground widget requests a startup window before metadata maintenance.
    # Continue Watching itself renders only cached data, so its missing count
    # cache can be rebuilt shortly after the first rows are visible.
    next_metadata_refresh = time.monotonic() + 240
    # Let Home become interactive first, then fill missing episode-count and
    # metadata caches promptly in the background. Persisted counts make later
    # starts immediate.
    next_continue_refresh = time.monotonic() + 12
    previous = ""
    away = False
    widget_revisions = {}
    playback_source_cache = {}
    from resources.lib.kodihome import LocalStore
    spotlight_store = LocalStore(ADDON)
    playback_engine = _PlaybackEngine(spotlight_store)
    progress_slot_revision = None
    progress_identity_index = {}
    progress_scan_cursors = {}
    spotlight_signature = None
    pending_resets = {}
    previous_widget = None
    next_version_check = time.monotonic() + 10
    next_trakt_status_check = time.monotonic() + 5
    diagnostic_focus = []
    diagnostic_rows = {}
    diagnostic_alternatives = {}
    next_diagnostic = 0
    next_perf_log = 0
    while not monitor.waitForAbort(0.5):
        playback_engine.tick()
        perf_now = time.monotonic()
        if perf_now >= next_trakt_status_check:
            next_trakt_status_check = perf_now + 30
            previous_trakt, current_trakt = _update_trakt_status(home)
            if current_trakt == "tmdbhelper" and previous_trakt != current_trakt:
                xbmc.executebuiltin(
                    "RunPlugin(plugin://plugin.video.kodihome/?action=refresh_on_deck_cache)")
                xbmc.executebuiltin("Container.Refresh")
        if (perf_now >= next_perf_log and
                xbmc.getCondVisibility("System.GetBool(debug.showloginfo)")):
            next_perf_log = perf_now + 15
            controls = (301, *range(501, 511))
            visible = [control for control in controls
                       if xbmc.getCondVisibility("Control.IsVisible(%d)" % control)]
            updating = [control for control in visible
                        if xbmc.getCondVisibility("Container(%d).IsUpdating" % control)]
            xbmc.log("Kodi Home PERF event=home_status focus=%s visible=%s updating=%s idle_s=%s playing=%s" % (
                home.getFocusId(), len(visible), len(updating), xbmc.getGlobalIdleTime(),
                str(xbmc.Player().isPlaying()).lower()), xbmc.LOGINFO)
        try:
            revision = home.getProperty("KodiHome.PlaybackRevision")
            if revision != progress_slot_revision:
                all_rows = spotlight_store.list_widget_playback()
                progress_identity_index = {}
                for entry in all_rows:
                    kind = entry.get("media_type")
                    title = str(entry.get("title") or "").strip().casefold()
                    show = str(entry.get("show_title") or "").strip().casefold()
                    if kind == "episode" and show:
                        key = ("episode", show, str(entry.get("season")), str(entry.get("episode")))
                        progress_identity_index.setdefault(key, entry)
                        if entry.get("state") == "in_progress":
                            progress_identity_index.setdefault(("tvshow", show), entry)
                    elif kind == "movie" and title:
                        progress_identity_index.setdefault(("movie", title, str(entry.get("year") or "")), entry)
                rows = all_rows[:64]
                seen_active_shows = set()
                series_counts = {}
                for index in range(64):
                    prefix = "KodiHome.ProgressSlot.%d." % index
                    row = rows[index] if index < len(rows) else {}
                    duration = float(row.get("duration_seconds") or 0)
                    position = float(row.get("position_seconds") or 0)
                    percent = min(100, max(0, int(position * 100 / duration))) if duration > 0 else 0
                    show_key = str(row.get("show_title") or "").strip().casefold()
                    latest = bool(row.get("media_type") == "episode" and row.get("state") == "in_progress" and show_key and show_key not in seen_active_shows)
                    if latest:
                        seen_active_shows.add(show_key)
                    if row.get("media_type") == "episode" and show_key not in series_counts:
                        series_counts[show_key] = spotlight_store.get_series_episode_count(row.get("show_title"))
                    fields = {"LatestSeries": "true" if latest else None, "Type": row.get("media_type"), "Title": row.get("title"),
                              "Show": row.get("show_title"), "Year": row.get("year"),
                              "Season": row.get("season"), "Episode": row.get("episode"),
                              "State": row.get("state"), "Percent": percent if row else None,
                              "Remaining": series_counts.get(show_key) if row.get("media_type") == "episode" else None}
                    for field, value in fields.items():
                        if value is None:
                            home.clearProperty(prefix + field)
                        else:
                            home.setProperty(prefix + field, str(value))
                progress_slot_revision = revision
        except Exception as exc:
            xbmc.log("%s: progress slot publication failed: %s" % (LOG_PREFIX, exc), xbmc.LOGWARNING)
        try:
            home.setProperty("KodiHome.DiagnosticHeartbeat", str(int(time.time())))
            if xbmcgui.getCurrentWindowId() == 10000 and time.monotonic() >= next_diagnostic:
                next_diagnostic = time.monotonic() + 1
                focus = home.getFocusId()
                # Expensive identity probes are only needed during debug logging.
                if xbmc.getCondVisibility("System.GetBool(debug.showloginfo)"):
                    # Read absolute list positions without changing native items.
                    # Diagnostic only: do not alter playback or widget content.
                    for control in (301, *range(501, 511)):
                        if not xbmc.getCondVisibility("Control.IsVisible(%d)" % control):
                            continue
                        count_label = xbmc.getInfoLabel("Container(%d).NumItems" % control)
                        try:
                            count = max(0, int(count_label))
                        except (ValueError, TypeError):
                            count = 0
                        # Rotate bounded batches rather than scan entire widgets every second.
                        cursor = progress_scan_cursors.get(control, 0)
                        if cursor >= count:
                            cursor = 0
                        stop = min(count, cursor + 8)
                        progress_scan_cursors[control] = stop
                        for index in range(cursor, stop):
                            prefix_at = "Container(%d).ListItemAbsolute(%d)." % (control, index)
                            title_at = xbmc.getInfoLabel(prefix_at + "Title")
                            key_at = "KodiHome.IdentityProbe.%d.%d" % (control, index)
                            match_at = None
                            if title_at:
                                kind_at = xbmc.getInfoLabel(prefix_at + "DBType")
                                title_key = title_at.strip().casefold()
                                show_key = xbmc.getInfoLabel(prefix_at + "TVShowTitle").strip().casefold()
                                if kind_at == "episode":
                                    identity = ("episode", show_key, xbmc.getInfoLabel(prefix_at + "Season"), xbmc.getInfoLabel(prefix_at + "Episode"))
                                elif kind_at == "tvshow":
                                    identity = ("tvshow", title_key)
                                else:
                                    identity = (kind_at, title_key, xbmc.getInfoLabel(prefix_at + "Year"))
                                match_at = progress_identity_index.get(identity)
                            match_property = "KodiHome.IdentityMatch.%d.%d" % (control, index)
                            if match_at:
                                duration_at = float(match_at.get("duration_seconds") or 0)
                                position_at = float(match_at.get("position_seconds") or 0)
                                home.setProperty(match_property, json.dumps({"state": match_at.get("state"), "percent": min(100, max(0, int(position_at * 100 / duration_at))) if duration_at else 0}))
                            else:
                                home.clearProperty(match_property)
                            if title_at:
                                home.setProperty(key_at, json.dumps({
                                    "title": title_at,
                                    "type": xbmc.getInfoLabel(prefix_at + "DBType"),
                                    "show": xbmc.getInfoLabel(prefix_at + "TVShowTitle"),
                                    "season": xbmc.getInfoLabel(prefix_at + "Season"),
                                    "episode": xbmc.getInfoLabel(prefix_at + "Episode"),
                                    "imdb": xbmc.getInfoLabel(prefix_at + "UniqueID(imdb)"),
                                }, ensure_ascii=False))
                            else:
                                home.clearProperty(key_at)
                visible = [n for n in range(501, 511) if xbmc.getCondVisibility("Control.IsVisible(%d)" % n)]
                apps = [n for n in visible if xbmc.getInfoLabel("Container(%d).ListItem.Property(KodiHome.AppTile)" % n) == "true"]
                home.setProperty("KodiHome.DiagnosticNav", "Rows:%s Apps:%s Spot:%s" % (",".join(map(str, visible)) or "-", ",".join(map(str, apps)) or "-", "Y" if xbmc.getCondVisibility("Control.IsVisible(301)") else "N"))
                if not diagnostic_focus or diagnostic_focus[-1] != focus:
                    diagnostic_focus = (diagnostic_focus + [focus])[-8:]
                home.setProperty("KodiHome.DiagnosticFocus", " > ".join(map(str, diagnostic_focus)))
                if focus == 301 or 311 <= focus <= 318 or 501 <= focus <= 510:
                    sample = 301 if 311 <= focus <= 318 else focus
                    prefix = "Container(%d).ListItem." % sample
                    if xbmc.getInfoLabel(prefix + "Property(KodiHome.AppTile)") == "true":
                        prefix = "Container(301).ListItem."
                    def safe_rating(field):
                        value = xbmc.getInfoLabel(prefix + field)
                        return value if value and len(value) <= 12 and all(c in "0123456789.%, " for c in value) else "-"
                    cert = xbmc.getInfoLabel(prefix + "MPAA")
                    cert = cert[:24] if cert and all(c.isalnum() or c in " -:" for c in cert) else "-"
                    diagnostic_rows[str(sample)] = "%s I:%s RT:%s UK:%s" % (sample, safe_rating("Rating(imdb)"), safe_rating("Property(RottenTomatoes_Rating)"), cert)
                    alternatives = [safe_rating(field) for field in ("Rating", "Rating(tmdb)", "Property(IMDb_Rating)", "Property(imdb_rating)", "Property(rating.imdb)", "Property(rating.rottentomatoes)")]
                    kind = xbmc.getInfoLabel(prefix + "DBType")
                    kind = kind if kind in ("movie", "tvshow", "episode", "season", "video") else "-"
                    diagnostic_alternatives[str(sample)] = "%s %s %s H:%s" % (sample, kind, "/".join(alternatives), home.getProperty("TMDbHelper.WidgetContainer") or "-")
                    home.setProperty("KodiHome.DiagnosticAlternatives", json.dumps(diagnostic_alternatives))
                    home.setProperty("KodiHome.DiagnosticRows", json.dumps(diagnostic_rows))
                    home.setProperty("KodiHome.DiagnosticHelper", "I:%s RT:%s" % tuple("present" if home.getProperty("TMDbHelper.ListItem." + k) else "-" for k in ("IMDb_Rating", "RottenTomatoes_Rating")))
        except Exception as exc:
            home.setProperty("KodiHome.DiagnosticError", type(exc).__name__)
        if time.monotonic() >= next_version_check:
            next_version_check = time.monotonic() + 30
            try:
                _notify_installed_versions()
            except Exception as exc:
                xbmc.log("%s: version notification failed: %s" % (LOG_PREFIX, exc), xbmc.LOGWARNING)
        if xbmcgui.getCurrentWindowId() == 10000 or 11101 <= xbmcgui.getCurrentWindowId() <= 11119:
            try:
                _update_hero_date(home)
            except Exception:
                home.clearProperty("KodiHome.HeroDateSource")
                home.clearProperty("KodiHome.HeroDateUK")
            try:
                prefix = "Container(301).ListItem."
                kind = xbmc.getInfoLabel(prefix + "DBType")
                tmdb = xbmc.getInfoLabel(prefix + "UniqueID(tmdb)") or xbmc.getInfoLabel(prefix + "Property(tmdb_id)")
                dbid = xbmc.getInfoLabel(prefix + "DBID")
                signature = (kind, tmdb, dbid, home.getProperty("KodiHome.WatchlistRevision"))
                if signature != spotlight_signature:
                    saved = False
                    if kind in ("movie", "tvshow"):
                        for row in spotlight_store.list_watchlist("all"):
                            ids = (row.get("metadata") or {}).get("uniqueid") or {}
                            if row["media_type"] == kind and ((tmdb.isdigit() and str(ids.get("tmdb", "")) == tmdb) or (dbid.isdigit() and int(dbid) > 0 and int(row.get("kodi_db_id") or 0) == int(dbid))):
                                saved = True
                                break
                    home.setProperty("KodiHome.SpotlightWatchlistLabel", "Remove from Watchlist" if saved else "Add to Watchlist")
                    home.setProperty("KodiHome.SpotlightWatchlistIcon", "special://skin/extras/icons/bookmark.png" if saved else "special://skin/extras/icons/bookmark-regular.png")
                    spotlight_signature = signature
            except Exception:
                home.clearProperty("KodiHome.SpotlightWatchlistLabel")
                home.clearProperty("KodiHome.SpotlightWatchlistIcon")
                spotlight_signature = None

        # Count/metadata work runs only after visible containers finish updating.
        # Count rebuilds may start while the user navigates; making them require
        # ten idle seconds caused the white cards never to return in normal use.
        now = time.monotonic()
        continue_due = now >= next_continue_refresh
        metadata_due = now >= next_metadata_refresh
        maintenance_due = continue_due or metadata_due
        maintenance_ready = (maintenance_due and not xbmc.Player().isPlaying()
                             and not xbmc.getCondVisibility("Window.IsActive(busydialog) | Window.IsActive(contextmenu) | Window.IsActive(selectdialog)"))
        if maintenance_ready:
            maintenance_controls = (301, *range(501, 511))
            focused_control = home.getProperty("KodiHome.FocusedWidget")
            if focused_control.isdigit():
                maintenance_controls += (int(focused_control),)
            maintenance_ready = not any(xbmc.getCondVisibility("Container(%d).IsUpdating" % control)
                                        for control in maintenance_controls)
        if maintenance_ready and continue_due and xbmc.getGlobalIdleTime() >= 3:
            next_continue_refresh = time.monotonic() + 300
            xbmc.executebuiltin("RunPlugin(plugin://plugin.video.kodihome/?action=refresh_continue_metadata)")

        elif maintenance_ready and metadata_due and xbmc.getGlobalIdleTime() >= 10:
            next_metadata_refresh = time.monotonic() + 3600
            xbmc.executebuiltin("RunPlugin(plugin://plugin.video.kodihome/?action=refresh_watchlist_metadata)")

        # Focus callbacks can fire before a widget's ListItem is populated.
        # Resolve the real focus after loading, without moving the selection.
        try:
            if xbmcgui.getCurrentWindowId() == 10000 and not xbmc.getCondVisibility("Window.IsActive(contextmenu) | Window.IsActive(selectdialog) | Window.IsActive(busydialog)"):
                control = home.getFocusId()
                is_app = (501 <= control <= 510 and
                          xbmc.getInfoLabel("Container(%d).ListItem.Property(KodiHome.AppTile)" % control) == "true")
                if is_app and home.getProperty("TMDbHelper.WidgetContainer") != "301":
                    home.setProperty("TMDbHelper.WidgetContainer", "301")
                    home.setProperty("KodiHome.HeroMetadataRedirect", "true")
                elif not is_app and home.getProperty("KodiHome.HeroMetadataRedirect") == "true":
                    if 501 <= control <= 510:
                        home.setProperty("TMDbHelper.WidgetContainer", str(control))
                    home.clearProperty("KodiHome.HeroMetadataRedirect")
        except Exception:
            pass
        # Existing generated widgets need not be recreated to receive revisions.
        if xbmcgui.getCurrentWindowId() == 10000:
            revision = home.getProperty("KodiHome.WatchlistRevision")
            for widget in range(501, 511):
                key = "KodiHome.WatchlistWidgetRevision.%d" % widget
                path = xbmc.getInfoLabel("Container(%d).FolderPath" % widget)
                if (xbmc.getInfoLabel("Container(%d).ListItem.Property(KodiHome.WatchlistWidget)" % widget) or (path.startswith("plugin://plugin.video.kodihome/") and "action=watchlist_items" in path)):
                    if revision and home.getProperty(key) != revision:
                        home.setProperty(key, revision)
                elif path and home.getProperty(key) and not xbmc.getCondVisibility("Container(%d).IsUpdating" % widget):
                    home.clearProperty(key)
        # Discover additional widgets through the shared skin focus registration.
        active_window = xbmcgui.getCurrentWindowId()
        registered_widget = home.getProperty("KodiHome.FocusedWidget")
        registered_control = int(registered_widget) if registered_widget.isdigit() else 0
        dynamic_widget = (
            registered_control > 0
            and xbmc.getCondVisibility("Control.HasFocus(%d)" % registered_control)
            and bool(xbmc.getInfoLabel("Container(%d).FolderPath" % registered_control))
        )
        # Refresh only enriched video widgets, once per playback revision, at rest.
        if (active_window == 10000 or 11101 <= active_window <= 11119 or dynamic_widget) and not xbmc.Player().isPlaying():
            revision = home.getProperty("KodiHome.PlaybackRevision")
            controls = (301, *range(501, 511))
            if dynamic_widget and registered_control not in controls:
                controls += (registered_control,)
            for widget in controls:
                key = "KodiHome.ProgressWidgetRevision.%d" % widget
                path = xbmc.getInfoLabel("Container(%d).FolderPath" % widget)
                # Skip repeat calculations only while the observed source and
                # published property are unchanged. Loading sources are retried.
                observed = (active_window, path, revision, home.getProperty(key))
                if playback_source_cache.get(widget) == observed:
                    continue
                # Control IDs are reused across hubs and source configurations.
                # Track windows in the observation cache; share tokens for identical sources.
                from urllib.parse import urlsplit, parse_qs
                from hashlib import sha256
                source = urlsplit(path)
                action = parse_qs(source.query).get("action", [""])[0]
                # Native progress/count overlays are fed by ProgressSlot
                # properties and do not need every widget directory rebuilt.
                # On Deck changes membership after completion and must replace
                # the completed episode with TMDb Helper's new next episode.
                enriched = (source.scheme == "plugin" and source.netloc == "plugin.video.kodihome" and
                            action in ("on_deck", "continue_watching"))
                if xbmc.getCondVisibility("Container(%d).IsUpdating" % widget):
                    continue
                if enriched and revision:
                    # FolderPath can contain the skin's own refresh parameters.
                    # Exclude them so updating a token cannot trigger another update.
                    from urllib.parse import parse_qsl
                    source_params = sorted((name, value) for name, value in parse_qsl(source.query, keep_blank_values=True)
                                           if name not in ("khprogress", "khrefresh", "revision"))
                    source_id = sha256(repr((source.scheme, source.netloc, source.path, source_params)).encode("utf-8")).hexdigest()
                    token = "%s:%s" % (revision, source_id)
                    if home.getProperty(key) != token:
                        home.setProperty(key, token)
                elif path and not enriched and home.getProperty(key):
                    home.clearProperty(key)
                playback_source_cache[widget] = (active_window, path, revision, home.getProperty(key))
        # Position resets are scoped to the actual hub window and control.
        window_id = xbmcgui.getCurrentWindowId()
        if window_id == 10000 or 11101 <= window_id <= 11119:
            try:
                focused = xbmcgui.Window(window_id).getFocusId()
                now = time.monotonic()
                modal = xbmc.getCondVisibility("Window.IsActive(contextmenu) | Window.IsActive(selectdialog) | Window.IsActive(busydialog)")
                if not modal:
                    home.clearProperty("KodiHome.DepartedWidget")
                    # Shared skin widget includes register their actual control ID.
                    # Keep legacy slots and Spotlight as a compatibility fallback.
                    registered = home.getProperty("KodiHome.FocusedWidget")
                    is_widget = focused == 301 or 501 <= focused <= 510 or (
                        focused > 0 and registered == str(focused)
                        and xbmc.getInfoLabel("Container(%d).CurrentItem" % focused).isdigit()
                    )
                    current_widget = (window_id, focused) if is_widget else None
                    if previous_widget is not None and previous_widget != current_widget:
                        old_window, old_control = previous_widget
                        if old_window == window_id:
                            position = xbmc.getInfoLabel("Container(%d).CurrentItem" % old_control)
                            if position.isdigit() and int(position) > 1:
                                # Kodi ignores Control.Move for an unfocused list.
                                # Reset it safely when that row next receives focus.
                                pending_resets[(old_window, old_control)] = now
                    previous_widget = current_widget
                if window_id == 10000:
                    for widget in range(501, 511):
                        revision_pair = tuple(home.getProperty(key % widget) for key in (
                            "KodiHome.WatchlistWidgetRevision.%d",
                            "KodiHome.ManualWidgetRefresh.%d",
                        ))
                        old_pair = widget_revisions.get(widget)
                        widget_revisions[widget] = revision_pair
                        if old_pair is not None and any(new and new != old for new, old in zip(revision_pair, old_pair)):
                            pending_resets[(window_id, widget)] = now
                key = (window_id, focused)
                if key in pending_resets and not modal:
                    if now - pending_resets[key] >= 0 and not xbmc.getCondVisibility("Container(%d).IsUpdating" % focused):
                        if xbmcgui.getCurrentWindowId() == window_id and xbmcgui.Window(window_id).getFocusId() == focused:
                            pending_resets.pop(key, None)
                            xbmc.executebuiltin("SetFocus(%d,0,absolute)" % focused)
            except Exception as exc:
                xbmc.log("%s: widget reset failed: %s" % (LOG_PREFIX, exc), xbmc.LOGDEBUG)
        else:
            previous_widget = None
        raw = home.getProperty("KodiHome.LauncherReturn")
        if raw != previous:
            previous = raw
            away = False
            if raw:
                xbmc.log("Kodi Home MRU: service received launcher request", xbmc.LOGWARNING)
        if not raw:
            continue
        try:
            pending = json.loads(raw)
            elapsed = time.time() - pending["started"]
            same_window = xbmcgui.getCurrentWindowId() == pending["window"]
            idle = xbmc.getGlobalIdleTime()
            if not same_window or idle >= 3:
                away = True
            android = pending.get("kind") == "android"
            if elapsed < 3 or not same_window:
                continue
            if not android and (not away or idle >= 2):
                continue
            if xbmc.getCondVisibility("Window.IsActive(contextmenu) | Window.IsActive(selectdialog) | Window.IsActive(busydialog)"):
                continue
            control = pending["control"]
            group = str(pending["group"])
            if android:
                matches = [c for c in range(501, 511)
                           if xbmc.getInfoLabel("Container(%d).ListItem.Property(KodiHome.LauncherGroup)" % c) == group]
                if not matches:
                    continue
                home.clearProperty("KodiHome.LauncherReturn")
                home.clearProperty("KodiHome.LauncherDirty." + group)
                for c in matches:
                    home.setProperty("KodiHome.LauncherRevision.%d" % c, str(time.time()))
                    xbmc.log("Kodi Home MRU: Android revision control=%s group=%s" % (c, group), xbmc.LOGWARNING)
                continue
            if not xbmc.getCondVisibility("Control.HasFocus(%d)" % control):
                continue
            if xbmc.getInfoLabel("Container(%d).ListItem.Property(KodiHome.LauncherGroup)" % control) != group:
                continue
            home.clearProperty("KodiHome.LauncherReturn")
            home.clearProperty("KodiHome.LauncherDirty." + group)
            # Container.Refresh only refreshes the active media directory, not
            # the skin's cached plugin-backed widget. Recreate the skin controls
            # once, after a launcher return, so the directory is requested again.
            home.setProperty("KodiHome.LauncherRevision.%d" % control, str(time.time()))
            xbmc.log("Kodi Home MRU: service revision control=%s group=%s" % (control, group), xbmc.LOGWARNING)
            # Use the shared reset queue after the refreshed directory settles.
            pending_resets[(pending["window"], control)] = time.monotonic()
        except Exception as exc:
            home.clearProperty("KodiHome.LauncherReturn")
            xbmc.log("%s: launcher return refresh failed: %s" % (LOG_PREFIX, exc), xbmc.LOGWARNING)


def _spotlight_up():
    if xbmcgui.getCurrentWindowId() != 10000:
        return
    for control in range(510, 500, -1):
        try:
            count = int(xbmc.getInfoLabel("Container(%d).NumItems" % control) or "0")
        except ValueError:
            continue
        if count <= 0:
            continue
        label = xbmc.getInfoLabel("Container(%d).ListItemAbsolute(0).Label" % control)
        if count == 1 and label == xbmc.getLocalizedString(31046):
            continue
        try:
            xbmcgui.Window(10000).setFocusId(control)
            if xbmcgui.Window(10000).getFocusId() == control:
                return
        except RuntimeError:
            continue
    xbmc.executebuiltin("SetFocus(602)")


if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] == "spotlight_up":
        _spotlight_up()
    elif len(sys.argv) > 1 and sys.argv[1] == "launcher_context":
        _home_context()
    else:
        main()
