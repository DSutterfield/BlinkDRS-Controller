"""
SQLite catalog maintenance for the Blink DVR.

The physical MP4 is the durable archive object.
Blink metadata is trusted only when device name and created_at
exactly match the MP4 filename.
"""

import json
import re
import sqlite3
from contextlib import closing
from datetime import datetime, timezone
from pathlib import Path


DEVICE_RE = re.compile(
    r"/networks/([^/]+)/([^/]+)/([^/]+)/"
)

NAME_RE = re.compile(
    r"^(.*)-(20\d{2}-\d{2}-\d{2}t\d{2}-\d{2}-\d{2}-00-00)$"
)


def device_slug(name):
    return re.sub(
        r"[^a-z0-9]+",
        "-",
        str(name).lower(),
    ).strip("-")


def parse_archive_name(path):
    match = NAME_RE.match(path.stem)
    if not match:
        raise ValueError(
            f"Unrecognized archive filename: {path.name}"
        )

    prefix, stamp = match.groups()

    captured = datetime.strptime(
        stamp,
        "%Y-%m-%dt%H-%M-%S-00-00",
    ).replace(tzinfo=timezone.utc)

    return prefix, stamp, captured


def metadata_matches_mp4(mp4_path, metadata):
    created_at = metadata.get("created_at")
    device_name = metadata.get("device_name")

    if not created_at or not device_name:
        return False

    try:
        created = datetime.fromisoformat(created_at)
    except ValueError:
        return False

    expected_stem = (
        f"{device_slug(device_name)}-"
        f"{created.strftime('%Y-%m-%dt%H-%M-%S')}"
        "-00-00"
    )

    return mp4_path.stem.lower() == expected_stem


def trigger_type(metadata):
    detections = metadata.get("cv_detection") or []

    if "person" in detections:
        return "person"

    if "vehicle" in detections:
        return "vehicle"

    if detections:
        return str(detections[0])

    return "motion"


def identity_from_metadata(metadata):
    if metadata.get('cloud_api') == 4:
        from cloud_media import sidecar_identity
        return sidecar_identity(metadata)
    match = DEVICE_RE.search(metadata.get("thumbnail", ""))
    if not match:
        raise ValueError(
            "Cannot extract Blink device ID from thumbnail URL"
        )

    url_network_id, url_device_type, blink_device_id = (
        match.groups()
    )

    if url_network_id != str(metadata["network_id"]):
        raise ValueError(
            "Thumbnail network ID does not match sidecar"
        )

    if url_device_type != str(metadata["device_type"]):
        raise ValueError(
            "Thumbnail device type does not match sidecar"
        )

    return {
        "blink_system_id": str(metadata["network_id"]),
        "system_name": metadata["network_name"],
        "blink_device_id": str(blink_device_id),
        "device_name": metadata["device_name"],
        "device_type": metadata["device_type"],
    }


def relative_to_archive(path, archive_root):
    return str(path.relative_to(archive_root))


def upsert_system(conn, identity, seen_at):
    conn.execute(
        """
        INSERT INTO systems (
            blink_system_id,
            name,
            raw_name,
            active,
            first_seen_at,
            last_seen_at
        )
        VALUES (?, ?, ?, 1, ?, ?)
        ON CONFLICT(blink_system_id) DO UPDATE SET
            name = excluded.name,
            raw_name = excluded.raw_name,
            active = 1,
            first_seen_at = CASE
                WHEN systems.first_seen_at IS NULL
                  OR excluded.first_seen_at < systems.first_seen_at
                THEN excluded.first_seen_at
                ELSE systems.first_seen_at
            END,
            last_seen_at = CASE
                WHEN systems.last_seen_at IS NULL
                  OR excluded.last_seen_at > systems.last_seen_at
                THEN excluded.last_seen_at
                ELSE systems.last_seen_at
            END,
            updated_at = CURRENT_TIMESTAMP
        """,
        (
            identity["blink_system_id"],
            identity["system_name"],
            identity["system_name"],
            seen_at,
            seen_at,
        ),
    )

    return conn.execute(
        "SELECT id FROM systems WHERE blink_system_id = ?",
        (identity["blink_system_id"],),
    ).fetchone()[0]


