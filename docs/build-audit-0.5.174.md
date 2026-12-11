# Kodi Home 0.5.174 build audit

## Runtime findings

- Home wrapped every configured widget in `progress_widget_raw`, including Skin Variables dynamic JSON feeds.
- Kodi serialised the nested Python directory providers. In the supplied debug log, `Originals.json` did not start until about 16 seconds after Home began refreshing.
- Progress and remaining-episode overlays no longer require that wrapper: the background service publishes 64 identity-matched progress slots directly to the skin.
- Skin Variables, Umbrella and TMDb Helper rows now use their native paths. Kodi Home folders retain their own revision suffixes for local list refreshes.

## Removed code

- Unused app-library feed path helper.
- Disabled Umbrella-folder stub.
- Superseded plug-in-side app fanart cache/matching implementation (the background service owns this work).
- Unused Umbrella-progress and Kodi-library metadata index builders.
- Obsolete earliest-history count boundary. Counts now start from the current local watch position and include every released unwatched episode in later seasons.

## Debug performance records

With Kodi debug logging enabled, filter the log for `Kodi Home PERF`:

- `event=request`: total Kodi Home plug-in request time.
- `event=widget`: explicit enriched-widget cache source, row count and duration.
- `event=continue_watching`: local list row counts and render time.
- `event=episode_count`: provider count duration, seasons scanned and result.
- `event=home_status`: visible/updating Home containers, focus, idle time and playback state every 15 seconds.

These records are disabled outside Kodi debug mode.

## Playback source selection

The OSD server-stack button calls Umbrella's supported `alterSources` action with the playing item's saved identity and current resume position. Umbrella then opens its native source-selection flow. Umbrella does not expose its active resolved stream or source list as a public directory/API, so Kodi Home cannot safely render an inline list with the current stream highlighted. Source selection remains owned by Umbrella to avoid duplicating resolver and debrid logic.
