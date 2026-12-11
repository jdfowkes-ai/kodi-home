"""SQLite persistence for Kodi Home playback and personal lists."""

import json
import math
import re
import sqlite3
import time
from contextlib import contextmanager
from datetime import date, datetime
from pathlib import Path

import xbmcaddon
import xbmcvfs


def _release_date_value(value):
    """Return a comparable date for Kodi/TMDb date strings, or None.

    Kodi add-ons do not always return ``premiered`` in the same format.  In
    addition to ISO dates, existing Watchlist rows can contain timestamps or
    UK-formatted display dates.  Unknown values are deliberately treated as
    missing so they cannot make an old title look unreleased.
    """
    if isinstance(value, datetime):
        return value.date()
    if isinstance(value, date):
        return value
    text = str(value or "").strip()
    if not text:
        return None

    iso_prefix = re.match(r"^(\d{4})-(\d{1,2})-(\d{1,2})(?:$|[T ])", text)
    if iso_prefix:
        try:
            return date(*(int(part) for part in iso_prefix.groups()))
        except ValueError:
            return None

    # Legacy numeric dates may originate from either UK or US display settings.
    numeric = re.fullmatch(r"(\d{1,2})([/.-])(\d{1,2})\2(\d{4})", text)
    if numeric:
        first, _, second, year = numeric.groups()
        first, second, year = int(first), int(second), int(year)
        if first <= 12 and second <= 12 and first != second:
            return None
        try:
            return date(year, first, second) if second > 12 else date(year, second, first)
        except ValueError:
            return None

    for pattern in ("%d %b %Y", "%d %B %Y", "%b %d, %Y", "%B %d, %Y"):
        try:
            return datetime.strptime(text, pattern).date()
        except ValueError:
            pass

    # A year alone is not a confirmed premiere date.
    return None


def _watchlist_match(a, b):
    if a["media_type"] != b["media_type"]:
        return False
    if a["item_key"] == b["item_key"]:
        return True
    def ids(row):
        meta = row.get("metadata") or {}
        nested = meta.get("uniqueid") or {}
        if not isinstance(nested, dict):
            nested = {}
        return {k: str(nested.get(k) or meta.get(k) or "").strip()
                for k in ("imdb", "tmdb", "tvdb")}
    x, y = ids(a), ids(b)
    common = [k for k in x if x[k] and y[k] and x[k] != "0" and y[k] != "0"]
    if common:
        return all(x[k] == y[k] for k in common)
    norm = lambda v: " ".join(str(v or "").casefold().split())
    return bool(a.get("year") and b.get("year") and
                str(a["year"]) == str(b["year"]) and
                norm(a.get("title")) == norm(b.get("title")))

def _watchlist_row(row):
    item = dict(row)
    item["metadata"] = json.loads(item.pop("metadata_json"))
    return item