def upsert_device(conn, identity, system_id, seen_at):
    conn.execute(
        """
        INSERT INTO devices (
            blink_device_id,
            system_id,
            entity_type,
            name,
            raw_name,
            device_type,
            raw_type,
            active,
            first_seen_at,
            last_seen_at
        )
        VALUES (?, ?, 'camera', ?, ?, ?, ?, 1, ?, ?)
        ON CONFLICT(blink_device_id, entity_type) DO UPDATE SET
            system_id = excluded.system_id,
            name = excluded.name,
            raw_name = excluded.raw_name,
            device_type = excluded.device_type,
            raw_type = excluded.raw_type,
            active = 1,
            first_seen_at = CASE
                WHEN devices.first_seen_at IS NULL
                  OR excluded.first_seen_at < devices.first_seen_at
                THEN excluded.first_seen_at
                ELSE devices.first_seen_at
            END,
            last_seen_at = CASE
                WHEN devices.last_seen_at IS NULL
                  OR excluded.last_seen_at > devices.last_seen_at
                THEN excluded.last_seen_at
                ELSE devices.last_seen_at
            END,
            updated_at = CURRENT_TIMESTAMP
        """,
        (
            identity["blink_device_id"],
            system_id,
            identity["device_name"],
            identity["device_name"],
            identity["device_type"],
            identity["device_type"],
            seen_at,
            seen_at,
        ),
    )

    return conn.execute(
        """
        SELECT id
        FROM devices
        WHERE blink_device_id = ?
          AND entity_type = 'camera'
        """,
        (identity["blink_device_id"],),
    ).fetchone()[0]


def sync_clip(
    db_path,
    archive_root,
    thumbs_dir,
    mp4_path,
    metadata=None,
    identity=None,
):
    """
    Insert or refresh one physical MP4 in the SQLite catalog.

    If metadata exactly matches the MP4 filename, it is trusted and the
    clip is stored as metadata_status='matched'.

    Otherwise the MP4 is preserved as metadata_status='local_only'.
    """

    if metadata and metadata.get("local_recording") == 1:
        from live_recording import catalog_recording
        return catalog_recording(db_path, archive_root, mp4_path, metadata)

    archive_root = Path(archive_root)
    thumbs_dir = Path(thumbs_dir)
    mp4_path = Path(mp4_path)

    prefix, _, filename_time = parse_archive_name(mp4_path)

    physical_sidecar = mp4_path.with_suffix(".json")
    sidecar_path = (
        relative_to_archive(physical_sidecar, archive_root)
        if physical_sidecar.exists()
        else None
    )

    thumb_path = thumbs_dir / f"{mp4_path.stem}.jpg"
    thumbnail_path = (
        relative_to_archive(thumb_path, archive_root)
        if thumb_path.exists()
        else None
    )

    trusted_metadata = (
        metadata is not None
        and metadata_matches_mp4(mp4_path, metadata)
    )

    if trusted_metadata:
        if metadata.get('cloud_api') == 4:
            from cloud_media import digest
            if metadata.get('video_sha256') != digest(mp4_path):
                raise ValueError('Cloud recording bytes do not match sidecar provenance')
        identity = identity_from_metadata(metadata)

        metadata_status = "matched"
        blink_media_id = str(metadata["id"])

        metadata_source_path = (
            relative_to_archive(physical_sidecar, archive_root)
            if physical_sidecar.exists()
            else None
        )

        captured_at = metadata["created_at"]
        blink_updated_at = metadata.get("updated_at")
        time_zone = metadata.get("time_zone")

        watched = metadata.get("watched")
        if watched is not None:
            watched = 1 if watched else 0

        source = metadata.get("source")
        media_type = metadata.get("type")
        trigger = trigger_type(metadata)

        detections = metadata.get("cv_detection")
        cv_detection_json = json.dumps(
            detections if detections is not None else []
        )

        duration_ms = metadata.get("duration_ms")
        thumbnail_cloud_url = metadata.get("thumbnail")

    else:
        if identity is None:
            raise ValueError(
                f"No trusted metadata or device identity for {mp4_path.name}"
            )

        metadata_status = "local_only"
        blink_media_id = None
        metadata_source_path = None

        captured_at = filename_time.isoformat()
        blink_updated_at = None
        time_zone = None
        watched = None
        source = None
        media_type = "video"
        trigger = None
        cv_detection_json = None
        duration_ms = None
        thumbnail_cloud_url = None

    conn = sqlite3.connect(db_path)

    try:
        conn.execute("PRAGMA foreign_keys = ON")

        with conn:
            system_id = upsert_system(
                conn,
                identity,
                captured_at,
            )

            device_id = upsert_device(
                conn,
                identity,
                system_id,
                captured_at,
            )

            conn.execute(
                """
                INSERT INTO clips (
                    blink_media_id,
                    metadata_status,
                    device_id,
                    system_id,
                    device_name_snapshot,
                    system_name_snapshot,
                    filename,
                    video_path,
                    sidecar_path,
                    metadata_source_path,
                    thumbnail_path,
                    thumbnail_cloud_url,
                    file_size_bytes,
                    captured_at,
                    blink_updated_at,
                    time_zone,
                    watched,
                    source,
                    media_type,
                    trigger_type,
                    cv_detection_json,
                    duration_ms,
                    local_present,
                    cloud_present
                )
                VALUES (
                    ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?,
                    ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 1, NULL
                )
                ON CONFLICT(video_path) DO UPDATE SET
                    blink_media_id = excluded.blink_media_id,
                    metadata_status = excluded.metadata_status,
                    device_id = excluded.device_id,
                    system_id = excluded.system_id,
                    device_name_snapshot = excluded.device_name_snapshot,
                    system_name_snapshot = excluded.system_name_snapshot,
                    filename = excluded.filename,
                    sidecar_path = excluded.sidecar_path,
                    metadata_source_path = excluded.metadata_source_path,
                    thumbnail_path = excluded.thumbnail_path,
                    thumbnail_cloud_url = excluded.thumbnail_cloud_url,
                    file_size_bytes = excluded.file_size_bytes,
                    captured_at = excluded.captured_at,
                    blink_updated_at = excluded.blink_updated_at,
                    time_zone = excluded.time_zone,
                    watched = excluded.watched,
                    source = excluded.source,
                    media_type = excluded.media_type,
                    trigger_type = excluded.trigger_type,
                    cv_detection_json = excluded.cv_detection_json,
                    duration_ms = excluded.duration_ms,
                    local_present = 1,
                    cloud_present = excluded.cloud_present,
                    catalog_updated_at = CURRENT_TIMESTAMP
                """,
                (
                    blink_media_id,
                    metadata_status,
                    device_id,
                    system_id,
                    identity["device_name"],
                    identity["system_name"],
                    mp4_path.name,
                    relative_to_archive(mp4_path, archive_root),
                    sidecar_path,
                    metadata_source_path,
                    thumbnail_path,
                    thumbnail_cloud_url,
                    mp4_path.stat().st_size,
                    captured_at,
                    blink_updated_at,
                    time_zone,
                    watched,
                    source,
                    media_type,
                    trigger,
                    cv_detection_json,
                    duration_ms,
                ),
            )

            from clip_numbers import ensure_numbers
            ensure_numbers(conn)

    finally:
        conn.close()


