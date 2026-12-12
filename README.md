# Kodi Home

A clean rebuild of the Kodi home experience for NVIDIA Shield and Kodi Omega.

## Project status

The add-on includes an NVIDIA Shield Apps hub with installed-app discovery, editable groups, app launching, brand-colour artwork, per-app hero sources and optional user-selected rotating image folders. The new On Deck foundation uses TMDb Helper for in-progress films, in-progress episodes and next-episode discovery, keeps Kodi Home's exact local resume checkpoints, and leaves playback/source resolution with the configured Umbrella player. A TMDb Helper source catalogue exposes Watchlist, History, Continue Watching and catalogue routes for a clean manual Home-widget rebuild. GitHub Actions builds the add-on and skin packages separately. This foundation branch is not published until Shield validation is complete.


Your Shield baseline is Arctic Fuse 3.4.18. The info-panel overlay and skin builder use the matching upstream 3.4.18 source and package as a separate add-on. The connected `jdfowkes-ai` fork declares 3.4.48. See [widget paths](docs/arctic-fuse-widgets.md) and [Apps hub details](docs/apps-hub.md).

## Product boundaries

- Umbrella remains responsible for stream resolution and its stream widgets.
- Kodi's video library remains enabled for Umbrella `.strm` entries.
- Kodi Home provides manual Watchlist management and independent Apps, Kodi Favourites, and Umbrella Networks views.
- Metadata and artwork may be collected from any available sources.

## Main areas

- **Information panel:** genres and the UK certificate icon; IMDb and Rotten Tomatoes logos and scores below the synopsis.
- **Apps hub:** user-managed Shield apps and groups, branded app tiles, and app-specific changing fanart or moving artwork.
- **Library hub:** prominent library widgets and fanart for Kodi library entries, including Umbrella `.strm` items.
- **Watchlist:** manually add and remove library titles, with Released, Unreleased, and All views.

See [requirements](docs/requirements.md), [architecture](docs/architecture.md), and the [add-on source](addon/README.md).
