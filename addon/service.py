"""Kodi Home lightweight background service.

Recovery profile: Apps/keymaps and TMDb Helper -> Umbrella configuration only.
TMDb Helper owns Trakt progress; an event-only monitor restores resolved-stream identity. This service deliberately performs no playback sampling,
widget scanning, artwork indexing or automatic container refreshes.
"""

import json
import os
import sys
import time
from xml.sax.saxutils import escape

import xbmc
import xbmcaddon
import xbmcgui
import xbmcvfs


ADDON = xbmcaddon.Addon("plugin.video.kodihome")
LOG_PREFIX = "Kodi Home"


class _TMDbPlaybackIdentity(xbmc.Player):
    """Restore the movie/episode identity lost when Umbrella resolves a stream."""

    def onPlayBackStarted(self):
        self._stamp_identity()

    def onAVStarted(self):
        self._stamp_identity()

    def _stamp_identity(self):
        if not self.isPlayingVideo():
            return
        try:
            from tmdbhelper.lib.player.action.playerstring import read_playerstring
            identity = read_playerstring() or {}
            tmdb_type = str(identity.get("tmdb_type") or "").lower()
            season = identity.get("season")
            episode = identity.get("episode")
            media_type = "episode" if tmdb_type in ("tv", "season", "episode") and season is not None and episode is not None else "movie" if tmdb_type == "movie" else ""
            if not media_type:
                return

            tag = self.getVideoInfoTag()
            tag.setMediaType(media_type)
            unique_ids = {}
            try:
                unique_ids.update(tag.getUniqueIDs() or {})
            except Exception:
                pass
            tmdb_id = str(identity.get("tmdb_id") or "").strip()
            imdb_id = str(identity.get("imdb_id") or "").strip()
            tvdb_id = str(identity.get("tvdb_id") or "").strip()
            if media_type == "episode":
                if tmdb_id:
                    unique_ids["tvshow.tmdb"] = tmdb_id
                tag.setSeason(int(season))
                tag.setEpisode(int(episode))
                show = identity.get("tvshowtitle") or identity.get("showname")
                if show:
                    tag.setTvShowTitle(str(show))
            elif tmdb_id:
                unique_ids["tmdb"] = tmdb_id
            if imdb_id:
                unique_ids["imdb"] = imdb_id
            if tvdb_id:
                unique_ids["tvdb"] = tvdb_id
            if unique_ids:
                tag.setUniqueIDs(unique_ids, "tmdb" if media_type == "movie" and tmdb_id else "")
            xbmc.log("%s: restored TMDb playback identity type=%s tmdb=%s" %
                     (LOG_PREFIX, media_type, tmdb_id), xbmc.LOGINFO)
        except Exception as exc:
            xbmc.log("%s: playback identity restore failed: %s" %
                     (LOG_PREFIX, exc), xbmc.LOGWARNING)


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
        xbmc.executebuiltin(
            "RunPlugin(plugin://plugin.video.kodihome/?action=launcher_context)")
    else:
        xbmc.executebuiltin("Action(ContextMenu)")


def _install_home_context_keymap():
    directory = xbmcvfs.translatePath("special://profile/keymaps")
    os.makedirs(directory, exist_ok=True)
    path = os.path.join(directory, "zz_kodihome_home_context.xml")
    script = escape("RunScript(" + ADDON.getAddonInfo("path") +
                    "/service.py,launcher_context)")
    payload = (
        "<keymap><Home><keyboard><c>" + script + "</c>"
        "<return mod=\"longpress\">" + script + "</return></keyboard>"
        "<remote><select mod=\"longpress\">" + script +
        "</select></remote></Home></keymap>"
    )
    current = ""
    try:
        with open(path, encoding="utf-8") as handle:
            current = handle.read()
    except OSError:
        pass
    if current != payload:
        with open(path, "w", encoding="utf-8") as handle:
            handle.write(payload)
        xbmc.executebuiltin("ReloadKeymaps")