def list_clips(db_path, limit=100, offset=0, include_damaged=False, *, _conn=None, _since=None):
    """Return locally available recorded clips from the SQLite catalog."""

    conn = _conn if _conn is not None else sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row

    try:
        from identity_store import ensure_identities, clip_identities
        if _conn is None:
            from clip_numbers import ensure_numbers
            ensure_numbers(conn)
            ensure_clip_validation(conn)
            ensure_identities(conn)
            from clip_review_state import ensure as ensure_reviews
            ensure_reviews(conn)
            conn.commit()
        visibility = "1 = 1" if include_damaged else "NOT EXISTS (SELECT 1 FROM clip_validation v WHERE v.catalog_id = clips.id AND v.status = 'damaged')"
        total = conn.execute(
            f"""
            SELECT COUNT(*)
            FROM clips
            WHERE local_present = 1 AND {visibility}
            """
        ).fetchone()[0]

        unreviewed_total = conn.execute(
            f"""
            SELECT COUNT(*)
            FROM clips
            WHERE local_present = 1 AND {visibility}
              AND NOT EXISTS(SELECT 1 FROM clip_reviews r WHERE r.catalog_id=clips.id)
            """
        ).fetchone()[0]

        changes = "" if _since is None else " AND id IN (SELECT catalog_id FROM clip_sync_changes WHERE revision > ?)"
        parameters = (limit, offset) if _since is None else (_since, limit, offset)
        rows = conn.execute(
            f"""
            SELECT
                id,
                blink_media_id,
                (SELECT clip_number FROM clip_numbers n WHERE n.catalog_id=clips.id) AS clip_number,
                filename,
                device_name_snapshot,
                system_name_snapshot,
                captured_at,
                blink_updated_at,
                watched,
                source,
                media_type,
                trigger_type,
                cv_detection_json,
                duration_ms,
                time_zone,
                thumbnail_path,
                EXISTS(SELECT 1 FROM clip_reviews r WHERE r.catalog_id=clips.id) AS reviewed,
                COALESCE((SELECT state FROM identity_analysis_jobs a WHERE a.catalog_id=clips.id), 'not_analyzed') AS analysis_state,
                (SELECT updated_at FROM identity_analysis_jobs a WHERE a.catalog_id=clips.id AND a.state='running') AS analysis_started_at,
                COALESCE((SELECT status FROM clip_validation v WHERE v.catalog_id = clips.id), 'unchecked') AS validation_status
            FROM clips
            WHERE local_present = 1 AND {visibility}{changes}
            ORDER BY captured_at DESC
            LIMIT ? OFFSET ?
            """,
            parameters,
        ).fetchall()

        clips = []

        for row in rows:
            detections = []

            if row["cv_detection_json"]:
                try:
                    detections = json.loads(
                        row["cv_detection_json"]
                    )
                except json.JSONDecodeError:
                    detections = []

            clips.append(
                {
                    "catalog_id": row["id"],
                    "clip_number": row["clip_number"],
                    "identities": clip_identities(conn, row["id"]),
                    "analysis_state": row["analysis_state"],
                    "analysis_started_at": (row["analysis_started_at"].replace(" ", "T") + "Z") if row["analysis_started_at"] else None,
                    "validation_status": row["validation_status"],
                    "id": row["blink_media_id"],
                    "filename": row["filename"],
                    "device_name": row["device_name_snapshot"],
                    "system_name": row["system_name_snapshot"],
                    "created_at": row["captured_at"],
                    "updated_at": row["blink_updated_at"],
                    "watched": bool(row["watched"]),
                    "reviewed": bool(row["reviewed"]),
                    "review_pending": not bool(row["reviewed"]),
                    "source": row["source"],
                    "type": row["media_type"],
                    "trigger_type": row["trigger_type"],
                    "cv_detection": detections,
                    "duration_ms": row["duration_ms"],
                    "time_zone": row["time_zone"],
                    "thumbnail_available": (
                        row["thumbnail_path"] is not None
                    ),
                }
            )

        return {
            "total": total,
            "unreviewed_total": unreviewed_total,
            "queued_analysis_total": conn.execute("""SELECT COUNT(*) FROM identity_analysis_jobs j
                JOIN clips c ON c.id=j.catalog_id WHERE j.state='queued' AND c.local_present=1""").fetchone()[0],
            "offset": offset,
            "limit": limit,
            "count": len(clips),
            "clips": clips,
        }

    finally:
        if _conn is None:
            conn.close()


