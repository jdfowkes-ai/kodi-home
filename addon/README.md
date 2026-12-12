# Kodi Home add-on

Kodi Home provides a TMDb Helper-led On Deck experience, a protected local
resume engine, a manually
managed Watchlist, and an NVIDIA Shield Apps hub.

- Watchlist entries are added and removed only through explicit user actions. Playback never removes an entry.
- Watchlist views include All, Released, and Unreleased. Opening the Watchlist refreshes available metadata from linked Kodi library items.
- Kodi Favourites and Umbrella Networks have independent plugin routes.
- The Apps hub supports installed-app discovery, editable groups, app launch, custom logos and backgrounds, rotating image folders, explicitly selected app fanart, and configurable live content feeds.
- The background service qualifies real forward playback after 30 seconds,
  checkpoints every 30 seconds and on stop, and completes items at 90%.
- On Deck discovers in-progress films, episodes and next episodes through
  TMDb Helper. Exact saved resume points remain local to Kodi Home. Movies and
  individual episodes have separate records, multiple episodes from one show
  can coexist, and completed episodes can enqueue their next episode.
- Browse Series is built from the same local records. Old plugin routes and
  database data are retained during upgrade; schema migration creates a
  one-time pre-v11 SQLite backup.

GitHub Actions packages the add-on and publishes the Kodi repository. The latest changes require verification on the NVIDIA Shield.
