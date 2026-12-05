# Kodi Home architecture

## Components

### Skin layer (skin/)

The Arctic Fuse 3 integration presents the Apps and Library hubs and the media information panel. The Shield baseline is Arctic Fuse 3.4.18. Keep skin changes isolated and traceable.

### Kodi Home add-on (addon/)

The Kodi Home video add-on provides independent Continue Watching, Browse
Series, Apps, Kodi Favourites, Umbrella Networks, library, and Watchlist routes.
Watchlist membership changes only through explicit add/remove actions.

The startup service observes Kodi's active video player. A testable state
machine excludes pauses, buffering and seeks, qualifies after 30 seconds of
real forward playback, checkpoints every 30 seconds and on stop, and marks
playback complete at 90%. Only stable metadata and replayable plugin/library
paths are saved; resolved HTTP stream URLs are rejected.

### Build and release tools (tools/)

Build from checked-in source and verify package contents and version metadata before release. Do not construct a new package by overlaying a few files onto an old Unified Lists ZIP.

## Data ownership

- **App groups:** local app identifiers, labels, group membership, sort order, selected logo, and selected background source.
- **Watchlist:** item identity, add date, release metadata, and the user's selected metadata/artwork values or source references.
- **Kodi library:** Kodi remains authoritative for library entries and .strm paths.
- **Playback:** local per-movie and per-episode checkpoints, completion history,
  hidden Continue Watching entries and next episodes. Umbrella's history is not
  read or modified.

## Manual Watchlist flow

1. The user selects an explicit Add to Watchlist action for a movie or TV show.
2. Kodi Home stores the item locally and refreshes available library metadata when the Watchlist is opened.
3. The user explicitly removes the item when desired.
4. Playing an item, selecting it, or opening its information page never changes Watchlist membership.

## Metadata and artwork

Metadata and fanart may come from available sources. Normalize them into Kodi list-item properties and use clear fallbacks so missing ratings, certificates, genres, logos, or fanart do not break the layout. IMDb and Rotten Tomatoes scores remain associated with their logos in the information panel.

## Visual behavior

- **Apps:** grey app tiles with white logos; the selected tile changes the hub background to app-specific artwork. Support either a moving branded background or a rotating pool of matching shows and films.
- **Library:** large, easy-to-read widgets with changing fanart and clear separation between library areas. Apply the same visual treatment to Umbrella .strm entries when artwork is available.