def get_clip_by_media_id(db_path, media_id):
    """Return one locally archived clip identified by its Blink media ID."""

    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row

    try:
        row = conn.execute(
            """
            SELECT
                id,
                blink_media_id,
                filename,
                sidecar_path,
                watched
            FROM clips
            WHERE blink_media_id = ?
              AND local_present = 1
            ORDER BY captured_at DESC
            LIMIT 1
            """,
            (str(media_id),),
        ).fetchone()

        return dict(row) if row is not None else None

    finally:
        conn.close()


def set_clip_watched(db_path, catalog_id, watched):
    """Update the local watched/reviewed state for one catalog clip."""

    conn = sqlite3.connect(db_path)

    try:
        with conn:
            cursor = conn.execute(
                """
                UPDATE clips
                SET watched = ?,
                    catalog_updated_at = CURRENT_TIMESTAMP
                WHERE id = ?
                """,
                (
                    1 if watched else 0,
                    catalog_id,
                ),
            )

        return cursor.rowcount == 1

    finally:
        conn.close()

def get_clip_by_catalog_id(db_path, catalog_id):
    """Return one locally archived clip identified by its catalog row ID."""

    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row

    try:
        row = conn.execute(
            """
            SELECT
                id,
                blink_media_id,
                source,
                filename,
                sidecar_path,
                thumbnail_path,
                watched
            FROM clips
            WHERE id = ?
              AND local_present = 1
            LIMIT 1
            """,
            (catalog_id,),
        ).fetchone()

        return dict(row) if row is not None else None

    finally:
        conn.close()

