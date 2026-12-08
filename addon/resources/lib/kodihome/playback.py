"""Testable playback qualification and identity helpers for Kodi Home."""

import math
import time
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit

QUALIFY_SECONDS = 30.0
CHECKPOINT_SECONDS = 30.0
COMPLETE_RATIO = 0.90


def reconcile_requested_item(item, request):
    """Apply a trusted Kodi Home launch identity to incomplete player metadata."""
    result = dict(item or {})
    identity = (request or {}).get("identity") or {}
    key = str((request or {}).get("key") or "")
    media_type = str(identity.get("media_type") or "").lower()
    if not key or media_type not in ("movie", "episode"):
        return result
    def norm(value):
        return " ".join(str(value or "").casefold().split())
    if media_type == "episode":
        season, episode = _integer(identity.get("season")), _integer(identity.get("episode"))
        if season is None or episode is None or season < 0 or episode < 0:
            return result
        requested_show, player_show = norm(identity.get("show_title")), norm(result.get("show_title"))
        if not requested_show or (player_show and player_show != requested_show):
            return result
        fields = ("title", "show_title", "year", "season", "episode", "kodi_db_id")
    else:
        requested_title, player_title = norm(identity.get("title")), norm(result.get("title"))
        if not requested_title or (player_title and player_title != requested_title):
            return result
        fields = ("title", "year", "kodi_db_id")
    result["media_type"] = media_type
    for field in fields:
        if identity.get(field) not in (None, ""):
            result[field] = identity[field]
    for field in ("art", "metadata", "uniqueid"):
        if identity.get(field):
            result[field] = identity[field]
    result["item_key"] = key
    return result


def stable_item_key(item):
    """Return a stable movie or episode key without depending on Umbrella history."""
    media_type = str(item.get("media_type") or "").lower()
    if media_type not in ("movie", "episode"):
        return ""
    ids = item.get("uniqueid") or {}
    if media_type == "episode":
        season, episode = _integer(item.get("season")), _integer(item.get("episode"))
        if season is None or episode is None:
            return ""
        for provider in ("tmdb", "tvdb", "imdb"):
            value = str(ids.get(provider) or "").strip()
            if value:
                return "episode:%s:%s:s%02de%02d" % (provider, value, season, episode)
        show, year = _slug(item.get("show_title")), _integer(item.get("year")) or 0
        if show:
            return "episode:title:%s:%s:s%02de%02d" % (show, year, season, episode)
    else:
        for provider in ("tmdb", "imdb"):
            value = str(ids.get(provider) or "").strip()
            if value:
                return "movie:%s:%s" % (provider, value)
        title, year = _slug(item.get("title")), _integer(item.get("year")) or 0
        if title:
            return "movie:title:%s:%s" % (title, year)
    db_id = _integer(item.get("kodi_db_id"))
    return "%s:kodi:%s" % (media_type, db_id) if db_id else ""


def safe_playback_path(*values):
    """Keep replayable local/plugin paths and reject resolved HTTP streams."""
    for value in values:
        path = str(value or "").strip()
        if path.startswith(("plugin://", "videodb://", "library://", "special://",
                            "smb://", "nfs://", "upnp://", "stack://", "rar://", "zip://")):
            return path
        if path and "://" not in path:
            return path
    return ""


def safe_saved_replay_path(value):
    """Reject metadata-provider plugin routes while preserving real sources."""
    path = safe_playback_path(value)
    if path.startswith("plugin://") and not path.startswith("plugin://plugin.video.umbrella/"):
        return ""
    return path


def next_episode_path(path, season, episode):
    """Derive a next-episode plugin URL only when explicit query fields exist."""
    path = str(path or "")
    if not path.startswith("plugin://"):
        return ""
    parts = urlsplit(path)
    pairs = parse_qsl(parts.query, keep_blank_values=True)
    lowered = {key.lower() for key, _ in pairs}
    season_key = next((key for key in ("season", "season_number") if key in lowered), None)
    episode_key = next((key for key in ("episode", "episode_number") if key in lowered), None)
    if not season_key or not episode_key:
        return ""
    updated = []
    for key, value in pairs:
        if key.lower() == season_key:
            value = str(int(season))
        elif key.lower() == episode_key:
            value = str(int(episode) + 1)
        elif key.lower() in ("meta", "metadata", "title", "episode_title", "premiered", "firstaired", "plot", "thumb", "poster", "fanart", "episodeid", "episode_id"):
            # These fields describe the previous episode, not the new one.
            continue
        updated.append((key, value))
    return urlunsplit((parts.scheme, parts.netloc, parts.path, urlencode(updated), parts.fragment))


