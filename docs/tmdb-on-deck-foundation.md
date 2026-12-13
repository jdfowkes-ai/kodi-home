# TMDb Helper On Deck foundation

## Ownership boundaries

- TMDb Helper owns list discovery, metadata and catalogue directories.
- Kodi Home owns the Apps experience and exact locally recorded resume checkpoints.
- Umbrella owns playback resolution and source selection through the configured TMDb Helper player.

## On Deck

`plugin://plugin.video.kodihome/?action=on_deck` merges the documented TMDb Helper sync routes for in-progress films, in-progress episodes and next episodes. Provider rows are de-duplicated by movie or exact episode identity.

The last successful provider response is persisted. Home receives that snapshot immediately, while a stale snapshot is refreshed silently after the row is usable. A playback revision forces a live refresh so a completed episode can be replaced by the next episode.

When an exact On Deck item has a durable Kodi Home checkpoint, its target is changed to `play_local`; otherwise its original TMDb Helper target remains intact and reaches the configured Umbrella player.

## Manual widget rebuild

`plugin://plugin.video.kodihome/?action=tmdb_helper_sources` exposes stable shortcuts for On Deck, Watchlist, History, popular and trending lists. Every exposed TMDb Helper source is routed through the shared `tmdb_widget` bridge. The bridge applies an exact Kodi Home checkpoint when one exists; otherwise it preserves TMDb Helper's original playable target so the configured Umbrella player resolves playback. New sources added to this catalogue inherit the same behaviour automatically. Existing Apps data and the local playback database are not migrated or deleted.

## Release gate

The branch must not be published until On Deck membership, local resume, completed-item replacement, Umbrella playback and cached startup have been tested on the Shield.