def delete_clip_by_catalog_id(db_path, catalog_id):
    """Delete one clip row from the local SQLite catalog."""

    conn = sqlite3.connect(db_path)

    try:
        conn.execute("PRAGMA foreign_keys = ON")
        with conn:
            cursor = conn.execute(
                """
                DELETE FROM clips
                WHERE id = ?
                """,
                (catalog_id,),
            )

        return cursor.rowcount == 1

    finally:
        conn.close()


def ensure_clip_validation(conn):
    """Add independent validation records without modifying archive metadata."""
    conn.execute("""CREATE TABLE IF NOT EXISTS clip_validation (
        catalog_id INTEGER PRIMARY KEY REFERENCES clips(id) ON DELETE CASCADE,
        status TEXT NOT NULL CHECK(status IN ('valid', 'damaged', 'unchecked')),
        reason TEXT NOT NULL,
        sha256 TEXT NOT NULL,
        checked_at TEXT NOT NULL
    )""")


def set_clip_validation(db_path, catalog_id, status, reason, sha256):
    """Save an explicit result; unchecked restores visibility for research."""
    if status not in ('valid', 'damaged', 'unchecked'):
        raise ValueError('Invalid clip validation status')
    with closing(sqlite3.connect(db_path)) as conn, conn:
        ensure_clip_validation(conn)
        if not conn.execute('SELECT 1 FROM clips WHERE id=?', (catalog_id,)).fetchone():
            raise ValueError('Unknown catalog ID')
        conn.execute("""INSERT INTO clip_validation VALUES (?, ?, ?, ?, ?)
            ON CONFLICT(catalog_id) DO UPDATE SET status=excluded.status,
            reason=excluded.reason, sha256=excluded.sha256,
            checked_at=excluded.checked_at""", (
                catalog_id, status, reason, sha256,
                datetime.now(timezone.utc).isoformat()))


def open_catalog_notifications(db_path):
    """Persist revisions atomically with catalog changes, including other processes."""
    conn = sqlite3.connect(db_path)
    ensure_clip_validation(conn)
    conn.executescript("""
        CREATE TABLE IF NOT EXISTS catalog_notifications (
            id INTEGER PRIMARY KEY CHECK(id=1), revision INTEGER NOT NULL);
        INSERT OR IGNORE INTO catalog_notifications VALUES(1, 0);
        CREATE TRIGGER IF NOT EXISTS clips_notify_insert AFTER INSERT ON clips
        BEGIN UPDATE catalog_notifications SET revision=revision+1 WHERE id=1; END;
        CREATE TRIGGER IF NOT EXISTS clips_notify_delete AFTER DELETE ON clips
        BEGIN UPDATE catalog_notifications SET revision=revision+1 WHERE id=1; END;
        CREATE TRIGGER IF NOT EXISTS clips_notify_update AFTER UPDATE ON clips
        WHEN OLD.watched IS NOT NEW.watched
          OR OLD.local_present IS NOT NEW.local_present
          OR OLD.filename IS NOT NEW.filename
          OR OLD.device_name_snapshot IS NOT NEW.device_name_snapshot
          OR OLD.system_name_snapshot IS NOT NEW.system_name_snapshot
          OR OLD.trigger_type IS NOT NEW.trigger_type
          OR OLD.thumbnail_path IS NOT NEW.thumbnail_path
          OR OLD.duration_ms IS NOT NEW.duration_ms
          OR OLD.captured_at IS NOT NEW.captured_at
        BEGIN UPDATE catalog_notifications SET revision=revision+1 WHERE id=1; END;
        CREATE TRIGGER IF NOT EXISTS validation_notify_insert AFTER INSERT ON clip_validation
        BEGIN UPDATE catalog_notifications SET revision=revision+1 WHERE id=1; END;
        CREATE TRIGGER IF NOT EXISTS validation_notify_update AFTER UPDATE ON clip_validation
        WHEN OLD.status IS NOT NEW.status
        BEGIN UPDATE catalog_notifications SET revision=revision+1 WHERE id=1; END;
        CREATE TRIGGER IF NOT EXISTS validation_notify_delete AFTER DELETE ON clip_validation
        BEGIN UPDATE catalog_notifications SET revision=revision+1 WHERE id=1; END;
    """)
    from identity_store import ensure_identities
    ensure_identities(conn)
    from clip_review_state import ensure as ensure_reviews
    ensure_reviews(conn)
    conn.commit()
    from clip_sync import ensure_clip_sync
    ensure_clip_sync(conn)
    from clip_numbers import ensure_numbers
    ensure_numbers(conn)
    return conn