def _install_video_back_keymap():
    directory = xbmcvfs.translatePath("special://profile/keymaps")
    os.makedirs(directory, exist_ok=True)
    path = os.path.join(directory, "zz_kodihome_video_back.xml")
    payload = (
        "<keymap><FullscreenVideo><remote><back>Stop</back></remote>"
        "<keyboard><backspace>Stop</backspace><escape>Stop</escape>"
        "<key id=\"61467\">Stop</key></keyboard>"
        "<gamepad><back>Stop</back></gamepad></FullscreenVideo></keymap>"
    )
    current = ""
    try:
        with open(path, encoding="utf-8") as handle:
            current = handle.read()
    except OSError:
        pass
    if current != payload:
        with open(path, "w", encoding="utf-8") as handle:
            handle.write(payload)
        xbmc.executebuiltin("ReloadKeymaps")


def _install_favourites_node():
    """Expose Kodi Favourites without scanning or rebuilding the video library."""
    directory = xbmcvfs.translatePath("special://profile/library/video")
    os.makedirs(directory, exist_ok=True)
    path = os.path.join(directory, "kodihome_favourites.xml")
    payload = (
        '<node order="99" type="folder"><label>Kodi Favourites</label>'
        '<icon>DefaultFavourites.png</icon>'
        '<path>plugin://plugin.video.kodihome/?action=kodi_favourites</path></node>'
    )
    current = ""
    try:
        with open(path, encoding="utf-8") as handle:
            current = handle.read()
    except OSError:
        pass
    if current != payload:
        with open(path, "w", encoding="utf-8") as handle:
            handle.write(payload)


def _trakt_status(home):
    provider_id = "script.module.tmdbhelper.sync.trakt"
    if not xbmc.getCondVisibility("System.HasAddon(%s)" % provider_id):
        status = "provider_missing"
    else:
        provider = xbmcaddon.Addon(provider_id)
        status = ("tmdbhelper" if str(provider.getSetting("token") or "").strip()
                  else "authorization_required")
    home.setProperty("KodiHome.TraktScrobbler", status)
    return status


def _install_tmdb_umbrella_player():
    """Configure one playback route and one remote progress owner."""
    if not xbmc.getCondVisibility(
            "System.HasAddon(plugin.video.themoviedb.helper)"):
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

    provider_id = "script.module.tmdbhelper.sync.trakt"
    if xbmc.getCondVisibility("System.HasAddon(%s)" % provider_id):
        # TMDb Helper owns the authorised Trakt account and playback writes.
        # The event-only identity monitor above restores metadata that Umbrella
        # can drop while resolving the final stream.
        helper.setSetting("sync_provider_watched", "trakt")
        helper.setSetting("sync_provider_watchlist", "trakt")
        helper.setSetting("sync_provider_scrobbling", '["trakt"]')

    # Prevent a second scrobbler if Umbrella is separately authorised.
    umbrella = xbmcaddon.Addon("plugin.video.umbrella")
    umbrella.setSetting("scrobble.source", "0")
    umbrella.setSetting("scrobble", "Local")
    umbrella.setSetting("trakt.markwatched", "false")

    home = xbmcgui.Window(10000)
    home.setProperty("KodiHome.TMDbUmbrellaPlayer", "ready")
    _trakt_status(home)
    return True


def main():
    if len(sys.argv) > 1 and sys.argv[1] == "launcher_context":
        _home_context()
        return

    home = xbmcgui.Window(10000)
    home.setProperty("KodiHome.ServiceLaunch", str(time.time()))
    home.setProperty("KodiHome.RecoveryMode", "lightweight")
    xbmc.log(LOG_PREFIX + ": lightweight recovery service started",
             xbmc.LOGINFO)

    for task, label in (
            (_install_tmdb_umbrella_player, "TMDb/Umbrella setup"),
            (_install_favourites_node, "Favourites setup"),
            (_install_video_back_keymap, "video Back keymap"),
            (_install_home_context_keymap, "Apps context keymap")):
        try:
            task()
        except Exception as exc:
            xbmc.log("%s: %s failed: %s" % (LOG_PREFIX, label, exc),
                     xbmc.LOGWARNING)

    identity_player = _TMDbPlaybackIdentity()
    monitor = xbmc.Monitor()
    next_status = 0.0
    while not monitor.waitForAbort(5.0):
        now = time.time()
        home.setProperty("KodiHome.DiagnosticHeartbeat", str(int(now)))
        if now >= next_status:
            next_status = now + 300.0
            try:
                _trakt_status(home)
            except Exception as exc:
                xbmc.log("%s: Trakt status check failed: %s" %
                         (LOG_PREFIX, exc), xbmc.LOGDEBUG)


if __name__ == "__main__":
    main()
