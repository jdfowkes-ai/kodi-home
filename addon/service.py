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


def main():
    try:
        _install_video_back_keymap()
        _install_home_context_keymap()
    except Exception as exc:
        xbmc.log("%s: video back keymap failed: %s" % (LOG_PREFIX, exc), xbmc.LOGWARNING)

    # The service now only refreshes the Apps hub's background artwork cache.
    # Playback is not monitored, and Watchlist entries remain until manually removed.
    monitor = xbmc.Monitor()
    worker = threading.Thread(
        target=_refresh_app_artwork_cache,
        name="KodiHomeAppArtCache",
        daemon=True,
    )
    worker.start()
    home = xbmcgui.Window(10000)
    next_metadata_refresh = time.monotonic() + 90
    previous = ""
    away = False
    widget_revisions = {}
    pending_resets = {}
    previous_widget = None
    while not monitor.waitForAbort(0.5):
        if time.monotonic() >= next_metadata_refresh and not xbmc.Player().isPlaying():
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
        # Reset only the currently focused row after a revision settles.
        if xbmcgui.getCurrentWindowId() == 10000:
            try:
                focused = home.getFocusId()
                now = time.monotonic()
                modal = xbmc.getCondVisibility("Window.IsActive(contextmenu) | Window.IsActive(selectdialog) | Window.IsActive(busydialog)")
                if not modal:
                    current_widget = focused if 501 <= focused <= 510 else None
                    if previous_widget is not None and previous_widget != current_widget:
                        pending_resets[previous_widget] = now
                    previous_widget = current_widget
                for widget in range(501, 511):
                    revision_pair = tuple(home.getProperty(key % widget) for key in (
                        "KodiHome.WatchlistWidgetRevision.%d",
                        "KodiHome.ManualWidgetRefresh.%d",
                    ))
                    old_pair = widget_revisions.get(widget)
                    widget_revisions[widget] = revision_pair
                    if old_pair is not None and any(new and new != old for new, old in zip(revision_pair, old_pair)):
                        pending_resets[widget] = now
                    if widget not in pending_resets:
                        continue
                    elapsed = now - pending_resets[widget]
                    # Keep a deferred reset until the row is focused again.
                    # Never move focus to a different widget.
                    if focused != widget:
                        continue
                    if elapsed < 1.5 or xbmc.getCondVisibility(
                            "Container(%d).IsUpdating | Window.IsActive(contextmenu) | Window.IsActive(selectdialog) | Window.IsActive(busydialog)" % widget):
                        continue
                    pending_resets.pop(widget, None)
                    xbmc.executebuiltin("SetFocus(%d,0,absolute)" % widget)
            except Exception as exc:
                xbmc.log("%s: widget reset failed: %s" % (LOG_PREFIX, exc), xbmc.LOGDEBUG)
        else:
            if previous_widget is not None:
                pending_resets[previous_widget] = time.monotonic()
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
            xbmc.executebuiltin("SetFocus(%d,0,absolute)" % control)
        except Exception as exc:
            home.clearProperty("KodiHome.LauncherReturn")
            xbmc.log("%s: launcher return refresh failed: %s" % (LOG_PREFIX, exc), xbmc.LOGWARNING)


if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] == "launcher_context":
        _home_context()
    else:
        main()