class LocalStore:
    """Own the add-on's local playback database."""

    def __init__(self, addon=None):
        self.addon = addon or xbmcaddon.Addon()
        profile = Path(xbmcvfs.translatePath(self.addon.getAddonInfo("profile")))
        profile.mkdir(parents=True, exist_ok=True)
        self.path = profile / "kodi-home.sqlite3"
        self._initialize()

    def _connect(self):
        connection = sqlite3.connect(str(self.path), timeout=10)
        connection.row_factory = sqlite3.Row
        connection.execute("PRAGMA foreign_keys = ON")
        return connection

    @contextmanager
    def _connection(self):
        connection = self._connect()
        try:
            yield connection
            connection.commit()
        except Exception:
            connection.rollback()
            raise
        finally:
            connection.close()

    def migrate_launcher_shortcut(self, group_id, old_key, new_key):
        """Move a legacy shortcut atomically, retaining its label and recency."""
        with self._connection() as connection:
            old = connection.execute(
                "SELECT label, opened_at FROM launcher_state WHERE group_id=? AND shortcut=?",
                (group_id, old_key)).fetchone()
            if old is None:
                return
            connection.execute("""INSERT INTO launcher_state(group_id,shortcut,label,opened_at)
                VALUES(?,?,?,?) ON CONFLICT(group_id,shortcut) DO UPDATE SET
                opened_at=MAX(launcher_state.opened_at,excluded.opened_at)""",
                (group_id, new_key, old["label"], old["opened_at"]))
            connection.execute("DELETE FROM launcher_state WHERE group_id=? AND shortcut=?",
                               (group_id, old_key))

    def launcher_state(self, group_id, key=None, label=None, remove=False, opened=False):
        """Group-local hub shortcuts and last-opened ordering."""
        with self._connection() as connection:
            connection.execute("""CREATE TABLE IF NOT EXISTS launcher_state (
                group_id INTEGER NOT NULL, shortcut TEXT NOT NULL,
                label TEXT NOT NULL DEFAULT '', opened_at INTEGER NOT NULL DEFAULT 0,
                PRIMARY KEY(group_id, shortcut))""")
            if key is not None:
                if remove:
                    connection.execute("DELETE FROM launcher_state WHERE group_id=? AND shortcut=?", (group_id, key))
                elif opened:
                    connection.execute("""INSERT INTO launcher_state(group_id,shortcut,opened_at)
                        VALUES(?,?,?) ON CONFLICT(group_id,shortcut) DO UPDATE SET opened_at=excluded.opened_at""",
                        (group_id,key,time.time_ns()))
                elif label is not None:
                    connection.execute("""INSERT INTO launcher_state(group_id,shortcut,label)
                        VALUES(?,?,?) ON CONFLICT(group_id,shortcut) DO UPDATE SET label=excluded.label""",
                        (group_id,key,label))
            return {row["shortcut"]: dict(row) for row in connection.execute(
                "SELECT * FROM launcher_state WHERE group_id=?", (group_id,))}

    def _initialize(self):
        with self._connection() as connection:
            schema_version = connection.execute("PRAGMA user_version").fetchone()[0]
            if 0 < schema_version < 13:
                backup_path = self.path.with_name("kodi-home.pre-v13.sqlite3")
                if not backup_path.exists():
                    backup = sqlite3.connect(str(backup_path))
                    try:
                        connection.backup(backup)
                    finally:
                        backup.close()
            connection.executescript(
                """
                CREATE TABLE IF NOT EXISTS playback_progress (
                    item_key TEXT PRIMARY KEY,
                    media_type TEXT NOT NULL CHECK(media_type IN ('movie', 'episode')),
                    kodi_db_id INTEGER,
                    title TEXT NOT NULL,
                    show_title TEXT NOT NULL DEFAULT '',
                    year INTEGER,
                    season INTEGER,
                    episode INTEGER,
                    file_path TEXT NOT NULL,
                    position_seconds REAL NOT NULL DEFAULT 0,
                    duration_seconds REAL NOT NULL DEFAULT 0,
                    art_json TEXT NOT NULL DEFAULT '{}',
                    metadata_json TEXT NOT NULL DEFAULT '{}',
                    state TEXT NOT NULL DEFAULT 'in_progress'
                        CHECK(state IN ('in_progress', 'completed')),
                    updated_at INTEGER NOT NULL
                );

                CREATE INDEX IF NOT EXISTS idx_playback_progress_state_updated
                    ON playback_progress(state, updated_at DESC);

                CREATE TABLE IF NOT EXISTS watched_history (
                    playback_id TEXT PRIMARY KEY,
                    item_key TEXT NOT NULL,
                    media_type TEXT NOT NULL CHECK(media_type IN ('movie', 'episode')),
                    title TEXT NOT NULL,
                    show_title TEXT NOT NULL DEFAULT '',
                    year INTEGER,
                    season INTEGER,
                    episode INTEGER,
                    file_path TEXT NOT NULL,
                    duration_seconds REAL NOT NULL DEFAULT 0,
                    art_json TEXT NOT NULL DEFAULT '{}',
                    watched_at INTEGER NOT NULL
                );

                CREATE INDEX IF NOT EXISTS idx_watched_history_watched_at
                    ON watched_history(watched_at DESC);

                CREATE TABLE IF NOT EXISTS watchlist_items (
                    item_key TEXT PRIMARY KEY,
                    media_type TEXT NOT NULL CHECK(media_type IN ('movie', 'tvshow')),
                    kodi_db_id INTEGER,
                    title TEXT NOT NULL,
                    year INTEGER,
                    release_date TEXT,
                    metadata_json TEXT NOT NULL DEFAULT '{}',
                    added_at INTEGER NOT NULL
                );

                CREATE INDEX IF NOT EXISTS idx_watchlist_items_release
                    ON watchlist_items(release_date, added_at DESC);

                CREATE TABLE IF NOT EXISTS app_groups (
                    group_id INTEGER PRIMARY KEY AUTOINCREMENT,
                    name TEXT NOT NULL COLLATE NOCASE UNIQUE,
                    sort_order INTEGER NOT NULL DEFAULT 0,
                    created_at INTEGER NOT NULL
                );

                CREATE TABLE IF NOT EXISTS apps (
                    package_name TEXT PRIMARY KEY,
                    title TEXT NOT NULL,
                    icon_path TEXT NOT NULL DEFAULT '',
                    clearlogo_path TEXT NOT NULL DEFAULT '',
                    fanart_path TEXT NOT NULL DEFAULT '',
                    fanart_folder_path TEXT NOT NULL DEFAULT '',
                    feed_path TEXT NOT NULL DEFAULT '',
                    studio_filter_json TEXT NOT NULL DEFAULT '[]',
                    created_at INTEGER NOT NULL
                );

                CREATE TABLE IF NOT EXISTS app_group_members (
                    group_id INTEGER NOT NULL,
                    package_name TEXT NOT NULL,
                    sort_order INTEGER NOT NULL DEFAULT 0,
                    PRIMARY KEY (group_id, package_name),
                    FOREIGN KEY (group_id) REFERENCES app_groups(group_id) ON DELETE CASCADE,
                    FOREIGN KEY (package_name) REFERENCES apps(package_name) ON DELETE CASCADE
                );

                CREATE INDEX IF NOT EXISTS idx_app_group_members_order
                    ON app_group_members(group_id, sort_order);

                CREATE TABLE IF NOT EXISTS app_group_display_filters (
                    group_id INTEGER PRIMARY KEY,
                    visible_packages_json TEXT NOT NULL DEFAULT '[]',
                    FOREIGN KEY (group_id) REFERENCES app_groups(group_id) ON DELETE CASCADE
                );
                """
            )
            connection.execute(
                """
                CREATE TABLE IF NOT EXISTS up_next_items (
                    tvshow_db_id INTEGER PRIMARY KEY,
                    source_item_key TEXT NOT NULL,
                    episode_db_id INTEGER NOT NULL,
                    show_title TEXT NOT NULL DEFAULT '',
                    title TEXT NOT NULL,
                    season INTEGER,
                    episode INTEGER,
                    file_path TEXT NOT NULL,
                    art_json TEXT NOT NULL DEFAULT '{}',
                    updated_at INTEGER NOT NULL
                )
                """
            )
            connection.execute(
                """
                CREATE TABLE IF NOT EXISTS hidden_continue_watching (
                    item_key TEXT PRIMARY KEY,
                    hidden_at INTEGER NOT NULL
                )
                """
            )
            connection.execute(
                """
                CREATE TABLE IF NOT EXISTS next_episode_items (
                    item_key TEXT PRIMARY KEY,
                    source_item_key TEXT NOT NULL,
                    kodi_db_id INTEGER,
                    title TEXT NOT NULL,
                    show_title TEXT NOT NULL DEFAULT '',
                    year INTEGER,
                    season INTEGER NOT NULL,
                    episode INTEGER NOT NULL,
                    file_path TEXT NOT NULL DEFAULT '',
                    art_json TEXT NOT NULL DEFAULT '{}',
                    metadata_json TEXT NOT NULL DEFAULT '{}',
                    unavailable INTEGER NOT NULL DEFAULT 0,
                    updated_at INTEGER NOT NULL
                )
                """
            )
            connection.execute(
                """
                CREATE TABLE IF NOT EXISTS series_episode_counts (
                    title_key TEXT PRIMARY KEY,
                    show_title TEXT NOT NULL,
                    unwatched_count INTEGER NOT NULL CHECK(unwatched_count >= 0),
                    updated_at INTEGER NOT NULL
                )
                """
            )
            app_columns = {
                row["name"] for row in connection.execute("PRAGMA table_info(apps)")
            }
            if "fanart_folder_path" not in app_columns:
                connection.execute(
                    "ALTER TABLE apps ADD COLUMN fanart_folder_path TEXT NOT NULL DEFAULT ''"
                )
            if "feed_path" not in app_columns:
                connection.execute(
                    "ALTER TABLE apps ADD COLUMN feed_path TEXT NOT NULL DEFAULT ''"
                )
            if "studio_filter_json" not in app_columns:
                connection.execute(
                    "ALTER TABLE apps ADD COLUMN studio_filter_json TEXT NOT NULL DEFAULT '[]'"
                )
            for table in ("playback_progress", "watched_history", "up_next_items"):
                columns = {
                    row["name"]
                    for row in connection.execute("PRAGMA table_info(%s)" % table)
                }
                if "art_json" not in columns:
                    connection.execute(
                        "ALTER TABLE %s ADD COLUMN art_json TEXT NOT NULL DEFAULT '{}'" % table
                    )
            progress_columns = {
                row["name"]
                for row in connection.execute("PRAGMA table_info(playback_progress)")
            }
            if "metadata_json" not in progress_columns:
                connection.execute(
                    "ALTER TABLE playback_progress ADD COLUMN metadata_json TEXT NOT NULL DEFAULT '{}'"
                )
            if schema_version < 6 and connection.execute("SELECT COUNT(*) FROM app_groups").fetchone()[0] == 0:
                for sort_order, name in enumerate(("Favourites", "Kids", "Home Apps", "Gaming", "Music")):
                    connection.execute(
                        "INSERT OR IGNORE INTO app_groups (name, sort_order, created_at) VALUES (?, ?, ?)",
                        (name, sort_order, int(time.time())),
                    )
            if schema_version < 13:
                # v12 briefly cached providers' whole-catalogue unwatched
                # totals. They are not Kodi Home watch-history counts.
                connection.execute("DELETE FROM series_episode_counts")
            if schema_version == 13:
                # Counts based on the highest episode omit earlier unwatched episodes.
                connection.execute("DELETE FROM series_episode_counts")
            if schema_version < 17:
                # v14 changed the meaning to watch-position-forward but could
                # retain a six-hour value calculated by the older algorithm.
                connection.execute("DELETE FROM series_episode_counts")
            if schema_version < 18:
                # v17 counted from the earliest observed episode and included
                # historical gaps behind the current watch position.
                connection.execute("DELETE FROM series_episode_counts")
            if schema_version < 19:
                # Rebuild missing legacy counts now that parent series IDs can
                # be resolved safely from a title-validated provider search.
                connection.execute("DELETE FROM series_episode_counts")
                connection.execute("PRAGMA user_version = 19")

    def add_watchlist_item(self, item):
        """Add or refresh a locally managed movie or show watchlist entry.

        Required keys: item_key, media_type ('movie' or 'tvshow'), title.
        Optional keys: kodi_db_id, year, release_date (ISO YYYY-MM-DD),
        metadata (JSON-serializable dict of metadata/source identifiers).
        """
        media_type = item["media_type"]
        if media_type not in ("movie", "tvshow"):
            raise ValueError("Watchlist media_type must be 'movie' or 'tvshow'")
        item = dict(item)
        with self._connection() as connection:
            connection.execute("BEGIN IMMEDIATE")
            matches = [_watchlist_row(row) for row in connection.execute(
                "SELECT * FROM watchlist_items WHERE media_type=? ORDER BY added_at, item_key", (media_type,))]
            matches = [row for row in matches if _watchlist_match(item, row)]
            if matches:
                original = matches[0]
                item["item_key"] = original["item_key"]
                item["metadata"] = dict(original.get("metadata") or {}, **(item.get("metadata") or {}))
            metadata_json = json.dumps(item.get("metadata") or {}, sort_keys=True)
            connection.execute(
                """
                INSERT INTO watchlist_items (
                    item_key, media_type, kodi_db_id, title, year,
                    release_date, metadata_json, added_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(item_key) DO UPDATE SET
                    media_type=excluded.media_type,
                    kodi_db_id=COALESCE(excluded.kodi_db_id, watchlist_items.kodi_db_id),
                    title=excluded.title,
                    year=COALESCE(excluded.year, watchlist_items.year),
                    release_date=COALESCE(excluded.release_date, watchlist_items.release_date),
                    metadata_json=CASE WHEN excluded.metadata_json = '{}' THEN watchlist_items.metadata_json ELSE excluded.metadata_json END
                """,
                (
                    item["item_key"],
                    media_type,
                    item.get("kodi_db_id"),
                    item["title"],
                    item.get("year"),
                    item.get("release_date"),
                    metadata_json,
                    int(time.time()),
                ),
            )

    def refresh_watchlist_metadata(self, item):
        """Refresh library metadata while preserving the original watchlist date."""
        metadata_json = json.dumps(item.get("metadata") or {}, sort_keys=True)
        with self._connection() as connection:
            connection.execute(
                """
                UPDATE watchlist_items
                SET title = ?,
                    year = COALESCE(?, year),
                    release_date = COALESCE(?, release_date),
                    metadata_json = ?
                WHERE item_key = ?
                """,
                (
                    item["title"],
                    item.get("year"),
                    item.get("release_date"),
                    metadata_json,
                    item["item_key"],
                ),
            )

    def remove_watchlist_item(self, item_key):
        """Remove one entry explicitly by its stable local key."""
        with self._connection() as connection:
            cursor = connection.execute(
                "DELETE FROM watchlist_items WHERE item_key = ?", (item_key,)
            )
            return cursor.rowcount > 0

    def list_watchlist(self, bucket="all", today=None):
        """Return watchlist rows filtered as all, released, or unreleased.

        Only confirmed dates enter Released or Unreleased; unknown dates remain in All.
        """
        if bucket not in ("all", "released", "unreleased"):
            raise ValueError("bucket must be 'all', 'released', or 'unreleased'")
        today_value = _release_date_value(today) if today is not None else date.today()
        if today_value is None:
            today_value = date.today()
        query = "SELECT * FROM watchlist_items ORDER BY added_at DESC"
        with self._connection() as connection:
            connection.execute("BEGIN IMMEDIATE")
            canonical = []
            for raw in connection.execute("SELECT * FROM watchlist_items ORDER BY added_at, item_key").fetchall():
                item = _watchlist_row(raw)
                match = next((row for row in canonical if _watchlist_match(row, item)), None)
                if match is None:
                    canonical.append(item)
                    continue
                metadata = dict(item.get("metadata") or {}, **(match.get("metadata") or {}))
                for field in ("kodi_db_id", "year", "release_date"):
                    match[field] = match.get(field) or item.get(field)
                match["metadata"] = metadata
                connection.execute("""UPDATE watchlist_items SET kodi_db_id=?, year=?,
                    release_date=?, metadata_json=? WHERE item_key=?""",
                    (match.get("kodi_db_id"), match.get("year"), match.get("release_date"),
                     json.dumps(metadata, sort_keys=True), match["item_key"]))
                connection.execute("DELETE FROM watchlist_items WHERE item_key=?", (item["item_key"],))
            rows = connection.execute(query).fetchall()
        result = []
        for row in rows:
            item = dict(row)
            release_value = _release_date_value(item.get("release_date"))
            is_unreleased = release_value is not None and release_value > today_value
            if bucket == "released" and (release_value is None or is_unreleased):
                continue
            if bucket == "unreleased" and not is_unreleased:
                continue
            item["metadata"] = json.loads(item.pop("metadata_json"))
            result.append(item)
        return result

    def list_app_groups(self):
        """Return app groups with member counts, ordered for hub display."""
        with self._connection() as connection:
            rows = connection.execute(
                """
                SELECT groups.group_id, groups.name, groups.sort_order,
                       COUNT(members.package_name) AS app_count
                FROM app_groups AS groups
                LEFT JOIN app_group_members AS members
                  ON members.group_id = groups.group_id
                GROUP BY groups.group_id
                ORDER BY groups.sort_order, groups.name COLLATE NOCASE
                """
            ).fetchall()
        return [dict(row) for row in rows]

    def get_app_group(self, group_id):
        with self._connection() as connection:
            row = connection.execute(
                "SELECT group_id, name, sort_order FROM app_groups WHERE group_id = ?",
                (int(group_id),),
            ).fetchone()
        return dict(row) if row else None

    def get_app_group_by_name(self, name):
        with self._connection() as connection:
            row = connection.execute(
                "SELECT group_id, name, sort_order FROM app_groups WHERE name = ? COLLATE NOCASE",
                (str(name or "").strip(),),
            ).fetchone()
        return dict(row) if row else None

    def get_app_group_display_filter(self, group_id):
        """Return visible package names, or None when the group shows all apps."""
        with self._connection() as connection:
            row = connection.execute(
                "SELECT visible_packages_json FROM app_group_display_filters WHERE group_id = ?",
                (int(group_id),),
            ).fetchone()
        if not row:
            return None
        try:
            values = json.loads(row["visible_packages_json"] or "[]")
        except (TypeError, ValueError):
            return None
        return [str(value) for value in values if str(value)]

    def set_app_group_display_filter(self, group_id, package_names):
        """Save the packages shown by a group widget."""
        values = list(dict.fromkeys(str(value).strip() for value in package_names if str(value).strip()))
        with self._connection() as connection:
            connection.execute(
                "INSERT INTO app_group_display_filters (group_id, visible_packages_json) VALUES (?, ?) "
                "ON CONFLICT(group_id) DO UPDATE SET visible_packages_json = excluded.visible_packages_json",
                (int(group_id), json.dumps(values, ensure_ascii=False)),
            )

    def clear_app_group_display_filter(self, group_id):
        """Remove the group filter so all member apps are shown again."""
        with self._connection() as connection:
            connection.execute(
                "DELETE FROM app_group_display_filters WHERE group_id = ?",
                (int(group_id),),
            )

    def add_app_group(self, name):
        """Create a user-named app group and return its ID."""
        name = str(name or "").strip()
        if not name:
            raise ValueError("Group name is required")
        with self._connection() as connection:
            sort_order = connection.execute(
                "SELECT COALESCE(MAX(sort_order), -1) + 1 FROM app_groups"
            ).fetchone()[0]
            cursor = connection.execute(
                "INSERT INTO app_groups (name, sort_order, created_at) VALUES (?, ?, ?)",
                (name, sort_order, int(time.time())),
            )
            return cursor.lastrowid

    def rename_app_group(self, group_id, name):
        name = str(name or "").strip()
        if not name:
            raise ValueError("Group name is required")
        with self._connection() as connection:
            cursor = connection.execute(
                "UPDATE app_groups SET name = ? WHERE group_id = ?",
                (name, int(group_id)),
            )
            return cursor.rowcount > 0

    def remove_app_group(self, group_id):
        with self._connection() as connection:
            cursor = connection.execute(
                "DELETE FROM app_groups WHERE group_id = ?",
                (int(group_id),),
            )
            return cursor.rowcount > 0

    def list_apps(self, group_id=None):
        """Return app entries with artwork and optional group membership."""
        with self._connection() as connection:
            if group_id is None:
                rows = connection.execute(
                    """
                    SELECT package_name, title, icon_path, clearlogo_path, fanart_path,
                           fanart_folder_path, feed_path, studio_filter_json
                    FROM apps ORDER BY title COLLATE NOCASE
                    """
                ).fetchall()
            else:
                rows = connection.execute(
                    """
                    SELECT members.package_name,
                           COALESCE(NULLIF(apps.title, ''), members.package_name) AS title,
                           COALESCE(NULLIF(apps.icon_path, ''),
                                    'androidapp://sources/apps/' || members.package_name || '.png') AS icon_path,
                           COALESCE(apps.clearlogo_path, '') AS clearlogo_path,
                           COALESCE(apps.fanart_path, '') AS fanart_path,
                           COALESCE(apps.fanart_folder_path, '') AS fanart_folder_path,
                           COALESCE(apps.feed_path, '') AS feed_path,
                           COALESCE(apps.studio_filter_json, '[]') AS studio_filter_json,
                           members.sort_order
                    FROM app_group_members AS members
                    LEFT JOIN apps
                      ON apps.package_name = members.package_name
                    WHERE members.group_id = ?
                    ORDER BY members.sort_order,
                             COALESCE(NULLIF(apps.title, ''), members.package_name) COLLATE NOCASE
                    """,
                    (int(group_id),),
                ).fetchall()
        result = []
        for row in rows:
            app = dict(row)
            try:
                app["studio_filter"] = json.loads(app.pop("studio_filter_json", "[]") or "[]")
            except (TypeError, ValueError):
                app["studio_filter"] = []
            result.append(app)
        return result

    def add_app(self, package_name, title, icon_path="", group_id=None):
        """Save an installed Android app and optionally add it to one group."""
        package_name = str(package_name or "").strip()
        title = str(title or "").strip() or package_name
        if not package_name:
            raise ValueError("Android package name is required")
        icon_path = str(icon_path or "").strip()
        with self._connection() as connection:
            connection.execute(
                """
                INSERT INTO apps (package_name, title, icon_path, created_at)
                VALUES (?, ?, ?, ?)
                ON CONFLICT(package_name) DO UPDATE SET
                    title = excluded.title,
                    icon_path = CASE WHEN excluded.icon_path = ''
                                     THEN apps.icon_path
                                     ELSE excluded.icon_path END
                """,
                (package_name, title, icon_path, int(time.time())),
            )
            if group_id is not None:
                group_id = int(group_id)
                sort_order = connection.execute(
                    "SELECT COALESCE(MAX(sort_order), -1) + 1 FROM app_group_members WHERE group_id = ?",
                    (group_id,),
                ).fetchone()[0]
                connection.execute(
                    """
                    INSERT OR IGNORE INTO app_group_members
                        (group_id, package_name, sort_order)
                    VALUES (?, ?, ?)
                    """,
                    (group_id, package_name, sort_order),
                )
        return True

    def update_app_feed(self, package_name, feed_path):
        """Save or clear one app's Kodi plugin content-feed path."""
        with self._connection() as connection:
            cursor = connection.execute(
                "UPDATE apps SET feed_path = ? WHERE package_name = ?",
                (str(feed_path or "").strip(), str(package_name)),
            )
            return cursor.rowcount > 0

    def update_app_studio_filter(self, package_name, studios):
        """Save exact Kodi-library studio values for one app's spotlight."""
        values = []
        for studio in studios or []:
            value = str(studio or "").strip()
            if value and value not in values:
                values.append(value)
        with self._connection() as connection:
            cursor = connection.execute(
                "UPDATE apps SET studio_filter_json = ? WHERE package_name = ?",
                (json.dumps(values, ensure_ascii=False), str(package_name)),
            )
            return cursor.rowcount > 0

    def remove_app(self, package_name, group_id=None):
        """Remove an app from one group, or remove it from every group."""
        with self._connection() as connection:
            if group_id is not None:
                cursor = connection.execute(
                    "DELETE FROM app_group_members WHERE group_id = ? AND package_name = ?",
                    (int(group_id), str(package_name)),
                )
            else:
                cursor = connection.execute(
                    "DELETE FROM apps WHERE package_name = ?",
                    (str(package_name),),
                )
            return cursor.rowcount > 0

    def update_app_artwork(self, package_name, field, path):
        """Set a user-selected app logo or fanart path."""
        columns = {
            "icon": "icon_path",
            "clearlogo": "clearlogo_path",
            "fanart": "fanart_path",
            "fanart_folder": "fanart_folder_path",
        }
        column = columns.get(field)
        if not column:
            raise ValueError("Unsupported app artwork field")
        with self._connection() as connection:
            cursor = connection.execute(
                "UPDATE apps SET %s = ? WHERE package_name = ?" % column,
                (str(path or ""), str(package_name)),
            )
            return cursor.rowcount > 0

    def save_playback(self, item, position, duration, completed=False):
        """Persist a qualified playback checkpoint without touching other lists."""
        position, duration = float(position), float(duration)
        if not math.isfinite(position) or not math.isfinite(duration) or duration <= 0 or position < 0:
            raise ValueError("Invalid playback checkpoint")
        if item["media_type"] not in ("movie", "episode") or not item["item_key"]:
            raise ValueError("Invalid playback identity")
        with self._connection() as connection:
            connection.execute("""
                INSERT INTO playback_progress
                (item_key, media_type, kodi_db_id, title, show_title, year, season,
                 episode, file_path, position_seconds, duration_seconds, art_json,
                 metadata_json, state, updated_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(item_key) DO UPDATE SET
                position_seconds=excluded.position_seconds,
                duration_seconds=excluded.duration_seconds,
                state=excluded.state, updated_at=excluded.updated_at,
                file_path=excluded.file_path,
                art_json=CASE WHEN excluded.art_json='{}' THEN playback_progress.art_json ELSE excluded.art_json END,
                metadata_json=CASE WHEN excluded.metadata_json='{}' THEN playback_progress.metadata_json ELSE excluded.metadata_json END
                """, (item["item_key"], item["media_type"], item.get("kodi_db_id"),
                      item["title"], item.get("show_title", ""), item.get("year"),
                      item.get("season"), item.get("episode"), item.get("file_path", ""),
                      min(position, duration), duration, json.dumps(item.get("art") or {}),
                      json.dumps(item.get("metadata") or {}),
                      "completed" if completed else "in_progress", time.time_ns()))
            connection.execute("DELETE FROM hidden_continue_watching WHERE item_key=?",
                               (item["item_key"],))
            if completed:
                watched_at = time.time_ns()
                # A provider can expose the same title under more than one
                # stable key. Complete every matching alias atomically so an
                # older in-progress copy cannot survive in Continue Watching.
                if item["media_type"] == "episode":
                    connection.execute("""
                        UPDATE playback_progress
                        SET state='completed', updated_at=?
                        WHERE media_type='episode'
                          AND lower(trim(show_title))=lower(trim(?))
                          AND season=? AND episode=?
                    """, (watched_at, item.get("show_title", ""),
                          item.get("season"), item.get("episode")))
                    connection.execute("""
                        DELETE FROM next_episode_items
                        WHERE item_key=? OR
                              (lower(trim(show_title))=lower(trim(?))
                               AND season=? AND episode=?)
                    """, (item["item_key"], item.get("show_title", ""),
                          item.get("season"), item.get("episode")))
                else:
                    connection.execute("""
                        UPDATE playback_progress
                        SET state='completed', updated_at=?
                        WHERE media_type='movie'
                          AND lower(trim(title))=lower(trim(?))
                          AND (year=? OR COALESCE(year,0)=0 OR COALESCE(?,0)=0)
                    """, (watched_at, item.get("title", ""), item.get("year"),
                          item.get("year")))
                connection.execute("""
                    INSERT INTO watched_history
                    (playback_id, item_key, media_type, title, show_title, year,
                     season, episode, file_path, duration_seconds, art_json, watched_at)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """, ("%s:%s" % (item["item_key"], watched_at), item["item_key"],
                      item["media_type"], item["title"], item.get("show_title", ""),
                      item.get("year"), item.get("season"), item.get("episode"),
                      item.get("file_path", ""), duration,
                      json.dumps(item.get("art") or {}), watched_at))
                connection.execute("DELETE FROM next_episode_items WHERE item_key=?",
                                   (item["item_key"],))

    def list_widget_playback(self):
        with self._connection() as connection:
            return [dict(row) for row in connection.execute(
                "SELECT * FROM playback_progress ORDER BY updated_at DESC, item_key")]

    def find_watchlist_item(self, item):
        return next((row for row in self.list_watchlist() if _watchlist_match(row, item)), None)

    def list_local_progress(self):
        """Return independently tracked, visible unfinished titles."""
        with self._connection() as connection:
            return [dict(row) for row in connection.execute("""
                SELECT p.* FROM playback_progress p
                WHERE p.state='in_progress'
                AND NOT EXISTS (
                    SELECT 1 FROM playback_progress newer
                    WHERE newer.media_type=p.media_type
                    AND (newer.updated_at>p.updated_at OR
                         (newer.updated_at=p.updated_at AND newer.item_key<p.item_key))
                    AND (
                        (p.media_type='episode' AND trim(p.show_title)<>'' AND
                         lower(trim(newer.show_title))=lower(trim(p.show_title)) AND
                         newer.season=p.season AND newer.episode=p.episode)
                        OR
                        (p.media_type='movie' AND trim(p.title)<>'' AND
                         lower(trim(newer.title))=lower(trim(p.title)) AND
                         (newer.year=p.year OR COALESCE(newer.year,0)=0 OR
                          COALESCE(p.year,0)=0))
                    )
                )
                AND NOT EXISTS
                (SELECT 1 FROM hidden_continue_watching h WHERE h.item_key=p.item_key)
                ORDER BY p.updated_at DESC, p.item_key
                """)]

    def get_playback(self, item_key):
        with self._connection() as connection:
            row = connection.execute(
                "SELECT * FROM playback_progress WHERE item_key=?", (item_key,)
            ).fetchone()
        return dict(row) if row else None

    def refresh_playback_metadata(self, item):
        """Correct display/source metadata without changing saved progress or identity."""
        if not item.get("item_key"):
            return False
        art_json = json.dumps(item.get("art") or {})
        metadata_json = json.dumps(item.get("metadata") or {})
        with self._connection() as connection:
            cursor = connection.execute("""
                UPDATE playback_progress SET
                    kodi_db_id=COALESCE(?, kodi_db_id), title=?, show_title=?, year=?,
                    season=?, episode=?,
                    file_path=CASE WHEN ?='' THEN file_path ELSE ? END,
                    art_json=CASE WHEN ?='{}' THEN art_json ELSE ? END,
                    metadata_json=CASE WHEN ?='{}' THEN metadata_json ELSE ? END
                WHERE item_key=?
            """, (item.get("kodi_db_id"), item.get("title") or "",
                  item.get("show_title") or "", item.get("year"), item.get("season"),
                  item.get("episode"), item.get("file_path") or "", item.get("file_path") or "",
                  art_json, art_json, metadata_json, metadata_json, item["item_key"]))
            return cursor.rowcount > 0

    def hide_playback(self, item_key):
        with self._connection() as connection:
            connection.execute(
                "INSERT INTO hidden_continue_watching(item_key, hidden_at) VALUES(?, ?) "
                "ON CONFLICT(item_key) DO UPDATE SET hidden_at=excluded.hidden_at",
                (item_key, time.time_ns()),
            )

    def save_next_episode(self, item, source_item_key, unavailable=False, touch=True):
        if item.get("media_type") != "episode" or not item.get("item_key"):
            raise ValueError("Invalid next episode")
        with self._connection() as connection:
            # Keep one current queued replacement per series. Successive
            # completions previously left multiple unstarted posters, all with
            # no progress bar, beside the newest episode.
            connection.execute("""
                DELETE FROM next_episode_items
                WHERE lower(trim(show_title))=lower(trim(?)) AND item_key<>?
            """, (item.get("show_title") or "", item["item_key"]))
            connection.execute("""
                INSERT INTO next_episode_items
                (item_key, source_item_key, kodi_db_id, title, show_title, year,
                 season, episode, file_path, art_json, metadata_json, unavailable, updated_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(item_key) DO UPDATE SET
                    kodi_db_id=COALESCE(excluded.kodi_db_id, next_episode_items.kodi_db_id),
                    title=excluded.title, show_title=excluded.show_title,
                    file_path=CASE WHEN excluded.file_path='' THEN next_episode_items.file_path ELSE excluded.file_path END,
                    art_json=CASE WHEN excluded.art_json='{}' THEN next_episode_items.art_json ELSE excluded.art_json END,
                    metadata_json=CASE WHEN excluded.metadata_json='{}' THEN next_episode_items.metadata_json ELSE excluded.metadata_json END,
                    unavailable=excluded.unavailable,
                    updated_at=CASE WHEN ? THEN excluded.updated_at ELSE next_episode_items.updated_at END
            """, (item["item_key"], source_item_key, item.get("kodi_db_id"),
                  item.get("title") or "Next episode", item.get("show_title") or "",
                  item.get("year"), item.get("season"), item.get("episode"),
                  item.get("file_path") or "", json.dumps(item.get("art") or {}),
                  json.dumps(item.get("metadata") or {}), 1 if unavailable else 0,
                  time.time_ns(), 1 if touch else 0))

    def save_series_episode_count(self, show_title, count):
        title = " ".join(str(show_title or "").split())
        try:
            count = int(count)
        except (TypeError, ValueError):
            return False
        if not title or count < 0:
            return False
        key = title.casefold()
        with self._connection() as connection:
            previous = connection.execute("SELECT unwatched_count FROM series_episode_counts WHERE title_key=?", (key,)).fetchone()
            connection.execute("""
                INSERT INTO series_episode_counts
                    (title_key, show_title, unwatched_count, updated_at)
                VALUES (?, ?, ?, ?)
                ON CONFLICT(title_key) DO UPDATE SET
                    show_title=excluded.show_title,
                    unwatched_count=excluded.unwatched_count,
                    updated_at=excluded.updated_at

            """, (key, title, count, time.time_ns()))
            return previous is None or int(previous[0]) != count

    def list_series_episode_counts(self):
        """Read a consistent snapshot of cached counts for directory rendering."""
        with self._connection() as connection:
            rows = connection.execute(
                "SELECT title_key, unwatched_count FROM series_episode_counts"
            ).fetchall()
        return {row[0]: int(row[1]) for row in rows}

    def get_series_episode_count(self, show_title, max_age_seconds=None):
        key = " ".join(str(show_title or "").split()).casefold()
        if not key:
            return None
        with self._connection() as connection:
            sql = "SELECT unwatched_count FROM series_episode_counts WHERE title_key=?"
            values = [key]
            if max_age_seconds is not None:
                sql += " AND updated_at>=?"
                values.append(time.time_ns() - int(float(max_age_seconds) * 1_000_000_000))
            row = connection.execute(sql, values).fetchone()
        return int(row[0]) if row else None

    def clear_series_episode_count(self, show_title):
        key = " ".join(str(show_title or "").split()).casefold()
        if not key:
            return
        with self._connection() as connection:
            connection.execute("DELETE FROM series_episode_counts WHERE title_key=?", (key,))

    def get_series_progress_anchor(self, show_title):
        """Highest locally tracked episode and whether it is still unfinished."""
        title = " ".join(str(show_title or "").split())
        if not title:
            return None
        with self._connection() as connection:
            row = connection.execute("""
                SELECT season, episode, state FROM playback_progress
                WHERE media_type='episode' AND season>0
                  AND lower(trim(show_title))=lower(trim(?))
                ORDER BY season DESC, episode DESC,
                         CASE state WHEN 'completed' THEN 1 ELSE 0 END DESC
                LIMIT 1
            """, (title,)).fetchone()
        return (int(row[0]), int(row[1]), row[2] == "in_progress") if row else None

    def list_completed_episode_coordinates(self, show_title):
        title = " ".join(str(show_title or "").split())
        with self._connection() as connection:
            rows = connection.execute("""
                SELECT season, episode FROM watched_history
                WHERE media_type='episode' AND season>0 AND episode>0
                  AND lower(trim(show_title))=lower(trim(?))
                UNION
                SELECT season, episode FROM playback_progress
                WHERE media_type='episode' AND season>0 AND episode>0
                  AND state='completed' AND lower(trim(show_title))=lower(trim(?))
            """, (title, title)).fetchall()
        return {(int(row[0]), int(row[1])) for row in rows}

    def get_series_watch_position(self, show_title):
        """Highest regular episode completed in Kodi Home's own history."""
        title = " ".join(str(show_title or "").split())
        if not title:
            return None
        with self._connection() as connection:
            row = connection.execute("""
                SELECT season, episode FROM watched_history
                WHERE media_type='episode' AND season>0
                  AND lower(trim(show_title))=lower(trim(?))
                ORDER BY season DESC, episode DESC LIMIT 1
            """, (title,)).fetchone()
        return (int(row[0]), int(row[1])) if row else None

    def get_series_history_start(self, show_title):
        """Earliest regular episode Kodi Home has actually observed."""
        title = " ".join(str(show_title or "").split())
        if not title:
            return None
        with self._connection() as connection:
            row = connection.execute("""
                SELECT season, episode FROM (
                    SELECT season, episode FROM watched_history
                    WHERE media_type='episode' AND season>0 AND episode>0
                      AND lower(trim(show_title))=lower(trim(?))
                    UNION ALL
                    SELECT season, episode FROM playback_progress
                    WHERE media_type='episode' AND season>0 AND episode>0
                      AND lower(trim(show_title))=lower(trim(?))
                )
                ORDER BY season ASC, episode ASC LIMIT 1
            """, (title, title)).fetchone()
        return (int(row[0]), int(row[1])) if row else None

    def list_next_episodes(self):
        with self._connection() as connection:
            rows = connection.execute("""
                SELECT n.*, 'episode' AS media_type, p.metadata_json AS source_metadata_json,
                       p.art_json AS source_art_json
                FROM next_episode_items n
                LEFT JOIN playback_progress p ON p.item_key=n.source_item_key
                WHERE NOT EXISTS (SELECT 1 FROM playback_progress p
                                  WHERE p.item_key=n.item_key
                                  OR (p.media_type='episode'
                                      AND trim(n.show_title)<>''
                                      AND lower(trim(p.show_title))=lower(trim(n.show_title))
                                      AND p.season=n.season AND p.episode=n.episode))
                AND NOT EXISTS (SELECT 1 FROM hidden_continue_watching h
                                WHERE h.item_key=n.item_key)
                ORDER BY n.updated_at DESC, n.item_key
            """).fetchall()
        # Hide existing legacy duplicates immediately. The next save for that
        # series permanently removes them through save_next_episode above.
        result, seen_shows = [], set()
        for row in rows:
            item = dict(row)
            show = " ".join(str(item.get("show_title") or "").casefold().split())
            if show and show in seen_shows:
                continue
            if show:
                seen_shows.add(show)
            result.append(item)
        return result

    def list_series_progress(self):
        with self._connection() as connection:
            rows = connection.execute("""
                SELECT * FROM playback_progress
                WHERE media_type='episode'
                ORDER BY updated_at DESC, season DESC, episode DESC
            """).fetchall()
        result, seen = [], set()
        for row in rows:
            item = dict(row)
            metadata = json.loads(item.get("metadata_json") or "{}")
            series_key = str(metadata.get("series_key") or item.get("show_title") or "").casefold()
            if not series_key or series_key in seen:
                continue
            seen.add(series_key)
            result.append(item)
        return result