def umbrella_playback_path(item):
    """Build Umbrella's supported minimal play_Item route from saved metadata.

    Umbrella uses this same minimal form for its generated .strm library files,
    so a captured transient stream URL is not required for replay.
    """
    metadata = item.get("metadata") or {}
    media_type = str(item.get("media_type") or "")
    ids = metadata.get("uniqueid") or item.get("uniqueid") or {}
    if media_type == "episode":
        ids = metadata.get("series_ids") or {}
        if not metadata.get("series_year"):
            return ""
    if media_type not in ("movie", "episode"):
        return ""
    if not any(str(ids.get(key) or "").strip() for key in ("imdb", "tmdb", "tvdb")):
        return ""
    params = {
        "action": "play_Item",
        "title": item.get("title") or "",
        "year": (metadata.get("series_year") if media_type == "episode" else item.get("year")) or "",
        "imdb": ids.get("imdb") or "",
        "tmdb": ids.get("tmdb") or "",
        "tvdb": ids.get("tvdb") or "",
    }
    if media_type == "episode":
        params.update({
            "season": item.get("season") or 0,
            "episode": item.get("episode") or 0,
            "tvshowtitle": item.get("show_title") or "",
            "premiered": metadata.get("premiered") or metadata.get("firstaired") or "",
        })
    return "plugin://plugin.video.umbrella/?" + urlencode(params)


def ordered_continue_rows(progress, queued):
    """Mix progress and queued replacements in one newest-first widget order."""
    rows = [(dict(item), False) for item in progress]
    rows.extend((dict(item), True) for item in queued)
    return sorted(rows, key=lambda pair: (
        int(pair[0].get("updated_at") or 0), str(pair[0].get("item_key") or "")
    ), reverse=True)


def preferred_umbrella_replay_path(item, verified="", stored=""):
    """Prefer one clean route over captured resolver state."""
    verified = safe_saved_replay_path(verified)
    stored = safe_saved_replay_path(stored)
    generated = umbrella_playback_path(item)
    # Umbrella episode routes can carry parent-series identity that its
    # minimal play_Item form cannot reconstruct for every provider. Reuse a
    # route verified against the exact SxxExx item when available. The
    # redundant playback-time directory lookup remains removed.
    if str(item.get("media_type") or "") == "episode":
        return verified or generated or stored
    return generated or verified or stored


class PlaybackSession:
    """Count real forward playback and emit qualified durable checkpoints."""

    def __init__(self, item, clock=None, qualified=False):
        self.item = dict(item)
        self.clock = clock or time.monotonic
        self.last_clock = self.clock()
        self.last_position = None
        self.played_seconds = 0.0
        self.last_saved_played = 0.0
        # Existing Continue Watching entries save their final stop/seek point
        # immediately. The 30-second gate is only for adding new playback.
        self.qualified = bool(qualified)
        self.closed = False

    def sample(self, position, duration, speed=1):
        if self.closed or not _finite(position) or not _finite(duration) or duration <= 0:
            return None
        now = self.clock()
        wall = max(0.0, now - self.last_clock)
        position = max(0.0, min(float(position), float(duration)))
        if self.last_position is not None and speed > 0:
            advance = position - self.last_position
            if 0 < advance <= max(2.0, wall * 3.0):
                self.played_seconds += min(advance, wall * max(float(speed), 1.0))
        self.last_clock, self.last_position = now, position
        became_qualified = not self.qualified and self.played_seconds >= QUALIFY_SECONDS
        if became_qualified:
            self.qualified = True
        if self.qualified and (became_qualified or self.played_seconds - self.last_saved_played >= CHECKPOINT_SECONDS):
            self.last_saved_played = self.played_seconds
            return self._event(position, duration, False)
        return None

    def stop(self, position, duration, ended=False):
        if self.closed:
            return None
        self.closed = True
        if not _finite(position) or not _finite(duration) or duration <= 0:
            return None
        position = max(0.0, min(float(position), float(duration)))
        completed = bool(ended or position / float(duration) >= COMPLETE_RATIO)
        if not self.qualified and not completed:
            return None
        return self._event(position, duration, completed)

    def _event(self, position, duration, completed):
        return {"item": dict(self.item), "position": float(position),
                "duration": float(duration), "completed": bool(completed)}


def _integer(value):
    try:
        return int(value)
    except (TypeError, ValueError):
        return None


def _finite(value):
    try:
        return math.isfinite(float(value))
    except (TypeError, ValueError):
        return False


def _slug(value):
    return "-".join(str(value or "").casefold().split())
