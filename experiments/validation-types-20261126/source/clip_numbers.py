"""Permanent public clip numbers; catalog IDs and all existing records stay intact.

Capture dates use America/Chicago. Existing clips are assigned chronologically;
late arrivals append to their capture day's sequence without renumbering anything.
Reservations survive deletion, including deletion through connections without FKs.
"""
from datetime import datetime, timezone
from zoneinfo import ZoneInfo

ZONE = ZoneInfo("America/Chicago")


def capture_date(value):
    stamp = datetime.fromisoformat(value.replace("Z", "+00:00"))
    if stamp.tzinfo is None:
        stamp = stamp.replace(tzinfo=timezone.utc)
    return stamp.astimezone(ZONE).date(), stamp.astimezone(timezone.utc)


def ensure_numbers(conn):
    """Assign missing numbers atomically; join an existing writer transaction.

    No commit of the caller's transaction. Fast read-only return when up to date.
    Bad dates, exhausted days, or century collisions roll back the entire batch.
    """
    exists = conn.execute("SELECT 1 FROM sqlite_master WHERE name='clip_numbers' AND type='table'").fetchone()
    missing = "SELECT c.id,c.captured_at FROM clips c WHERE NOT EXISTS (SELECT 1 FROM clip_numbers n WHERE n.catalog_id=c.id)"
    needs_sync = conn.execute("SELECT 1 FROM sqlite_master WHERE name='clip_sync_state'").fetchone() and not conn.execute("SELECT 1 FROM sqlite_master WHERE name='clip_numbers_sync'").fetchone()
    if exists and not needs_sync and not conn.execute(missing + " LIMIT 1").fetchone():
        return 0
    own = not conn.in_transaction
    if own:
        conn.execute("BEGIN IMMEDIATE")
    conn.execute("SAVEPOINT clip_number_assignment")
    try:
        conn.execute("""CREATE TABLE IF NOT EXISTS clip_numbers (
            clip_number TEXT PRIMARY KEY CHECK(length(clip_number)=9 AND clip_number NOT GLOB '*[^0-9]*'),
            catalog_id INTEGER UNIQUE REFERENCES clips(id) ON DELETE SET NULL,
            capture_day TEXT NOT NULL,
            sequence INTEGER NOT NULL CHECK(sequence BETWEEN 1 AND 9999),
            UNIQUE(capture_day,sequence))""")
        conn.execute("""CREATE TRIGGER IF NOT EXISTS clip_numbers_retain AFTER DELETE ON clips
            BEGIN UPDATE clip_numbers SET catalog_id=NULL WHERE catalog_id=OLD.id; END""")
        # sqlite sync cursors must include number assignments as well as clip changes.
        if conn.execute("SELECT 1 FROM sqlite_master WHERE name='clip_sync_state'").fetchone():
            conn.execute("""CREATE TRIGGER IF NOT EXISTS clip_numbers_sync AFTER INSERT ON clip_numbers
                WHEN NEW.catalog_id IS NOT NULL BEGIN
                UPDATE clip_sync_state SET revision=revision+1 WHERE id=1;
                INSERT INTO clip_sync_changes(catalog_id,revision)
                    SELECT NEW.catalog_id,revision FROM clip_sync_state WHERE id=1
                    ON CONFLICT(catalog_id) DO UPDATE SET revision=excluded.revision;
                UPDATE catalog_notifications SET revision=revision+1 WHERE id=1;
                END""")
        rows = []
        for cid, stamp in conn.execute(missing):
            day, utc = capture_date(stamp)
            rows.append((utc, cid, day))
        rows.sort()
        counters = {}
        for _, cid, day in rows:
            key = day.isoformat()
            if key not in counters:
                counters[key] = conn.execute("SELECT COALESCE(MAX(sequence),0) FROM clip_numbers WHERE capture_day=?", (key,)).fetchone()[0]
            counters[key] += 1
            sequence = counters[key]
            if sequence > 9999:
                raise ValueError(f"Clip numbering exhausted for {key}: maximum 9999 clips per day")
            number = f"{day.year % 100:02d}{day.timetuple().tm_yday:03d}{sequence:04d}"
            conn.execute("INSERT INTO clip_numbers VALUES(?,?,?,?)", (number, cid, key, sequence))
        conn.execute("RELEASE clip_number_assignment")
        if own:
            conn.commit()
        return len(rows)
    except BaseException:
        conn.execute("ROLLBACK TO clip_number_assignment")
        conn.execute("RELEASE clip_number_assignment")
        if own:
            conn.rollback()
        raise
